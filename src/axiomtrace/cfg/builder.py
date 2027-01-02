"""Structured Python intraprocedural Control Flow Graph builder over Normalized IR."""

from __future__ import annotations

import hashlib
from collections import deque
from dataclasses import dataclass, field

from axiomtrace.cfg.models import (
    CFGBlock,
    CFGBlockKind,
    CFGEdge,
    CFGEdgeKind,
    CFGStatement,
    FunctionCFG,
    RepositoryCFGSet,
)
from axiomtrace.cfg.serialization import compute_cfg_hash
from axiomtrace.core.diagnostics import (
    Diagnostic,
    DiagnosticCode,
    DiagnosticSeverity,
    DiagnosticSpan,
)
from axiomtrace.ir.nodes import IRDocument, IRModule, IRNode, IRNodeKind
from axiomtrace.ir.source_span import SourceSpan
from axiomtrace.parsing.diagnostics import ParseStatus
from axiomtrace.symbols.models import (
    EvidenceProvenance,
    ModuleSymbolTable,
    ReferenceRecord,
    RepositorySymbolTable,
)
from axiomtrace.symbols.scope_builder import _extract_target_names


def _stable_id(prefix: str, *parts: str) -> str:
    h = hashlib.sha256()
    for p in parts:
        h.update(p.encode("utf-8"))
        h.update(b"\x00")
    return f"{prefix}_{h.hexdigest()[:24]}"


def _find_header_colon_offset(source_bytes: bytes | None, start: int, end: int) -> int | None:
    """Find the byte offset of the top-level header `:` ending a def/class signature."""
    if source_bytes is None:
        return None
    limit = min(end, len(source_bytes))
    depth = 0
    in_quote: int | None = None
    escaped = False
    pos = start
    while pos < limit:
        b = source_bytes[pos]
        if in_quote is not None:
            if escaped:
                escaped = False
            elif b == 92:  # '\\'
                escaped = True
            elif b == in_quote:
                in_quote = None
        else:
            if b in (34, 39):
                in_quote = b
            elif b in (40, 91, 123):  # (, [, {
                depth += 1
            elif b in (41, 93, 125) and depth > 0:
                depth -= 1
            elif b == 58 and depth == 0:  # ':'
                return pos
        pos += 1
    return None


_MAX_FINALLY_UNWIND_DEPTH = 6


@dataclass
class _LoopFrame:
    continue_block_id: str
    break_block_id: str


@dataclass
class _LazyExcTarget:
    """Deferred exception landing block materialized only when targeted."""

    builder: _CFGBuilder
    label: str
    anchor_node: IRNode
    _block_id: str | None = None

    def get_target_id(self) -> str:
        if self._block_id is None:
            self._block_id = self.builder.add_block(
                CFGBlockKind.MERGE,
                self.label,
                span=self.anchor_node.span,
                ir_node=self.anchor_node,
            )
        return self._block_id

    @property
    def materialized_id(self) -> str | None:
        return self._block_id


@dataclass(frozen=True)
class _FinallyFrame:
    finally_stmts: tuple[IRNode, ...]
    anchor_node: IRNode
    loop_depth: int


