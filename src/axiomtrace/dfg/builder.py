"""Conservative monotone reaching-definitions and def-use DFG builder."""

from __future__ import annotations

import hashlib
from collections import deque

from axiomtrace.cfg.models import (
    CFGBlock,
    CFGBlockKind,
    CFGStatement,
    FunctionCFG,
    RepositoryCFGSet,
)
from axiomtrace.core.diagnostics import (
    Diagnostic,
    DiagnosticCode,
    DiagnosticSeverity,
)
from axiomtrace.dfg.models import (
    DataFlowDefinition,
    DataFlowEdge,
    DataFlowEdgeKind,
    DataFlowUse,
    DefKind,
    FunctionDFG,
    RepositoryDFGSet,
    UnknownEffectKind,
    UnknownEffectRecord,
)
from axiomtrace.dfg.serialization import compute_dfg_hash
from axiomtrace.ir.nodes import IRDocument, IRModule, IRNode, IRNodeKind
from axiomtrace.ir.source_span import SourceSpan
from axiomtrace.symbols.call_resolver import (
    CallResolutionRecord,
    CallResolutionResult,
    CallTargetStatus,
)
from axiomtrace.symbols.models import (
    EvidenceProvenance,
    ModuleSymbolTable,
    ReferenceRecord,
    RepositorySymbolTable,
    ScopeRecord,
    SymbolKind,
    SymbolRecord,
)

_REFLECTION_NAMES = frozenset(
    {"getattr", "setattr", "delattr", "hasattr", "eval", "exec", "globals", "locals", "__import__"}
)
_MUTATING_COLLECTION_METHODS = frozenset(
    {
        "append",
        "extend",
        "insert",
        "pop",
        "remove",
        "clear",
        "sort",
        "reverse",
        "update",
        "setdefault",
        "add",
        "discard",
    }
)


def _stable_id(prefix: str, *parts: str) -> str:
    h = hashlib.sha256()
    for p in parts:
        h.update(p.encode("utf-8"))
        h.update(b"\x00")
    return f"{prefix}_{h.hexdigest()[:24]}"


def _span_of_block(block: CFGBlock, cfg: FunctionCFG) -> SourceSpan:
    if block.span is not None:
        return block.span
    return SourceSpan(
        start_byte=0,
        end_byte=0,
        start_line=1,
        start_column=0,
        end_line=1,
        end_column=0,
    )


def _collect_root_name(node: IRNode, by_id: dict[str, IRNode]) -> str | None:
    cur: IRNode | None = node
    depth = 0
    while cur is not None and depth < 16:
        if cur.kind == IRNodeKind.NAME_REF and cur.symbol_name:
            return cur.symbol_name
        if not cur.child_ids:
            return None
        cur = by_id.get(cur.child_ids[0])
        depth += 1
    return None