@dataclass
class _CFGBuilder:
    cfg_id: str
    file_id: str
    relative_path: str
    by_id: dict[str, IRNode]
    ref_by_ir: dict[str, ReferenceRecord]
    source_bytes: bytes | None
    blocks: list[CFGBlock] = field(default_factory=list)
    edges: list[CFGEdge] = field(default_factory=list)
    unsupported: list[str] = field(default_factory=list)
    diagnostics: list[Diagnostic] = field(default_factory=list)
    loop_stack: list[_LoopFrame] = field(default_factory=list)
    exc_targets: list[str | _LazyExcTarget] = field(default_factory=list)
    finally_stack: list[_FinallyFrame] = field(default_factory=list)
    _in_try_body_depth: int = 0
    _seq: int = 0
    entry_block_id: str = ""
    exit_block_id: str = ""

    def _current_exc_target_id(self) -> str:
        if not self.exc_targets:
            return self.exit_block_id
        top = self.exc_targets[-1]
        if isinstance(top, _LazyExcTarget):
            return top.get_target_id()
        return top

    def _next_ord(self) -> int:
        self._seq += 1
        return self._seq

    def add_block(
        self,
        kind: CFGBlockKind,
        label: str,
        *,
        span: SourceSpan | None = None,
        statements: tuple[CFGStatement, ...] = (),
        unsupported_reason: str | None = None,
        ir_node: IRNode | None = None,
    ) -> str:
        ord_idx = self._next_ord()
        bid = _stable_id(
            "cfgb",
            self.cfg_id,
            kind.value,
            label,
            str(ord_idx),
        )
        ev = (
            EvidenceProvenance(
                file_id=self.file_id,
                relative_path=self.relative_path,
                ir_node_id=ir_node.node_id,
                span=ir_node.span,
                rule=f"cfg_{kind.value.lower()}",
            )
            if ir_node is not None
            else None
        )
        self.blocks.append(
            CFGBlock(
                block_id=bid,
                kind=kind,
                label=label,
                file_id=self.file_id,
                relative_path=self.relative_path,
                span=span,
                statements=statements,
                unsupported_reason=unsupported_reason,
                evidence=ev,
            )
        )
        return bid

    def add_edge(
        self,
        kind: CFGEdgeKind,
        src: str,
        dst: str,
        label: str = "",
        ir_node: IRNode | None = None,
    ) -> None:
        eid = _stable_id("cfge", self.cfg_id, kind.value, src, dst, label)
        ev = (
            EvidenceProvenance(
                file_id=self.file_id,
                relative_path=self.relative_path,
                ir_node_id=ir_node.node_id,
                span=ir_node.span,
                rule=f"cfg_edge_{kind.value.lower()}",
            )
            if ir_node is not None
            else None
        )
        self.edges.append(
            CFGEdge(
                edge_id=eid,
                kind=kind,
                source_block_id=src,
                target_block_id=dst,
                label=label,
                is_feasible_assumed=False,
                evidence=ev,
            )
        )

    def _connect_all(
        self,
        incoming: list[tuple[str, CFGEdgeKind, str]],
        target: str,
        ir_node: IRNode | None = None,
    ) -> None:
        for src_id, ekind, lbl in incoming:
            self.add_edge(ekind, src_id, target, label=lbl, ir_node=ir_node)

    def _extract_stmt(self, node: IRNode) -> CFGStatement:
        defined: list[str] = []
        used: list[str] = []
        ref_syms: list[str] = []
        calls: list[str] = []
        lhs_node_ids: set[str] = set()

        if node.kind == IRNodeKind.ASSIGNMENT and node.child_ids:
            lhs = self.by_id.get(node.child_ids[0])
            if lhs is not None and node.cst_type in {"assignment", "annotated_assignment"}:
                for t in _extract_target_names(lhs, self.by_id):
                    lhs_node_ids.add(t.node_id)
                    if t.symbol_name and t.symbol_name not in defined:
                        defined.append(t.symbol_name)
            elif lhs is not None and node.cst_type == "augmented_assignment":
                for t in _extract_target_names(lhs, self.by_id):
                    if t.symbol_name:
                        if t.symbol_name not in defined:
                            defined.append(t.symbol_name)
                        if t.symbol_name not in used:
                            used.append(t.symbol_name)
        elif node.kind == IRNodeKind.LOOP and node.cst_type == "for_statement" and node.child_ids:
            lhs = self.by_id.get(node.child_ids[0])
            if lhs is not None:
                for t in _extract_target_names(lhs, self.by_id):
                    lhs_node_ids.add(t.node_id)
                    if t.symbol_name and t.symbol_name not in defined:
                        defined.append(t.symbol_name)

        # Iterative traversal bounded inside this statement without crossing into nested def/class
        stack: list[IRNode] = [node]
        while stack:
            cur = stack.pop()
            if cur is not node and cur.kind in {
                IRNodeKind.FUNCTION,
                IRNodeKind.ASYNC_FUNCTION,
                IRNodeKind.CLASS,
            }:
                if cur.symbol_name and cur.symbol_name not in defined:
                    defined.append(cur.symbol_name)
                continue
            if cur.kind == IRNodeKind.CALL:
                calls.append(cur.node_id)
            if cur.kind == IRNodeKind.NAME_REF and cur.symbol_name:
                ref = self.ref_by_ir.get(cur.node_id)
                if (
                    ref is not None
                    and ref.target_symbol_id
                    and ref.target_symbol_id not in ref_syms
                ):
                    ref_syms.append(ref.target_symbol_id)
                if (
                    cur.node_id not in lhs_node_ids
                    and ref is not None
                    and cur.symbol_name not in used
                ):
                    used.append(cur.symbol_name)
            for cid in reversed(cur.child_ids):
                ch = self.by_id.get(cid)
                if ch is not None:
                    stack.append(ch)

        return CFGStatement(
            statement_id=_stable_id("cfgst", self.cfg_id, node.node_id, str(self._next_ord())),
            ir_node_id=node.node_id,
            kind=node.kind,
            cst_type=node.cst_type,
            span=node.span,
            defined_names=tuple(defined),
            used_names=tuple(used),
            referenced_symbol_ids=tuple(ref_syms),
            call_ir_node_ids=tuple(calls),
        )

    def _find_short_circuit_expr(self, node: IRNode) -> IRNode | None:
        stack: list[IRNode] = [node]
        while stack:
            cur = stack.pop()
            if cur is not node and cur.kind in {
                IRNodeKind.FUNCTION,
                IRNodeKind.ASYNC_FUNCTION,
                IRNodeKind.CLASS,
            }:
                continue
            if cur.cst_type in {"boolean_operator", "conditional_expression"}:
                return cur
            for cid in reversed(cur.child_ids):
                ch = self.by_id.get(cid)
                if ch is not None:
                    stack.append(ch)
        return None

    def _lower_short_circuit_stmt(
        self,
        stmt_node: IRNode,
        expr_node: IRNode,
        incoming: list[tuple[str, CFGEdgeKind, str]],
    ) -> list[tuple[str, CFGEdgeKind, str]]:
        stmt_obj = self._extract_stmt(stmt_node)
        if expr_node.cst_type == "boolean_operator" and len(expr_node.child_ids) >= 2:
            left = self.by_id.get(expr_node.child_ids[0])
            right = self.by_id.get(expr_node.child_ids[-1])
            op_text = ""
            if self.source_bytes is not None and left is not None and right is not None:
                mid = self.source_bytes[left.span.end_byte : right.span.start_byte]
                op_text = "or" if b"or" in mid else "and"
            cond_bid = self.add_block(
                CFGBlockKind.CONDITIONAL,
                f"short_circuit:{op_text or 'bool'}",
                span=expr_node.span,
                statements=(stmt_obj,),
                ir_node=expr_node,
            )
            self._connect_all(incoming, cond_bid, expr_node)

            rhs_bid = self.add_block(
                CFGBlockKind.BASIC_BLOCK,
                "short_circuit_rhs",
                span=right.span if right is not None else expr_node.span,
                ir_node=right,
            )
            merge_bid = self.add_block(
                CFGBlockKind.MERGE,
                "short_circuit_merge",
                span=expr_node.span,
                ir_node=expr_node,
            )
            if op_text == "or":
                self.add_edge(CFGEdgeKind.FALSE_BRANCH, cond_bid, rhs_bid, "rhs_eval", expr_node)
                self.add_edge(
                    CFGEdgeKind.TRUE_BRANCH, cond_bid, merge_bid, "short_circuit_true", expr_node
                )
            else:
                self.add_edge(CFGEdgeKind.TRUE_BRANCH, cond_bid, rhs_bid, "rhs_eval", expr_node)
                self.add_edge(
                    CFGEdgeKind.FALSE_BRANCH, cond_bid, merge_bid, "short_circuit_false", expr_node
                )
            self.add_edge(CFGEdgeKind.NORMAL, rhs_bid, merge_bid, "", expr_node)
            return [(merge_bid, CFGEdgeKind.NORMAL, "")]

        # Ternary conditional_expression: value_if_true if cond else value_if_false
        cond_bid = self.add_block(
            CFGBlockKind.CONDITIONAL,
            "ternary_cond",
            span=expr_node.span,
            statements=(stmt_obj,),
            ir_node=expr_node,
        )
        self._connect_all(incoming, cond_bid, expr_node)
        true_bid = self.add_block(CFGBlockKind.BASIC_BLOCK, "ternary_true", span=expr_node.span)
        false_bid = self.add_block(CFGBlockKind.BASIC_BLOCK, "ternary_false", span=expr_node.span)
        merge_bid = self.add_block(CFGBlockKind.MERGE, "ternary_merge", span=expr_node.span)
        self.add_edge(CFGEdgeKind.TRUE_BRANCH, cond_bid, true_bid, "true", expr_node)
        self.add_edge(CFGEdgeKind.FALSE_BRANCH, cond_bid, false_bid, "false", expr_node)
        self.add_edge(CFGEdgeKind.NORMAL, true_bid, merge_bid, "", expr_node)
        self.add_edge(CFGEdgeKind.NORMAL, false_bid, merge_bid, "", expr_node)
        return [(merge_bid, CFGEdgeKind.NORMAL, "")]

    def _flush_basic_block(
        self,
        pending: list[IRNode],
        incoming: list[tuple[str, CFGEdgeKind, str]],
        label: str,
    ) -> list[tuple[str, CFGEdgeKind, str]]:
        if not pending:
            return incoming
        stmts = tuple(self._extract_stmt(n) for n in pending)
        span = SourceSpan(
            start_byte=pending[0].span.start_byte,
            end_byte=pending[-1].span.end_byte,
            start_line=pending[0].span.start_line,
            start_column=pending[0].span.start_column,
            end_line=pending[-1].span.end_line,
            end_column=pending[-1].span.end_column,
        )
        bid = self.add_block(
            CFGBlockKind.BASIC_BLOCK,
            label,
            span=span,
            statements=stmts,
            ir_node=pending[0],
        )
        self._connect_all(incoming, bid, pending[0])
        if self._in_try_body_depth > 0 and self.exc_targets:
            self.add_edge(
                CFGEdgeKind.EXCEPTION,
                bid,
                self._current_exc_target_id(),
                "may_raise",
                pending[0],
            )
        pending.clear()
        return [(bid, CFGEdgeKind.NORMAL, "")]

    def _split_except_clause(self, exc_node: IRNode) -> tuple[tuple[str, ...], list[IRNode]]:
        """Extract bound exception variable names and body statements for an except_clause."""
        colon_pos = _find_header_colon_offset(
            self.source_bytes, exc_node.span.start_byte, exc_node.span.end_byte
        )
        header_nodes: list[IRNode] = []
        body_nodes: list[IRNode] = []
        children = [self.by_id[cid] for cid in exc_node.child_ids if cid in self.by_id]
        for idx, ch in enumerate(children):
            if colon_pos is not None:
                if ch.span.start_byte > colon_pos:
                    body_nodes.append(ch)
                else:
                    header_nodes.append(ch)
            else:
                if idx == 0 and (
                    ch.cst_type == "as_pattern"
                    or ch.kind in {IRNodeKind.NAME_REF, IRNodeKind.ATTRIBUTE, IRNodeKind.COLLECTION}
                ):
                    header_nodes.append(ch)
                else:
                    body_nodes.append(ch)

        bound_names: list[str] = []
        for hn in header_nodes:
            if hn.cst_type == "as_pattern" and hn.child_ids:
                # In `except E as err:`, the last child of as_pattern is `err`
                last = self.by_id.get(hn.child_ids[-1])
                if last is not None and last.symbol_name:
                    bound_names.append(last.symbol_name)
        return tuple(bound_names), body_nodes

    def _is_catch_all_except(self, exc_node: IRNode) -> bool:
        """Return True conservatively only for bare `except:` clauses."""
        colon_pos = _find_header_colon_offset(
            self.source_bytes, exc_node.span.start_byte, exc_node.span.end_byte
        )
        if colon_pos is None:
            return not any(
                (ch := self.by_id.get(cid)) is not None
                and (
                    ch.cst_type == "as_pattern"
                    or ch.kind in {IRNodeKind.NAME_REF, IRNodeKind.ATTRIBUTE, IRNodeKind.COLLECTION}
                )
                for cid in exc_node.child_ids
            )
        return not any(
            (ch := self.by_id.get(cid)) is not None and ch.span.start_byte < colon_pos
            for cid in exc_node.child_ids
        )

    def _unwind_finally_for_abrupt(
        self,
        abrupt_bid: str,
        edge_kind: CFGEdgeKind,
        label: str,
        ir_node: IRNode,
        min_loop_depth: int,
        final_target_id: str,
        final_label: str,
    ) -> None:
        """Route abrupt return/break/continue/raise through enclosing finally blocks first."""
        frames = [
            (idx, frm)
            for idx, frm in enumerate(self.finally_stack)
            if frm.loop_depth >= min_loop_depth
        ]
        if not frames:
            self.add_edge(edge_kind, abrupt_bid, final_target_id, final_label, ir_node)
            return

        if len(frames) > _MAX_FINALLY_UNWIND_DEPTH:
            self.unsupported.append(f"finally_unwind_depth_exceeded:{ir_node.node_id}")
            self.add_edge(CFGEdgeKind.UNKNOWN, abrupt_bid, final_target_id, "depth_bound", ir_node)
            return

        cur: list[tuple[str, CFGEdgeKind, str]] = [(abrupt_bid, edge_kind, label)]
        saved_fin = list(self.finally_stack)
        try:
            for stack_idx, frm in reversed(frames):
                self.finally_stack = saved_fin[:stack_idx]
                cur = self.lower_stmts(list(frm.finally_stmts), cur)
        finally:
            self.finally_stack = saved_fin

        for src_id, _ek, _lbl in cur:
            self.add_edge(edge_kind, src_id, final_target_id, final_label, ir_node)

    def lower_try(
        self,
        node: IRNode,
        incoming: list[tuple[str, CFGEdgeKind, str]],
    ) -> list[tuple[str, CFGEdgeKind, str]]:
        children = [self.by_id[cid] for cid in node.child_ids if cid in self.by_id]
        try_stmts: list[IRNode] = []
        except_clauses: list[IRNode] = []
        else_stmts: list[IRNode] = []
        finally_stmts: list[IRNode] = []

        for ch in children:
            if ch.cst_type == "except_clause":
                except_clauses.append(ch)
            elif ch.cst_type == "else_clause":
                else_stmts.extend(self.by_id[scid] for scid in ch.child_ids if scid in self.by_id)
            elif ch.cst_type == "finally_clause":
                finally_stmts.extend(
                    self.by_id[scid] for scid in ch.child_ids if scid in self.by_id
                )
            else:
                try_stmts.append(ch)

        outer_exc_ref = self.exc_targets[-1] if self.exc_targets else self.exit_block_id
        fin_exc_target = _LazyExcTarget(self, "finally_exc_entry", node) if finally_stmts else None
        post_try_exc_ref: str | _LazyExcTarget = (
            fin_exc_target if fin_exc_target is not None else outer_exc_ref
        )

        exc_dispatch_id: str | None = None
        if except_clauses:
            exc_dispatch_id = self.add_block(
                CFGBlockKind.MERGE,
                "except_dispatch",
                span=node.span,
                ir_node=node,
            )

        if finally_stmts:
            self.finally_stack.append(
                _FinallyFrame(
                    finally_stmts=tuple(finally_stmts),
                    anchor_node=node,
                    loop_depth=len(self.loop_stack),
                )
            )

        # Lower try body under inner except dispatch (or post_try_exc_ref if try/finally only)
        try_exc_ref: str | _LazyExcTarget = (
            exc_dispatch_id if exc_dispatch_id is not None else post_try_exc_ref
        )
        self.exc_targets.append(try_exc_ref)
        self._in_try_body_depth += 1
        try:
            try_normal_out = self.lower_stmts(try_stmts, incoming)
        finally:
            self._in_try_body_depth -= 1
            self.exc_targets.pop()

        # Lower else + except handlers with outer/finally exception target
        self.exc_targets.append(post_try_exc_ref)
        try:
            normal_after_try_or_else = (
                self.lower_stmts(else_stmts, try_normal_out)
                if else_stmts and try_normal_out
                else try_normal_out
            )

            except_normal_outs: list[tuple[str, CFGEdgeKind, str]] = []
            has_bare_except = False
            if exc_dispatch_id is not None:
                for exc_node in except_clauses:
                    if self._is_catch_all_except(exc_node):
                        has_bare_except = True
                    bound_names, exc_body = self._split_except_clause(exc_node)
                    hdr_stmt = CFGStatement(
                        statement_id=_stable_id(
                            "cfgst", self.cfg_id, exc_node.node_id, str(self._next_ord())
                        ),
                        ir_node_id=exc_node.node_id,
                        kind=exc_node.kind,
                        cst_type=exc_node.cst_type,
                        span=exc_node.span,
                        defined_names=bound_names,
                    )
                    handler_bid = self.add_block(
                        CFGBlockKind.BASIC_BLOCK,
                        "except_handler",
                        span=exc_node.span,
                        statements=(hdr_stmt,),
                        ir_node=exc_node,
                    )
                    self.add_edge(
                        CFGEdgeKind.EXCEPTION, exc_dispatch_id, handler_bid, "catch", exc_node
                    )
                    h_out = self.lower_stmts(exc_body, [(handler_bid, CFGEdgeKind.NORMAL, "enter")])
                    except_normal_outs.extend(h_out)

                if not has_bare_except:
                    escape_id = (
                        post_try_exc_ref.get_target_id()
                        if isinstance(post_try_exc_ref, _LazyExcTarget)
                        else post_try_exc_ref
                    )
                    self.add_edge(
                        CFGEdgeKind.EXCEPTION,
                        exc_dispatch_id,
                        escape_id,
                        "unmatched_exception",
                        node,
                    )
        finally:
            self.exc_targets.pop()

        if finally_stmts:
            self.finally_stack.pop()
            if fin_exc_target is not None and fin_exc_target.materialized_id is not None:
                fin_exc_out = self.lower_stmts(
                    finally_stmts,
                    [(fin_exc_target.materialized_id, CFGEdgeKind.EXCEPTION, "finally_unwind")],
                )
                outer_id = (
                    outer_exc_ref.get_target_id()
                    if isinstance(outer_exc_ref, _LazyExcTarget)
                    else outer_exc_ref
                )
                for src_id, _ek, _lbl in fin_exc_out:
                    self.add_edge(CFGEdgeKind.EXCEPTION, src_id, outer_id, "rethrow", node)

        all_normal = [*normal_after_try_or_else, *except_normal_outs]
        if finally_stmts and all_normal:
            return self.lower_stmts(finally_stmts, all_normal)
        return all_normal

    def lower_if(
        self,
        node: IRNode,
        incoming: list[tuple[str, CFGEdgeKind, str]],
    ) -> list[tuple[str, CFGEdgeKind, str]]:
        children = [self.by_id[cid] for cid in node.child_ids if cid in self.by_id]
        if not children:
            return incoming

        branches: list[tuple[IRNode | None, list[IRNode]]] = []
        cond_node = children[0]
        if_stmts: list[IRNode] = []
        else_nodes: list[IRNode] = []
        for ch in children[1:]:
            if ch.cst_type == "elif_clause":
                ec = [self.by_id[scid] for scid in ch.child_ids if scid in self.by_id]
                if ec:
                    branches.append((ec[0], ec[1:]))
            elif ch.cst_type == "else_clause":
                else_nodes.extend(self.by_id[scid] for scid in ch.child_ids if scid in self.by_id)
            else:
                if_stmts.append(ch)
        all_branches: list[tuple[IRNode | None, list[IRNode]]] = [(cond_node, if_stmts), *branches]
        if else_nodes:
            all_branches.append((None, else_nodes))

        branch_exits: list[tuple[str, CFGEdgeKind, str]] = []
        cur_in = incoming
        for idx, (b_cond, b_stmts) in enumerate(all_branches):
            if b_cond is not None:
                c_stmt = self._extract_stmt(b_cond)
                lbl = "if_cond" if idx == 0 else "elif_cond"
                cbid = self.add_block(
                    CFGBlockKind.CONDITIONAL,
                    lbl,
                    span=b_cond.span,
                    statements=(c_stmt,),
                    ir_node=b_cond,
                )
                self._connect_all(cur_in, cbid, b_cond)
                b_out = self.lower_stmts(b_stmts, [(cbid, CFGEdgeKind.TRUE_BRANCH, "true")])
                branch_exits.extend(b_out)
                cur_in = [(cbid, CFGEdgeKind.FALSE_BRANCH, "false")]
            else:
                b_out = self.lower_stmts(b_stmts, cur_in)
                branch_exits.extend(b_out)
                cur_in = []

        branch_exits.extend(cur_in)
        if not branch_exits:
            return []
        merge_bid = self.add_block(CFGBlockKind.MERGE, "if_merge", span=node.span, ir_node=node)
        self._connect_all(branch_exits, merge_bid, node)
        return [(merge_bid, CFGEdgeKind.NORMAL, "")]

    def lower_while(
        self,
        node: IRNode,
        incoming: list[tuple[str, CFGEdgeKind, str]],
    ) -> list[tuple[str, CFGEdgeKind, str]]:
        children = [self.by_id[cid] for cid in node.child_ids if cid in self.by_id]
        if not children:
            return incoming
        cond_node = children[0]
        else_stmts: list[IRNode] = []
        body_stmts: list[IRNode] = []
        for ch in children[1:]:
            if ch.cst_type == "else_clause":
                else_stmts.extend(self.by_id[scid] for scid in ch.child_ids if scid in self.by_id)
            else:
                body_stmts.append(ch)

        hdr_bid = self.add_block(
            CFGBlockKind.LOOP_HEADER,
            "while_header",
            span=cond_node.span,
            statements=(self._extract_stmt(cond_node),),
            ir_node=cond_node,
        )
        self._connect_all(incoming, hdr_bid, node)
        exit_merge = self.add_block(CFGBlockKind.MERGE, "while_exit", span=node.span, ir_node=node)

        self.loop_stack.append(_LoopFrame(continue_block_id=hdr_bid, break_block_id=exit_merge))
        body_out = self.lower_stmts(body_stmts, [(hdr_bid, CFGEdgeKind.TRUE_BRANCH, "loop_enter")])
        self.loop_stack.pop()

        for src_id, _ekind, lbl in body_out:
            self.add_edge(CFGEdgeKind.LOOP_BACK, src_id, hdr_bid, lbl or "loop_back", node)

        if else_stmts:
            else_out = self.lower_stmts(
                else_stmts, [(hdr_bid, CFGEdgeKind.FALSE_BRANCH, "loop_exhausted")]
            )
            self._connect_all(else_out, exit_merge, node)
        else:
            self.add_edge(CFGEdgeKind.FALSE_BRANCH, hdr_bid, exit_merge, "loop_zero_or_exit", node)

        return [(exit_merge, CFGEdgeKind.NORMAL, "")]

    def lower_for(
        self,
        node: IRNode,
        incoming: list[tuple[str, CFGEdgeKind, str]],
    ) -> list[tuple[str, CFGEdgeKind, str]]:
        children = [self.by_id[cid] for cid in node.child_ids if cid in self.by_id]
        if len(children) < 2:
            return incoming
        target_node = children[0]
        iter_node = children[1]
        else_stmts: list[IRNode] = []
        body_stmts: list[IRNode] = []
        for ch in children[2:]:
            if ch.cst_type == "else_clause":
                else_stmts.extend(self.by_id[scid] for scid in ch.child_ids if scid in self.by_id)
            else:
                body_stmts.append(ch)

        iter_bid = self.add_block(
            CFGBlockKind.BASIC_BLOCK,
            "for_iter_eval",
            span=iter_node.span,
            statements=(self._extract_stmt(iter_node),),
            ir_node=iter_node,
        )
        self._connect_all(incoming, iter_bid, iter_node)

        hdr_bid = self.add_block(
            CFGBlockKind.LOOP_HEADER,
            "for_header",
            span=node.span,
            statements=(self._extract_stmt(target_node),),
            ir_node=node,
        )
        self.add_edge(CFGEdgeKind.NORMAL, iter_bid, hdr_bid, "", node)
        exit_merge = self.add_block(CFGBlockKind.MERGE, "for_exit", span=node.span, ir_node=node)

        self.loop_stack.append(_LoopFrame(continue_block_id=hdr_bid, break_block_id=exit_merge))
        body_out = self.lower_stmts(body_stmts, [(hdr_bid, CFGEdgeKind.TRUE_BRANCH, "next_item")])
        self.loop_stack.pop()

        for src_id, _ekind, lbl in body_out:
            self.add_edge(CFGEdgeKind.LOOP_BACK, src_id, hdr_bid, lbl or "loop_back", node)

        if else_stmts:
            else_out = self.lower_stmts(
                else_stmts, [(hdr_bid, CFGEdgeKind.FALSE_BRANCH, "iter_exhausted")]
            )
            self._connect_all(else_out, exit_merge, node)
        else:
            self.add_edge(CFGEdgeKind.FALSE_BRANCH, hdr_bid, exit_merge, "iter_zero_or_exit", node)

        return [(exit_merge, CFGEdgeKind.NORMAL, "")]

    def lower_stmts(
        self,
        stmts: list[IRNode],
        incoming: list[tuple[str, CFGEdgeKind, str]],
    ) -> list[tuple[str, CFGEdgeKind, str]]:
        cur = incoming
        pending: list[IRNode] = []

        for st in stmts:
            if st.kind == IRNodeKind.CONDITIONAL and st.cst_type == "if_statement":
                cur = self._flush_basic_block(pending, cur, "block")
                cur = self.lower_if(st, cur)
            elif st.kind == IRNodeKind.LOOP and st.cst_type == "while_statement":
                cur = self._flush_basic_block(pending, cur, "block")
                cur = self.lower_while(st, cur)
            elif st.kind == IRNodeKind.LOOP and st.cst_type == "for_statement":
                cur = self._flush_basic_block(pending, cur, "block")
                cur = self.lower_for(st, cur)
            elif st.kind == IRNodeKind.TRY_EXCEPT and st.cst_type == "try_statement":
                cur = self._flush_basic_block(pending, cur, "block")
                cur = self.lower_try(st, cur)
            elif st.kind == IRNodeKind.RETURN:
                cur = self._flush_basic_block(pending, cur, "block")
                ret_bid = self.add_block(
                    CFGBlockKind.ABRUPT_EXIT,
                    "return",
                    span=st.span,
                    statements=(self._extract_stmt(st),),
                    ir_node=st,
                )
                self._connect_all(cur, ret_bid, st)
                self._unwind_finally_for_abrupt(
                    ret_bid,
                    CFGEdgeKind.RETURN,
                    "return",
                    st,
                    min_loop_depth=0,
                    final_target_id=self.exit_block_id,
                    final_label="return",
                )
                cur = []
            elif st.kind == IRNodeKind.RAISE:
                cur = self._flush_basic_block(pending, cur, "block")
                raise_bid = self.add_block(
                    CFGBlockKind.ABRUPT_EXIT,
                    "raise",
                    span=st.span,
                    statements=(self._extract_stmt(st),),
                    ir_node=st,
                )
                self._connect_all(cur, raise_bid, st)
                exc_tgt = self._current_exc_target_id()
                exc_lbl = "raise_to_handler" if self.exc_targets else "uncaught"
                self.add_edge(CFGEdgeKind.EXCEPTION, raise_bid, exc_tgt, exc_lbl, st)
                cur = []
            elif st.kind == IRNodeKind.LOOP and st.cst_type == "break_statement":
                cur = self._flush_basic_block(pending, cur, "block")
                brk_bid = self.add_block(
                    CFGBlockKind.ABRUPT_EXIT,
                    "break",
                    span=st.span,
                    statements=(self._extract_stmt(st),),
                    ir_node=st,
                )
                self._connect_all(cur, brk_bid, st)
                if self.loop_stack:
                    self._unwind_finally_for_abrupt(
                        brk_bid,
                        CFGEdgeKind.BREAK,
                        "break",
                        st,
                        min_loop_depth=len(self.loop_stack),
                        final_target_id=self.loop_stack[-1].break_block_id,
                        final_label="break",
                    )
                else:
                    self.unsupported.append(f"break_outside_loop:{st.node_id}")
                    self.add_edge(
                        CFGEdgeKind.UNKNOWN, brk_bid, self.exit_block_id, "invalid_break", st
                    )
                cur = []
            elif st.kind == IRNodeKind.LOOP and st.cst_type == "continue_statement":
                cur = self._flush_basic_block(pending, cur, "block")
                cont_bid = self.add_block(
                    CFGBlockKind.ABRUPT_EXIT,
                    "continue",
                    span=st.span,
                    statements=(self._extract_stmt(st),),
                    ir_node=st,
                )
                self._connect_all(cur, cont_bid, st)
                if self.loop_stack:
                    self._unwind_finally_for_abrupt(
                        cont_bid,
                        CFGEdgeKind.CONTINUE,
                        "continue",
                        st,
                        min_loop_depth=len(self.loop_stack),
                        final_target_id=self.loop_stack[-1].continue_block_id,
                        final_label="continue",
                    )
                else:
                    self.unsupported.append(f"continue_outside_loop:{st.node_id}")
                    self.add_edge(
                        CFGEdgeKind.UNKNOWN, cont_bid, self.exit_block_id, "invalid_continue", st
                    )
                cur = []
            elif st.kind in {
                IRNodeKind.TRY_EXCEPT,
                IRNodeKind.WITH_CONTEXT,
                IRNodeKind.PATTERN_MATCH,
                IRNodeKind.SYNTAX_ERROR,
                IRNodeKind.MISSING_CST,
                IRNodeKind.UNSUPPORTED,
            } and st.cst_type not in {"global_statement", "nonlocal_statement"}:
                cur = self._flush_basic_block(pending, cur, "block")
                reason = st.unsupported_reason or f"unmodeled_cfg_construct:{st.cst_type}"
                self.unsupported.append(reason)
                ubid = self.add_block(
                    CFGBlockKind.UNSUPPORTED,
                    f"unsupported:{st.cst_type}",
                    span=st.span,
                    statements=(self._extract_stmt(st),),
                    unsupported_reason=reason,
                    ir_node=st,
                )
                self._connect_all(cur, ubid, st)
                if self.exc_targets:
                    self.add_edge(
                        CFGEdgeKind.EXCEPTION,
                        ubid,
                        self._current_exc_target_id(),
                        "conservative_exc",
                        st,
                    )
                cur = [(ubid, CFGEdgeKind.UNKNOWN, "conservative_continue")]
                if len(self.diagnostics) < 256:
                    self.diagnostics.append(
                        Diagnostic(
                            code=DiagnosticCode.UNSUPPORTED_SYNTAX,
                            severity=DiagnosticSeverity.INFO,
                            file_id=self.file_id,
                            relative_path=self.relative_path,
                            span=DiagnosticSpan(
                                start_byte=st.span.start_byte,
                                end_byte=st.span.end_byte,
                                start_line=st.span.start_line,
                                start_column=st.span.start_column,
                                end_line=st.span.end_line,
                                end_column=st.span.end_column,
                            ),
                            message=f"Unsupported or deferred CFG statement preserved: {st.cst_type}",
                        )
                    )
            else:
                sc_expr = self._find_short_circuit_expr(st)
                if sc_expr is not None:
                    cur = self._flush_basic_block(pending, cur, "block")
                    cur = self._lower_short_circuit_stmt(st, sc_expr, cur)
                else:
                    pending.append(st)

        return self._flush_basic_block(pending, cur, "block")

    def finalize_reachability(self) -> tuple[CFGBlock, ...]:
        adj: dict[str, list[str]] = {}
        for e in self.edges:
            adj.setdefault(e.source_block_id, []).append(e.target_block_id)
        visited: set[str] = {self.entry_block_id}
        q: deque[str] = deque([self.entry_block_id])
        while q:
            cur = q.popleft()
            for nxt in adj.get(cur, ()):
                if nxt not in visited:
                    visited.add(nxt)
                    q.append(nxt)
        return tuple(
            b.model_copy(update={"is_reachable_from_entry": b.block_id in visited})
            for b in self.blocks
        )