def _collect_non_scalar_targets_and_aliases(
    st: CFGStatement,
    by_id: dict[str, IRNode],
    *,
    mutable_or_call_names: set[str] | None = None,
) -> tuple[list[tuple[UnknownEffectKind, str | None, str]], set[str]]:
    """Inspect a statement IR subtree for subscript/attr writes, aliasing, and reflection."""
    effects: list[tuple[UnknownEffectKind, str | None, str]] = []
    non_kill_names: set[str] = set()
    root = by_id.get(st.ir_node_id)
    if root is None:
        return effects, non_kill_names

    if root.cst_type == "global_statement":
        for cid in root.child_ids:
            ch = by_id.get(cid)
            name = ch.symbol_name if ch is not None else None
            if name:
                non_kill_names.add(name)
            effects.append((UnknownEffectKind.GLOBAL_STATE, name, f"global_declaration:{name}"))
        return effects, non_kill_names

    if root.cst_type == "nonlocal_statement":
        for cid in root.child_ids:
            ch = by_id.get(cid)
            name = ch.symbol_name if ch is not None else None
            if name:
                non_kill_names.add(name)
            effects.append(
                (UnknownEffectKind.CLOSURE_MUTATION, name, f"nonlocal_declaration:{name}")
            )
        return effects, non_kill_names

    if root.kind == IRNodeKind.ASSIGNMENT and len(root.child_ids) >= 2:
        lhs = by_id.get(root.child_ids[0])
        rhs = by_id.get(root.child_ids[-1])
        if lhs is not None:
            if lhs.kind == IRNodeKind.SUBSCRIPT:
                root_name = _collect_root_name(lhs, by_id)
                if root_name:
                    non_kill_names.add(root_name)
                effects.append(
                    (
                        UnknownEffectKind.MUTABLE_CONTAINER,
                        root_name,
                        f"subscript_mutation:{root_name}",
                    )
                )
            elif lhs.kind == IRNodeKind.ATTRIBUTE:
                root_name = _collect_root_name(lhs, by_id)
                if root_name:
                    non_kill_names.add(root_name)
                effects.append(
                    (
                        UnknownEffectKind.ATTRIBUTE_MUTATION,
                        root_name,
                        f"attribute_mutation:{root_name}.{lhs.symbol_name}",
                    )
                )
            elif (
                lhs.kind == IRNodeKind.NAME_REF
                and lhs.symbol_name
                and rhs is not None
                and rhs.kind == IRNodeKind.NAME_REF
                and rhs.symbol_name
                and (
                    mutable_or_call_names is None
                    or lhs.symbol_name in mutable_or_call_names
                    or rhs.symbol_name in mutable_or_call_names
                )
            ):
                effects.append(
                    (
                        UnknownEffectKind.ALIASING,
                        rhs.symbol_name,
                        f"direct_variable_alias:{lhs.symbol_name}={rhs.symbol_name}",
                    )
                )

    # Scan calls inside statement for reflection or container-mutating method calls
    stack: list[IRNode] = [root]
    while stack:
        cur = stack.pop()
        if cur is not root and cur.kind in {
            IRNodeKind.FUNCTION,
            IRNodeKind.ASYNC_FUNCTION,
            IRNodeKind.CLASS,
        }:
            continue
        if cur.kind == IRNodeKind.CALL and cur.child_ids:
            callee = by_id.get(cur.child_ids[0])
            if callee is not None:
                if callee.kind == IRNodeKind.NAME_REF and callee.symbol_name in _REFLECTION_NAMES:
                    effects.append(
                        (
                            UnknownEffectKind.REFLECTION,
                            callee.symbol_name,
                            f"reflection_call:{callee.symbol_name}",
                        )
                    )
                elif (
                    callee.kind == IRNodeKind.ATTRIBUTE
                    and callee.symbol_name in _MUTATING_COLLECTION_METHODS
                ):
                    recv = _collect_root_name(callee, by_id)
                    if recv:
                        non_kill_names.add(recv)
                    effects.append(
                        (
                            UnknownEffectKind.MUTABLE_CONTAINER,
                            recv,
                            f"container_mutating_method:{recv}.{callee.symbol_name}",
                        )
                    )
        for cid in reversed(cur.child_ids):
            ch = by_id.get(cid)
            if ch is not None:
                stack.append(ch)

    return effects, non_kill_names


def _classify_def_kind(st: CFGStatement) -> DefKind:
    if st.kind == IRNodeKind.ASSIGNMENT:
        if st.cst_type == "augmented_assignment":
            return DefKind.AUGMENTED_ASSIGNMENT
        return DefKind.ASSIGNMENT
    if st.kind == IRNodeKind.LOOP and st.cst_type == "for_statement":
        return DefKind.FOR_TARGET
    if st.kind == IRNodeKind.TRY_EXCEPT and st.cst_type == "except_clause":
        return DefKind.EXCEPT_BINDING
    if st.kind == IRNodeKind.IMPORT:
        return DefKind.IMPORT
    if st.kind in {IRNodeKind.FUNCTION, IRNodeKind.ASYNC_FUNCTION}:
        return DefKind.FUNCTION_DEF
    if st.kind == IRNodeKind.CLASS:
        return DefKind.CLASS_DEF
    return DefKind.ASSIGNMENT