def _body_stmts_for_callable(
    fn_node: IRNode,
    by_id: dict[str, IRNode],
    source_bytes: bytes | None,
) -> list[IRNode]:
    if fn_node.kind == IRNodeKind.MODULE:
        return [by_id[cid] for cid in fn_node.child_ids if cid in by_id]

    colon_pos = _find_header_colon_offset(
        source_bytes, fn_node.span.start_byte, fn_node.span.end_byte
    )
    stmts: list[IRNode] = []
    for idx, cid in enumerate(fn_node.child_ids):
        ch = by_id.get(cid)
        if ch is None:
            continue
        if idx == 0 and ch.kind == IRNodeKind.NAME_REF and ch.symbol_name == fn_node.symbol_name:
            continue
        if colon_pos is not None:
            if ch.span.start_byte > colon_pos:
                stmts.append(ch)
        else:
            if ch.kind not in {IRNodeKind.PARAMETER, IRNodeKind.TYPE_ANNOTATION}:
                stmts.append(ch)
    return stmts


def build_module_cfgs(
    ir_module: IRModule,
    mod_sym: ModuleSymbolTable,
    *,
    source_bytes: bytes | None = None,
) -> list[FunctionCFG]:
    """Construct FunctionCFGs for module body and every function/method in one IRModule."""
    if not ir_module.nodes:
        return []

    by_id = {n.node_id: n for n in ir_module.nodes}
    ref_by_ir = {r.ir_node_id: r for r in mod_sym.references}
    sym_by_ir = {s.ir_node_id: s for s in mod_sym.symbols}
    scope_by_ir = {sc.ir_node_id: sc for sc in mod_sym.scopes}

    cfgs: list[FunctionCFG] = []
    for node in ir_module.nodes:
        if node.kind not in {
            IRNodeKind.MODULE,
            IRNodeKind.FUNCTION,
            IRNodeKind.ASYNC_FUNCTION,
        }:
            continue
        sc = scope_by_ir.get(node.node_id)
        if node.kind == IRNodeKind.MODULE:
            fn_name = "<module>"
            qname = mod_sym.module_name
            fn_sym_id: str | None = None
        else:
            fn_name = node.symbol_name or f"<anon_{node.span.start_byte}>"
            qname = sc.qualified_name if sc is not None else f"{mod_sym.module_name}.{fn_name}"
            name_node_id = node.child_ids[0] if node.child_ids else node.node_id
            sym = sym_by_ir.get(name_node_id)
            fn_sym_id = sym.symbol_id if sym is not None else None

        cfg_id = _stable_id("cfg", ir_module.file_id, qname, node.node_id)
        builder = _CFGBuilder(
            cfg_id=cfg_id,
            file_id=ir_module.file_id,
            relative_path=ir_module.relative_path,
            by_id=by_id,
            ref_by_ir=ref_by_ir,
            source_bytes=source_bytes,
        )
        entry_id = builder.add_block(
            CFGBlockKind.ENTRY, f"entry:{fn_name}", span=node.span, ir_node=node
        )
        exit_id = builder.add_block(
            CFGBlockKind.EXIT, f"exit:{fn_name}", span=node.span, ir_node=node
        )
        builder.entry_block_id = entry_id
        builder.exit_block_id = exit_id

        if node.kind == IRNodeKind.ASYNC_FUNCTION:
            builder.unsupported.append("async_coroutine_suspension_unmodeled")
        body = _body_stmts_for_callable(node, by_id, source_bytes)
        tail_exits = builder.lower_stmts(body, [(entry_id, CFGEdgeKind.NORMAL, "enter")])
        builder._connect_all(tail_exits, exit_id, node)

        final_blocks = builder.finalize_reachability()
        if ir_module.completeness == "INCOMPLETE":
            comp = "INCOMPLETE"
        elif ir_module.parse_status != ParseStatus.PARSED_FULL.value or builder.unsupported:
            comp = "PARTIAL"
        else:
            comp = "COMPLETE"

        cfgs.append(
            FunctionCFG(
                cfg_id=cfg_id,
                function_symbol_id=fn_sym_id,
                function_name=fn_name,
                qualified_name=qname,
                file_id=ir_module.file_id,
                relative_path=ir_module.relative_path,
                ir_node_id=node.node_id,
                entry_block_id=entry_id,
                exit_block_id=exit_id,
                blocks=final_blocks,
                edges=tuple(builder.edges),
                completeness=comp,
                unsupported_constructs=tuple(builder.unsupported),
                diagnostics=tuple(builder.diagnostics),
            )
        )
    return cfgs