def build_function_dfg(
    cfg: FunctionCFG,
    ir_module: IRModule,
    mod_sym: ModuleSymbolTable,
    *,
    call_by_ir: dict[str, CallResolutionRecord] | None = None,
    max_worklist_iterations: int | None = None,
) -> FunctionDFG:
    """Construct a monotone reaching-definitions DFG over one FunctionCFG."""
    dfg_id = _stable_id("dfg", cfg.cfg_id, cfg.qualified_name)
    by_id = {n.node_id: n for n in ir_module.nodes}
    call_map = call_by_ir or {}

    scope_by_ir: dict[str, ScopeRecord] = {sc.ir_node_id: sc for sc in mod_sym.scopes}
    fn_scope = scope_by_ir.get(cfg.ir_node_id)

    sym_by_name_in_scope: dict[str, SymbolRecord] = {}
    if fn_scope is not None:
        for s in mod_sym.symbols:
            if s.scope_id == fn_scope.scope_id and s.name not in sym_by_name_in_scope:
                sym_by_name_in_scope[s.name] = s

    ref_by_ir: dict[str, ReferenceRecord] = {r.ir_node_id: r for r in mod_sym.references}

    # Global / nonlocal / captured variable names cannot be strongly killed safely
    conservative_names: set[str] = set()
    if fn_scope is not None:
        conservative_names.update(fn_scope.global_names)
        conservative_names.update(fn_scope.nonlocal_names)
        for cap in mod_sym.closure_captures:
            if cap.outer_scope_id == fn_scope.scope_id or (
                cap.inner_scope_id == fn_scope.scope_id and cap.is_nonlocal
            ):
                conservative_names.add(cap.symbol_name)

    blocks_by_id = {b.block_id: b for b in cfg.blocks}
    reachable_blocks = [b for b in cfg.blocks if b.is_reachable_from_entry]

    # Pre-scan statements for unknown effects & aliasing-ineligible names
    effects: list[UnknownEffectRecord] = []
    seen_effect_keys: set[tuple[str, str, str, str | None]] = set()

    def _add_effect(
        kind: UnknownEffectKind,
        var_name: str | None,
        block: CFGBlock,
        st: CFGStatement | None,
        reason: str,
        span: SourceSpan | None,
        ir_node_id: str | None,
    ) -> None:
        key = (kind.value, block.block_id, st.statement_id if st else "", var_name)
        if key in seen_effect_keys:
            return
        seen_effect_keys.add(key)
        eid = _stable_id("dfgef", dfg_id, kind.value, block.block_id, str(len(effects)), reason)
        ev = (
            EvidenceProvenance(
                file_id=cfg.file_id,
                relative_path=cfg.relative_path,
                ir_node_id=ir_node_id,
                span=span,
                rule=f"dfg_effect_{kind.value.lower()}",
            )
            if ir_node_id is not None and span is not None
            else None
        )
        effects.append(
            UnknownEffectRecord(
                effect_id=eid,
                kind=kind,
                variable_name=var_name,
                block_id=block.block_id,
                statement_id=st.statement_id if st else None,
                ir_node_id=ir_node_id,
                span=span,
                reason=reason,
                evidence=ev,
            )
        )

    # Identify variables passed into calls, subscripted, or accessed as attributes for alias gating
    mutable_or_call_names: set[str] = set()
    for blk in reachable_blocks:
        for st in blk.statements:
            root = by_id.get(st.ir_node_id)
            if root is None:
                continue
            scan: list[IRNode] = [root]
            while scan:
                cur = scan.pop()
                if cur is not root and cur.kind in {
                    IRNodeKind.FUNCTION,
                    IRNodeKind.ASYNC_FUNCTION,
                    IRNodeKind.CLASS,
                }:
                    continue
                if cur.kind in {IRNodeKind.SUBSCRIPT, IRNodeKind.ATTRIBUTE}:
                    rname = _collect_root_name(cur, by_id)
                    if rname:
                        mutable_or_call_names.add(rname)
                elif cur.kind == IRNodeKind.CALL:
                    for cid in cur.child_ids[1:]:
                        arg = by_id.get(cid)
                        if arg is not None:
                            if arg.kind == IRNodeKind.NAME_REF and arg.symbol_name:
                                mutable_or_call_names.add(arg.symbol_name)
                            elif arg.kind == IRNodeKind.ASSIGNMENT and arg.child_ids:
                                rhs_a = by_id.get(arg.child_ids[-1])
                                if (
                                    rhs_a is not None
                                    and rhs_a.kind == IRNodeKind.NAME_REF
                                    and rhs_a.symbol_name
                                ):
                                    mutable_or_call_names.add(rhs_a.symbol_name)
                for cid in cur.child_ids:
                    ch = by_id.get(cid)
                    if ch is not None:
                        scan.append(ch)

    for blk in reachable_blocks:
        if blk.kind == CFGBlockKind.UNSUPPORTED:
            _add_effect(
                UnknownEffectKind.UNSUPPORTED_CONSTRUCT,
                None,
                blk,
                blk.statements[0] if blk.statements else None,
                blk.unsupported_reason or f"unsupported_cfg_block:{blk.label}",
                blk.span,
                blk.statements[0].ir_node_id if blk.statements else None,
            )
        for st in blk.statements:
            ir_effects, non_kill = _collect_non_scalar_targets_and_aliases(
                st, by_id, mutable_or_call_names=mutable_or_call_names
            )
            conservative_names.update(non_kill)
            for ekind, vname, reason in ir_effects:
                _add_effect(ekind, vname, blk, st, reason, st.span, st.ir_node_id)
            for cid in st.call_ir_node_ids:
                crec = call_map.get(cid)
                if crec is not None:
                    if crec.is_dynamic:
                        _add_effect(
                            UnknownEffectKind.DYNAMIC_DISPATCH,
                            crec.raw_callee,
                            blk,
                            st,
                            f"dynamic_call:{crec.raw_callee}",
                            crec.call_span,
                            cid,
                        )
                    elif crec.status == CallTargetStatus.EXTERNAL:
                        _add_effect(
                            UnknownEffectKind.EXTERNAL_CALL,
                            crec.external_target or crec.raw_callee,
                            blk,
                            st,
                            f"external_call:{crec.raw_callee}",
                            crec.call_span,
                            cid,
                        )
                    elif crec.status in {CallTargetStatus.UNRESOLVED, CallTargetStatus.UNSUPPORTED}:
                        _add_effect(
                            UnknownEffectKind.DYNAMIC_DISPATCH,
                            crec.raw_callee,
                            blk,
                            st,
                            f"{crec.status.value.lower()}_call:{crec.raw_callee}",
                            crec.call_span,
                            cid,
                        )

    # Create explicit definitions: parameters at entry, UNBOUND_SENTINEL per referenced/assigned var,
    # and statement-level definitions
    definitions: list[DataFlowDefinition] = []
    defs_by_var: dict[str, list[str]] = {}
    strong_defs_by_var: dict[str, list[str]] = {}
    unbound_sentinel_by_var: dict[str, str] = {}
    entry_block = blocks_by_id[cfg.entry_block_id]
    entry_span = _span_of_block(entry_block, cfg)

    all_var_names: set[str] = set()
    param_names: set[str] = set()
    if fn_scope is not None:
        for s in mod_sym.symbols:
            if s.scope_id == fn_scope.scope_id and s.kind == SymbolKind.PARAMETER:
                param_names.add(s.name)
                all_var_names.add(s.name)
                did = _stable_id("dfd", dfg_id, "param", s.name, s.symbol_id)
                d_rec = DataFlowDefinition(
                    def_id=did,
                    variable_name=s.name,
                    symbol_id=s.symbol_id,
                    def_kind=DefKind.PARAMETER,
                    block_id=cfg.entry_block_id,
                    statement_id=None,
                    ir_node_id=s.ir_node_id,
                    span=s.declaration_span,
                    is_strong_kill_eligible=s.name not in conservative_names,
                    evidence=s.evidence,
                )
                definitions.append(d_rec)
                defs_by_var.setdefault(s.name, []).append(did)
                if d_rec.is_strong_kill_eligible:
                    strong_defs_by_var.setdefault(s.name, []).append(did)

    for blk in reachable_blocks:
        for st in blk.statements:
            all_var_names.update(st.defined_names)
            all_var_names.update(st.used_names)

    for vname in sorted(all_var_names):
        if vname in param_names:
            continue
        did = _stable_id("dfd", dfg_id, "unbound", vname)
        sym = sym_by_name_in_scope.get(vname)
        d_rec = DataFlowDefinition(
            def_id=did,
            variable_name=vname,
            symbol_id=sym.symbol_id if sym is not None else None,
            def_kind=DefKind.UNBOUND_SENTINEL,
            block_id=cfg.entry_block_id,
            statement_id=None,
            ir_node_id=cfg.ir_node_id,
            span=entry_span,
            is_strong_kill_eligible=False,
            evidence=None,
        )
        definitions.append(d_rec)
        unbound_sentinel_by_var[vname] = did
        defs_by_var.setdefault(vname, []).append(did)

    stmt_def_ids: dict[tuple[str, str], list[str]] = {}
    for blk in reachable_blocks:
        for st in blk.statements:
            dkind = _classify_def_kind(st)
            for vname in st.defined_names:
                is_scalar_kill = (
                    vname not in conservative_names and dkind != DefKind.CONSERVATIVE_EFFECT
                )
                sym = sym_by_name_in_scope.get(vname)
                did = _stable_id("dfd", dfg_id, blk.block_id, st.statement_id, vname)
                d_rec = DataFlowDefinition(
                    def_id=did,
                    variable_name=vname,
                    symbol_id=sym.symbol_id if sym is not None else None,
                    def_kind=dkind,
                    block_id=blk.block_id,
                    statement_id=st.statement_id,
                    ir_node_id=st.ir_node_id,
                    span=st.span,
                    is_strong_kill_eligible=is_scalar_kill,
                    evidence=EvidenceProvenance(
                        file_id=cfg.file_id,
                        relative_path=cfg.relative_path,
                        ir_node_id=st.ir_node_id,
                        span=st.span,
                        rule=f"dfg_def_{dkind.value.lower()}",
                    ),
                )
                definitions.append(d_rec)
                defs_by_var.setdefault(vname, []).append(did)
                stmt_def_ids.setdefault((st.statement_id, vname), []).append(did)
                if is_scalar_kill:
                    strong_defs_by_var.setdefault(vname, []).append(did)

    # Compute GEN/KILL transfer sets per reachable block cleanly respecting sequential order
    block_gen: dict[str, set[str]] = {b.block_id: set() for b in reachable_blocks}
    block_kill_vars: dict[str, set[str]] = {b.block_id: set() for b in reachable_blocks}
    for blk in reachable_blocks:
        local_gen: set[str] = set()
        local_kill_vars: set[str] = set()
        for st in blk.statements:
            for vname in st.defined_names:
                dids = stmt_def_ids.get((st.statement_id, vname), [])
                if not dids:
                    continue
                if vname not in conservative_names:
                    # Kill all prior definitions for this variable (including earlier defs in this block)
                    for prev_did in list(local_gen):
                        if prev_did in defs_by_var.get(vname, ()):
                            local_gen.discard(prev_did)
                    local_kill_vars.add(vname)
                local_gen.update(dids)
        block_gen[blk.block_id] = local_gen
        block_kill_vars[blk.block_id] = local_kill_vars

    # Build predecessor map over reachable blocks
    reach_set = {b.block_id for b in reachable_blocks}
    preds: dict[str, list[str]] = {bid: [] for bid in reach_set}
    succs: dict[str, list[str]] = {bid: [] for bid in reach_set}
    for e in cfg.edges:
        if e.source_block_id in reach_set and e.target_block_id in reach_set:
            preds[e.target_block_id].append(e.source_block_id)
            succs[e.source_block_id].append(e.target_block_id)

    entry_seed: set[str] = {
        *(did for p in param_names for did in defs_by_var.get(p, ()) if did.startswith("dfd_")),
    }
    # Separate parameter defs cleanly + unbound sentinels
    param_def_ids = {d.def_id for d in definitions if d.def_kind == DefKind.PARAMETER}
    entry_seed = param_def_ids | set(unbound_sentinel_by_var.values())

    in_sets: dict[str, set[str]] = {bid: set() for bid in reach_set}
    out_sets: dict[str, set[str]] = {bid: set() for bid in reach_set}
    in_sets[cfg.entry_block_id] = set(entry_seed)
    out_sets[cfg.entry_block_id] = set(entry_seed)

    # Monotone worklist fixpoint
    bound = (
        max_worklist_iterations
        if max_worklist_iterations is not None
        else max(64, len(reachable_blocks) * 20)
    )
    queue: deque[str] = deque(b.block_id for b in reachable_blocks)
    in_queue: set[str] = set(queue)
    iterations = 0
    converged = True
    diagnostics = list(cfg.diagnostics)

    while queue:
        if iterations >= bound:
            converged = False
            diagnostics.append(
                Diagnostic(
                    code=DiagnosticCode.RESOURCE_LIMIT_EXCEEDED,
                    severity=DiagnosticSeverity.WARNING,
                    file_id=cfg.file_id,
                    relative_path=cfg.relative_path,
                    message=f"DFG reaching-definitions worklist exceeded bound={bound} iterations",
                )
            )
            break
        iterations += 1
        bid = queue.popleft()
        in_queue.discard(bid)

        if bid == cfg.entry_block_id:
            new_in = set(entry_seed)
            for p_id in preds.get(bid, ()):
                new_in |= out_sets[p_id]
        else:
            new_in = set()
            for p_id in preds.get(bid, ()):
                new_in |= out_sets[p_id]

        kill_ids: set[str] = set()
        for kv in block_kill_vars[bid]:
            kill_ids.update(defs_by_var.get(kv, ()))
        for st in blocks_by_id[bid].statements:
            for vname in st.defined_names:
                s_did = unbound_sentinel_by_var.get(vname)
                if s_did is not None:
                    kill_ids.add(s_did)

        new_out = (new_in - kill_ids) | block_gen[bid]
        in_sets[bid] = new_in
        if new_out != out_sets[bid]:
            out_sets[bid] = new_out
            for s_id in succs.get(bid, ()):
                if s_id not in in_queue:
                    queue.append(s_id)
                    in_queue.add(s_id)

    # Compute exact intra-block reaching defs at each statement use site
    def_obj_by_id = {d.def_id: d for d in definitions}
    uses: list[DataFlowUse] = []
    edges: list[DataFlowEdge] = []
    pot_unbound_vars: set[str] = set()

    for blk in reachable_blocks:
        cur_reach = set(in_sets[blk.block_id])
        is_unsup_block = blk.kind == CFGBlockKind.UNSUPPORTED
        for st in blk.statements:
            # 1) Uses happen before writes in Python assignment evaluation
            for vname in st.used_names:
                v_defs = defs_by_var.get(vname, [])
                reaching = sorted(did for did in cur_reach if did in v_defs)
                sentinel_id = unbound_sentinel_by_var.get(vname)
                has_sentinel = sentinel_id is not None and sentinel_id in reaching
                non_sentinel = [
                    did
                    for did in reaching
                    if def_obj_by_id[did].def_kind != DefKind.UNBOUND_SENTINEL
                ]

                def_unbound = bool(has_sentinel and not non_sentinel)
                pot_unbound = bool(has_sentinel and non_sentinel)
                if def_unbound or pot_unbound:
                    pot_unbound_vars.add(vname)

                # Determine DataFlowEdgeKind
                has_effect_on_var = any(ef.variable_name == vname for ef in effects)
                if is_unsup_block:
                    dep_kind = DataFlowEdgeKind.UNSUPPORTED_OPERATION
                elif def_unbound:
                    dep_kind = DataFlowEdgeKind.UNRESOLVED_DEPENDENCY
                elif (
                    not converged
                    or pot_unbound
                    or len(non_sentinel) > 1
                    or vname in conservative_names
                    or has_effect_on_var
                    or not non_sentinel
                ):
                    dep_kind = DataFlowEdgeKind.POSSIBLE_DEPENDENCY
                else:
                    dep_kind = DataFlowEdgeKind.DEFINITE_DEPENDENCY

                sym_id = None
                for r_ir in (st.ir_node_id,):
                    rrec = ref_by_ir.get(r_ir)
                    if rrec is not None and rrec.name == vname and rrec.target_symbol_id:
                        sym_id = rrec.target_symbol_id
                if sym_id is None and vname in sym_by_name_in_scope:
                    sym_id = sym_by_name_in_scope[vname].symbol_id

                uid = _stable_id("dfu", dfg_id, blk.block_id, st.statement_id, vname)
                u_ev = EvidenceProvenance(
                    file_id=cfg.file_id,
                    relative_path=cfg.relative_path,
                    ir_node_id=st.ir_node_id,
                    span=st.span,
                    rule="dfg_use_site",
                )
                uses.append(
                    DataFlowUse(
                        use_id=uid,
                        variable_name=vname,
                        symbol_id=sym_id,
                        block_id=blk.block_id,
                        statement_id=st.statement_id,
                        ir_node_id=st.ir_node_id,
                        span=st.span,
                        reaching_def_ids=tuple(reaching),
                        is_potentially_unbound=pot_unbound,
                        is_definitely_unbound=def_unbound,
                        dependency_kind=dep_kind,
                        evidence=u_ev,
                    )
                )

                for did in reaching:
                    d_obj = def_obj_by_id[did]
                    e_kind = (
                        DataFlowEdgeKind.UNRESOLVED_DEPENDENCY
                        if d_obj.def_kind == DefKind.UNBOUND_SENTINEL
                        else dep_kind
                    )
                    eid = _stable_id("dfe", dfg_id, did, uid)
                    edges.append(
                        DataFlowEdge(
                            edge_id=eid,
                            kind=e_kind,
                            source_def_id=did,
                            target_use_id=uid,
                            target_statement_id=st.statement_id,
                            variable_name=vname,
                            source_block_id=d_obj.block_id,
                            target_block_id=blk.block_id,
                            reason=(
                                "unbound_entry_path"
                                if d_obj.def_kind == DefKind.UNBOUND_SENTINEL
                                else f"reaching_{d_obj.def_kind.value.lower()}"
                            ),
                            evidence=u_ev,
                        )
                    )

            # 2) Then apply statement definitions to intra-block state
            for vname in st.defined_names:
                dids = stmt_def_ids.get((st.statement_id, vname), [])
                s_did = unbound_sentinel_by_var.get(vname)
                if s_did is not None:
                    cur_reach.discard(s_did)
                if vname not in conservative_names:
                    for old_id in defs_by_var.get(vname, ()):
                        cur_reach.discard(old_id)
                cur_reach.update(dids)

    if not converged or cfg.completeness == "INCOMPLETE":
        comp = "INCOMPLETE"
    elif cfg.completeness == "PARTIAL" or effects:
        comp = "PARTIAL"
    else:
        comp = "COMPLETE"

    return FunctionDFG(
        dfg_id=dfg_id,
        cfg_id=cfg.cfg_id,
        function_symbol_id=cfg.function_symbol_id,
        function_name=cfg.function_name,
        qualified_name=cfg.qualified_name,
        file_id=cfg.file_id,
        relative_path=cfg.relative_path,
        definitions=tuple(definitions),
        uses=tuple(uses),
        edges=tuple(edges),
        unknown_effects=tuple(effects),
        potentially_unbound_variables=tuple(sorted(pot_unbound_vars)),
        reaching_in_by_block={k: tuple(sorted(v)) for k, v in sorted(in_sets.items())},
        reaching_out_by_block={k: tuple(sorted(v)) for k, v in sorted(out_sets.items())},
        worklist_iterations=iterations,
        max_iterations_bound=bound,
        converged=converged,
        completeness=comp,
        diagnostics=tuple(diagnostics),
    )