def build_repository_cfgs(
    ir_document: IRDocument,
    symbol_table: RepositorySymbolTable,
    *,
    source_by_file_id: dict[str, bytes] | None = None,
) -> RepositoryCFGSet:
    """Construct intraprocedural FunctionCFGs deterministically for all repository modules."""
    src_map = source_by_file_id or {}
    mod_sym_by_file = {m.file_id: m for m in symbol_table.modules}

    all_cfgs: list[FunctionCFG] = []
    for ir_mod in sorted(ir_document.modules, key=lambda m: m.relative_path):
        mod_sym = mod_sym_by_file.get(ir_mod.file_id)
        if mod_sym is None:
            continue
        all_cfgs.extend(
            build_module_cfgs(ir_mod, mod_sym, source_bytes=src_map.get(ir_mod.file_id))
        )

    if ir_document.completeness == "INCOMPLETE" or any(
        c.completeness == "INCOMPLETE" for c in all_cfgs
    ):
        comp = "INCOMPLETE"
    elif ir_document.completeness == "PARTIAL" or any(
        c.completeness == "PARTIAL" for c in all_cfgs
    ):
        comp = "PARTIAL"
    else:
        comp = "COMPLETE"

    cfg_set = RepositoryCFGSet(
        repo_id=ir_document.repo_id,
        snapshot_id=ir_document.snapshot_id,
        function_cfgs=tuple(all_cfgs),
        completeness=comp,
    )
    return cfg_set.model_copy(update={"content_hash": compute_cfg_hash(cfg_set)})