def build_repository_dfgs(
    cfg_set: RepositoryCFGSet,
    ir_document: IRDocument,
    symbol_table: RepositorySymbolTable,
    *,
    call_result: CallResolutionResult | None = None,
    max_worklist_iterations: int | None = None,
) -> RepositoryDFGSet:
    """Construct conservative FunctionDFGs deterministically for every FunctionCFG."""
    ir_by_file: dict[str, IRModule] = {m.file_id: m for m in ir_document.modules}
    sym_by_file: dict[str, ModuleSymbolTable] = {m.file_id: m for m in symbol_table.modules}
    call_by_ir: dict[str, CallResolutionRecord] = (
        {c.call_ir_node_id: c for c in call_result.calls} if call_result is not None else {}
    )

    fn_dfgs: list[FunctionDFG] = []
    for cfg in cfg_set.function_cfgs:
        ir_mod = ir_by_file.get(cfg.file_id)
        mod_sym = sym_by_file.get(cfg.file_id)
        if ir_mod is None or mod_sym is None:
            continue
        fn_dfgs.append(
            build_function_dfg(
                cfg,
                ir_mod,
                mod_sym,
                call_by_ir=call_by_ir,
                max_worklist_iterations=max_worklist_iterations,
            )
        )

    if cfg_set.completeness == "INCOMPLETE" or any(d.completeness == "INCOMPLETE" for d in fn_dfgs):
        comp = "INCOMPLETE"
    elif cfg_set.completeness == "PARTIAL" or any(d.completeness == "PARTIAL" for d in fn_dfgs):
        comp = "PARTIAL"
    else:
        comp = "COMPLETE"

    dfg_set = RepositoryDFGSet(
        repo_id=cfg_set.repo_id,
        snapshot_id=cfg_set.snapshot_id,
        function_dfgs=tuple(fn_dfgs),
        completeness=comp,
        diagnostics=tuple(diag for d in fn_dfgs for diag in d.diagnostics[:8]),
    )
    return dfg_set.model_copy(update={"content_hash": compute_dfg_hash(dfg_set)})
