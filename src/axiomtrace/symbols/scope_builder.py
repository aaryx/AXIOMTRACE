"""Deterministic Python lexical scope and symbol table builder over Normalized IR."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import PurePosixPath

from axiomtrace.core.diagnostics import (
    Diagnostic,
    DiagnosticCode,
    DiagnosticSeverity,
    DiagnosticSpan,
)
from axiomtrace.core.identifiers import (
    compute_reference_id,
    compute_scope_id,
    compute_symbol_id,
)
from axiomtrace.ir.nodes import IRDocument, IRModule, IRNode, IRNodeKind
from axiomtrace.ir.source_span import SourceSpan
from axiomtrace.symbols.models import (
    ClosureCaptureRecord,
    EvidenceProvenance,
    ModuleSymbolTable,
    ReferenceKind,
    ReferenceRecord,
    ReferenceResolutionStatus,
    RepositorySymbolTable,
    ScopeKind,
    ScopeRecord,
    SymbolKind,
    SymbolRecord,
    SymbolResolutionStatus,
    UnsupportedSymbolConstruct,
)
from axiomtrace.symbols.serialization import compute_symbol_table_hash

_DYNAMIC_BUILTINS = frozenset(
    {
        "eval",
        "exec",
        "globals",
        "locals",
        "setattr",
        "delattr",
        "getattr",
        "__import__",
    }
)

_PYTHON_BUILTINS = frozenset(
    {
        "False",
        "None",
        "True",
        "abs",
        "all",
        "any",
        "ascii",
        "bin",
        "bool",
        "breakpoint",
        "bytearray",
        "bytes",
        "callable",
        "chr",
        "classmethod",
        "compile",
        "complex",
        "dict",
        "dir",
        "divmod",
        "enumerate",
        "filter",
        "float",
        "format",
        "frozenset",
        "hasattr",
        "hash",
        "hex",
        "id",
        "input",
        "int",
        "isinstance",
        "issubclass",
        "iter",
        "len",
        "list",
        "map",
        "max",
        "memoryview",
        "min",
        "next",
        "object",
        "oct",
        "open",
        "ord",
        "pow",
        "print",
        "property",
        "range",
        "repr",
        "reversed",
        "round",
        "set",
        "slice",
        "sorted",
        "staticmethod",
        "str",
        "sum",
        "super",
        "tuple",
        "type",
        "vars",
        "zip",
        "BaseException",
        "Exception",
        "ArithmeticError",
        "AssertionError",
        "AttributeError",
        "EOFError",
        "FileExistsError",
        "FileNotFoundError",
        "ImportError",
        "IndexError",
        "KeyError",
        "LookupError",
        "ModuleNotFoundError",
        "NameError",
        "NotImplementedError",
        "OSError",
        "OverflowError",
        "PermissionError",
        "RuntimeError",
        "StopIteration",
        "SyntaxError",
        "TypeError",
        "ValueError",
        "ZeroDivisionError",
    }
)

_TARGET_CONTAINERS = frozenset(
    {"pattern_list", "tuple_pattern", "list_pattern", "as_pattern_target", "list_splat_pattern"}
)


def _deterministic_id(prefix: str, *parts: str) -> str:
    h = hashlib.sha256()
    for part in parts:
        h.update(part.encode("utf-8"))
        h.update(b"\x00")
    return f"{prefix}_{h.hexdigest()[:24]}"


def module_name_from_path(relative_path: str) -> str:
    """Convert a repository-relative POSIX Python path into a dotted module name."""
    pure = PurePosixPath(relative_path)
    parts = list(pure.parts)
    if not parts:
        return "<module>"
    if parts[-1] == "__init__.py":
        parts = parts[:-1]
        return ".".join(parts) if parts else "__init__"
    if parts[-1].endswith(".py"):
        parts[-1] = parts[-1][:-3]
    return ".".join(parts)


def _find_header_paren_end(source_bytes: bytes | None, start: int, end: int) -> int | None:
    """Find the byte offset just after the header's balanced `(...)` before body `:`."""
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
            if b in (34, 39):  # '"' or "'"
                in_quote = b
            elif b == 58 and depth == 0:  # ':' terminates header before parens appear
                return None
            elif b == 40:  # '('
                depth += 1
            elif b == 41 and depth > 0:  # ')'
                depth -= 1
                if depth == 0:
                    return pos + 1
        pos += 1
    return None


@dataclass
class _MutableScope:
    scope_id: str
    kind: ScopeKind
    name: str
    qualified_name: str
    parent_scope_id: str | None
    file_id: str
    relative_path: str
    span: SourceSpan
    ir_node_id: str
    child_scope_ids: list[str] = field(default_factory=list)
    global_names: list[str] = field(default_factory=list)
    nonlocal_names: list[str] = field(default_factory=list)
    bindings: dict[str, SymbolRecord] = field(default_factory=dict)


def _extract_target_names(
    node: IRNode,
    by_id: dict[str, IRNode],
) -> list[IRNode]:
    """Iteratively extract bound identifier nodes from assignment/loop/as targets."""
    found: list[IRNode] = []
    stack: list[IRNode] = [node]
    while stack:
        cur = stack.pop()
        if cur.kind == IRNodeKind.NAME_REF and cur.symbol_name:
            found.append(cur)
        elif cur.cst_type in _TARGET_CONTAINERS or cur.kind == IRNodeKind.COLLECTION:
            for cid in reversed(cur.child_ids):
                child = by_id.get(cid)
                if child is not None:
                    stack.append(child)
    return found


def _extract_param_ident(param_node: IRNode, by_id: dict[str, IRNode]) -> IRNode | None:
    if param_node.kind == IRNodeKind.NAME_REF and param_node.symbol_name:
        return param_node
    for cid in param_node.child_ids:
        child = by_id.get(cid)
        if child is not None and child.kind == IRNodeKind.NAME_REF and child.symbol_name:
            return child
    return None


def _build_evidence(
    file_id: str,
    relative_path: str,
    node: IRNode,
    rule: str,
) -> EvidenceProvenance:
    return EvidenceProvenance(
        file_id=file_id,
        relative_path=relative_path,
        ir_node_id=node.node_id,
        span=node.span,
        rule=rule,
    )


def _diagnostic_span(span: SourceSpan) -> DiagnosticSpan:
    return DiagnosticSpan(
        start_byte=span.start_byte,
        end_byte=span.end_byte,
        start_line=span.start_line,
        start_column=span.start_column,
        end_line=span.end_line,
        end_column=span.end_column,
    )


def _bind_symbol(
    scope: _MutableScope,
    *,
    name: str,
    kind: SymbolKind,
    node: IRNode,
    snapshot_id: str,
    rule: str,
    status: SymbolResolutionStatus = SymbolResolutionStatus.RESOLVED,
    declaration_nodes: set[str],
    symbols_out: list[SymbolRecord],
) -> SymbolRecord:
    declaration_nodes.add(node.node_id)
    existing = scope.bindings.get(name)
    if existing is not None:
        return existing
    qname = f"{scope.qualified_name}.{name}"
    sym_id = compute_symbol_id(
        snapshot_id,
        scope.file_id,
        qname,
        kind.value,
        node.span.start_byte,
        node.span.end_byte,
    )
    rec = SymbolRecord(
        symbol_id=sym_id,
        name=name,
        qualified_name=qname,
        kind=kind,
        scope_id=scope.scope_id,
        file_id=scope.file_id,
        relative_path=scope.relative_path,
        snapshot_id=snapshot_id,
        declaration_span=node.span,
        ir_node_id=node.node_id,
        resolution_status=status,
        evidence=_build_evidence(scope.file_id, scope.relative_path, node, rule),
    )
    scope.bindings[name] = rec
    symbols_out.append(rec)
    return rec


def _collect_import_local_bindings(
    import_node: IRNode,
    by_id: dict[str, IRNode],
    scope: _MutableScope,
    snapshot_id: str,
    declaration_nodes: set[str],
    suppress_ref_nodes: set[str],
    symbols_out: list[SymbolRecord],
    unsupported_out: list[UnsupportedSymbolConstruct],
) -> None:
    """Bind local names introduced by static `import` / `from ... import` statements."""
    # Prevent raw import module identifiers from masquerading as unresolved reads in M03.1
    walk = [import_node]
    while walk:
        cur = walk.pop()
        suppress_ref_nodes.add(cur.node_id)
        for cid in cur.child_ids:
            child = by_id.get(cid)
            if child is not None:
                walk.append(child)

    children = [by_id[cid] for cid in import_node.child_ids if cid in by_id]
    if import_node.cst_type == "import_statement":
        for child in children:
            if child.cst_type == "aliased_import" and child.child_ids:
                alias_node = by_id.get(child.child_ids[-1])
                if alias_node is not None and alias_node.symbol_name:
                    _bind_symbol(
                        scope,
                        name=alias_node.symbol_name,
                        kind=SymbolKind.IMPORT_ALIAS,
                        node=alias_node,
                        snapshot_id=snapshot_id,
                        rule="import_alias",
                        status=SymbolResolutionStatus.IMPORTED_BINDING,
                        declaration_nodes=declaration_nodes,
                        symbols_out=symbols_out,
                    )
            elif child.cst_type == "dotted_name" and child.child_ids:
                root_mod = by_id.get(child.child_ids[0])
                if root_mod is not None and root_mod.symbol_name:
                    _bind_symbol(
                        scope,
                        name=root_mod.symbol_name,
                        kind=SymbolKind.IMPORT_ALIAS,
                        node=root_mod,
                        snapshot_id=snapshot_id,
                        rule="import_root_module",
                        status=SymbolResolutionStatus.IMPORTED_BINDING,
                        declaration_nodes=declaration_nodes,
                        symbols_out=symbols_out,
                    )
    elif import_node.cst_type == "import_from_statement":
        # Child 0 is the source module (`dotted_name` or `relative_import`); children[1:] are items
        for child in children[1:]:
            if child.cst_type == "wildcard_import":
                unsupported_out.append(
                    UnsupportedSymbolConstruct(
                        record_id=_deterministic_id(
                            "unsym", scope.file_id, child.node_id, "wildcard_import"
                        ),
                        file_id=scope.file_id,
                        relative_path=scope.relative_path,
                        scope_id=scope.scope_id,
                        ir_node_id=child.node_id,
                        construct_kind="wildcard_import",
                        reason="Wildcard import introduces unbounded implicit names",
                        span=child.span,
                    )
                )
            elif child.cst_type == "aliased_import" and child.child_ids:
                alias_node = by_id.get(child.child_ids[-1])
                if alias_node is not None and alias_node.symbol_name:
                    _bind_symbol(
                        scope,
                        name=alias_node.symbol_name,
                        kind=SymbolKind.IMPORT_ALIAS,
                        node=alias_node,
                        snapshot_id=snapshot_id,
                        rule="from_import_alias",
                        status=SymbolResolutionStatus.IMPORTED_BINDING,
                        declaration_nodes=declaration_nodes,
                        symbols_out=symbols_out,
                    )
            elif child.cst_type == "dotted_name" and child.child_ids:
                item_node = by_id.get(child.child_ids[-1])
                if item_node is not None and item_node.symbol_name:
                    _bind_symbol(
                        scope,
                        name=item_node.symbol_name,
                        kind=SymbolKind.IMPORT_ALIAS,
                        node=item_node,
                        snapshot_id=snapshot_id,
                        rule="from_import_name",
                        status=SymbolResolutionStatus.IMPORTED_BINDING,
                        declaration_nodes=declaration_nodes,
                        symbols_out=symbols_out,
                    )
            elif child.kind == IRNodeKind.NAME_REF and child.symbol_name:
                _bind_symbol(
                    scope,
                    name=child.symbol_name,
                    kind=SymbolKind.IMPORT_ALIAS,
                    node=child,
                    snapshot_id=snapshot_id,
                    rule="from_import_name",
                    status=SymbolResolutionStatus.IMPORTED_BINDING,
                    declaration_nodes=declaration_nodes,
                    symbols_out=symbols_out,
                )


def build_module_symbol_table(
    ir_module: IRModule,
    *,
    source_bytes: bytes | None,
    snapshot_id: str,
    repo_id: str,
) -> ModuleSymbolTable:
    """Build lexical scopes, declarations, references, and closures for one IRModule."""
    del repo_id  # Reserved for cross-file metadata alignment in M03.2+
    mod_name = module_name_from_path(ir_module.relative_path)
    if not ir_module.nodes:
        empty_span = SourceSpan(
            start_byte=0,
            end_byte=0,
            start_line=1,
            start_column=0,
            end_line=1,
            end_column=0,
        )
        root_id = compute_scope_id(ir_module.file_id, ScopeKind.MODULE.value, mod_name, 0, 0)
        root_scope = ScopeRecord(
            scope_id=root_id,
            kind=ScopeKind.MODULE,
            name="<module>",
            qualified_name=mod_name,
            parent_scope_id=None,
            file_id=ir_module.file_id,
            relative_path=ir_module.relative_path,
            span=empty_span,
            ir_node_id=f"missing_{ir_module.file_id}",
        )
        return ModuleSymbolTable(
            file_id=ir_module.file_id,
            relative_path=ir_module.relative_path,
            module_name=mod_name,
            root_scope_id=root_id,
            scopes=(root_scope,),
            completeness=ir_module.completeness,
            diagnostics=ir_module.diagnostics,
        )

    by_id: dict[str, IRNode] = {n.node_id: n for n in ir_module.nodes}
    root_ir = ir_module.nodes[0]
    root_id = compute_scope_id(
        ir_module.file_id,
        ScopeKind.MODULE.value,
        mod_name,
        root_ir.span.start_byte,
        root_ir.span.end_byte,
    )
    root_mut = _MutableScope(
        scope_id=root_id,
        kind=ScopeKind.MODULE,
        name="<module>",
        qualified_name=mod_name,
        parent_scope_id=None,
        file_id=ir_module.file_id,
        relative_path=ir_module.relative_path,
        span=root_ir.span,
        ir_node_id=root_ir.node_id,
    )

    scopes_by_id: dict[str, _MutableScope] = {root_id: root_mut}
    scope_order: list[str] = [root_id]
    node_to_eval_scope: dict[str, str] = {}
    symbols_out: list[SymbolRecord] = []
    declaration_nodes: set[str] = set()
    suppress_ref_nodes: set[str] = set()
    unsupported_out: list[UnsupportedSymbolConstruct] = []
    diagnostics_out: list[Diagnostic] = list(ir_module.diagnostics)
    class_base_node_ids: set[str] = set()
    type_or_decorator_ref_kind: dict[str, ReferenceKind] = {}
    header_paren_end_by_node: dict[str, int | None] = {}
    pending_nonlocal_writes: list[tuple[str, IRNode]] = []
    pending_global_writes: list[tuple[str, IRNode]] = []

    def _new_child_scope(
        parent: _MutableScope,
        *,
        kind: ScopeKind,
        name: str,
        node: IRNode,
    ) -> _MutableScope:
        qname = f"{parent.qualified_name}.{name}"
        sid = compute_scope_id(
            ir_module.file_id,
            kind.value,
            qname,
            node.span.start_byte,
            node.span.end_byte,
        )
        # Disambiguate repeated anonymous comprehensions/lambdas at same qualified name
        if sid in scopes_by_id:
            qname = f"{qname}@{node.span.start_byte}"
            sid = compute_scope_id(
                ir_module.file_id,
                kind.value,
                qname,
                node.span.start_byte,
                node.span.end_byte,
            )
        sc = _MutableScope(
            scope_id=sid,
            kind=kind,
            name=name,
            qualified_name=qname,
            parent_scope_id=parent.scope_id,
            file_id=ir_module.file_id,
            relative_path=ir_module.relative_path,
            span=node.span,
            ir_node_id=node.node_id,
        )
        parent.child_scope_ids.append(sid)
        scopes_by_id[sid] = sc
        scope_order.append(sid)
        return sc

    # Pass 1: Build scope tree and collect declarations
    stack: list[tuple[IRNode, _MutableScope]] = [(root_ir, root_mut)]
    comp_counter = 0
    lambda_counter = 0

    while stack:
        node, cur_scope = stack.pop()
        node_to_eval_scope[node.node_id] = cur_scope.scope_id

        if node.kind in {IRNodeKind.FUNCTION, IRNodeKind.ASYNC_FUNCTION}:
            fn_name = node.symbol_name or f"<anon_fn_{node.span.start_byte}>"
            sym_kind = (
                SymbolKind.METHOD
                if cur_scope.kind == ScopeKind.CLASS
                else (
                    SymbolKind.ASYNC_FUNCTION
                    if node.kind == IRNodeKind.ASYNC_FUNCTION
                    else SymbolKind.FUNCTION
                )
            )
            fn_name_node = (
                by_id[node.child_ids[0]] if node.child_ids and node.child_ids[0] in by_id else node
            )
            _bind_symbol(
                cur_scope,
                name=fn_name,
                kind=sym_kind,
                node=fn_name_node,
                snapshot_id=snapshot_id,
                rule="function_definition",
                declaration_nodes=declaration_nodes,
                symbols_out=symbols_out,
            )
            sc_kind = (
                ScopeKind.ASYNC_FUNCTION
                if node.kind == IRNodeKind.ASYNC_FUNCTION
                else ScopeKind.FUNCTION
            )
            fn_scope = _new_child_scope(cur_scope, kind=sc_kind, name=fn_name, node=node)

            paren_end = _find_header_paren_end(
                source_bytes, node.span.start_byte, node.span.end_byte
            )
            header_paren_end_by_node[node.node_id] = paren_end

            body_children: list[IRNode] = []
            for idx, cid in enumerate(node.child_ids):
                child = by_id.get(cid)
                if child is None:
                    continue
                if idx == 0 and child.kind == IRNodeKind.NAME_REF and child.symbol_name == fn_name:
                    continue
                is_param = False
                if (
                    child.kind == IRNodeKind.PARAMETER
                    or child.kind == IRNodeKind.NAME_REF
                    and (paren_end is None or child.span.end_byte <= paren_end)
                ):
                    is_param = True
                if is_param:
                    p_ident = _extract_param_ident(child, by_id)
                    if p_ident is not None and p_ident.symbol_name:
                        _bind_symbol(
                            fn_scope,
                            name=p_ident.symbol_name,
                            kind=SymbolKind.PARAMETER,
                            node=p_ident,
                            snapshot_id=snapshot_id,
                            rule="parameter_declaration",
                            declaration_nodes=declaration_nodes,
                            symbols_out=symbols_out,
                        )
                    # Still inspect default value / type annotation expressions inside parameter
                    for sub_cid in child.child_ids:
                        sub = by_id.get(sub_cid)
                        if sub is not None and sub is not p_ident:
                            body_children.append(sub)
                else:
                    body_children.append(child)

            for child in reversed(body_children):
                stack.append((child, fn_scope))
            continue

        if node.kind == IRNodeKind.CLASS:
            cls_name = node.symbol_name or f"<anon_class_{node.span.start_byte}>"
            cls_name_node = (
                by_id[node.child_ids[0]] if node.child_ids and node.child_ids[0] in by_id else node
            )
            _bind_symbol(
                cur_scope,
                name=cls_name,
                kind=SymbolKind.CLASS,
                node=cls_name_node,
                snapshot_id=snapshot_id,
                rule="class_definition",
                declaration_nodes=declaration_nodes,
                symbols_out=symbols_out,
            )
            cls_scope = _new_child_scope(cur_scope, kind=ScopeKind.CLASS, name=cls_name, node=node)
            paren_end = _find_header_paren_end(
                source_bytes, node.span.start_byte, node.span.end_byte
            )

            for idx, cid in enumerate(reversed(node.child_ids)):
                child = by_id.get(cid)
                if child is None:
                    continue
                if child.node_id == cls_name_node.node_id and idx == len(node.child_ids) - 1:
                    continue
                # Base class expressions in header evaluate in enclosing scope, not class scope
                if paren_end is not None and child.span.end_byte <= paren_end:
                    class_base_node_ids.add(child.node_id)
                    stack.append((child, cur_scope))
                else:
                    stack.append((child, cls_scope))
            continue

        if node.kind == IRNodeKind.COMPREHENSION:
            comp_counter += 1
            comp_scope = _new_child_scope(
                cur_scope,
                kind=ScopeKind.COMPREHENSION,
                name=f"<comprehension_{comp_counter}>",
                node=node,
            )
            first_for_seen = False
            for cid in reversed(node.child_ids):
                child = by_id.get(cid)
                if child is None:
                    continue
                if child.cst_type == "for_in_clause" and not first_for_seen:
                    first_for_seen = True
                    # Last child is the outermost iterable (evaluated in enclosing scope)
                    for_children = [by_id[scid] for scid in child.child_ids if scid in by_id]
                    if for_children:
                        tgt_nodes = _extract_target_names(for_children[0], by_id)
                        for tnode in tgt_nodes:
                            if tnode.symbol_name:
                                _bind_symbol(
                                    comp_scope,
                                    name=tnode.symbol_name,
                                    kind=SymbolKind.VARIABLE,
                                    node=tnode,
                                    snapshot_id=snapshot_id,
                                    rule="comprehension_target",
                                    declaration_nodes=declaration_nodes,
                                    symbols_out=symbols_out,
                                )
                        if len(for_children) > 1:
                            stack.append((for_children[-1], cur_scope))
                        for extra in reversed(for_children[:-1]):
                            stack.append((extra, comp_scope))
                    continue
                stack.append((child, comp_scope))
            continue

        if node.cst_type == "lambda":
            lambda_counter += 1
            lam_scope = _new_child_scope(
                cur_scope,
                kind=ScopeKind.LAMBDA,
                name=f"<lambda_{lambda_counter}>",
                node=node,
            )
            for cid in reversed(node.child_ids):
                child = by_id.get(cid)
                if child is None:
                    continue
                if child.cst_type == "lambda_parameters":
                    for p_cid in child.child_ids:
                        p_node = by_id.get(p_cid)
                        if p_node is None:
                            continue
                        p_ident = _extract_param_ident(p_node, by_id)
                        if p_ident is not None and p_ident.symbol_name:
                            _bind_symbol(
                                lam_scope,
                                name=p_ident.symbol_name,
                                kind=SymbolKind.PARAMETER,
                                node=p_ident,
                                snapshot_id=snapshot_id,
                                rule="lambda_parameter",
                                declaration_nodes=declaration_nodes,
                                symbols_out=symbols_out,
                            )
                else:
                    stack.append((child, lam_scope))
            continue

        if node.cst_type == "global_statement":
            for cid in node.child_ids:
                child = by_id.get(cid)
                if child is not None and child.kind == IRNodeKind.NAME_REF and child.symbol_name:
                    if child.symbol_name not in cur_scope.global_names:
                        cur_scope.global_names.append(child.symbol_name)
                    declaration_nodes.add(child.node_id)
            continue

        if node.cst_type == "nonlocal_statement":
            for cid in node.child_ids:
                child = by_id.get(cid)
                if child is not None and child.kind == IRNodeKind.NAME_REF and child.symbol_name:
                    if child.symbol_name not in cur_scope.nonlocal_names:
                        cur_scope.nonlocal_names.append(child.symbol_name)
                    declaration_nodes.add(child.node_id)
            continue

        if node.kind == IRNodeKind.IMPORT:
            _collect_import_local_bindings(
                node,
                by_id,
                cur_scope,
                snapshot_id,
                declaration_nodes,
                suppress_ref_nodes,
                symbols_out,
                unsupported_out,
            )
            continue

        if (
            node.kind == IRNodeKind.ASSIGNMENT
            and node.cst_type
            in {
                "assignment",
                "annotated_assignment",
            }
            and node.child_ids
        ):
            lhs = by_id.get(node.child_ids[0])
            if lhs is not None:
                for tnode in _extract_target_names(lhs, by_id):
                    if not tnode.symbol_name:
                        continue
                    tname = tnode.symbol_name
                    if tname in cur_scope.global_names:
                        pending_global_writes.append((cur_scope.scope_id, tnode))
                        declaration_nodes.add(tnode.node_id)
                    elif tname in cur_scope.nonlocal_names:
                        pending_nonlocal_writes.append((cur_scope.scope_id, tnode))
                        declaration_nodes.add(tnode.node_id)
                    else:
                        _bind_symbol(
                            cur_scope,
                            name=tname,
                            kind=SymbolKind.VARIABLE,
                            node=tnode,
                            snapshot_id=snapshot_id,
                            rule=node.cst_type,
                            declaration_nodes=declaration_nodes,
                            symbols_out=symbols_out,
                        )

        if node.kind == IRNodeKind.LOOP and node.cst_type == "for_statement" and node.child_ids:
            lhs = by_id.get(node.child_ids[0])
            if lhs is not None:
                for tnode in _extract_target_names(lhs, by_id):
                    if (
                        tnode.symbol_name
                        and tnode.symbol_name not in cur_scope.global_names
                        and tnode.symbol_name not in cur_scope.nonlocal_names
                    ):
                        _bind_symbol(
                            cur_scope,
                            name=tnode.symbol_name,
                            kind=SymbolKind.VARIABLE,
                            node=tnode,
                            snapshot_id=snapshot_id,
                            rule="for_loop_target",
                            declaration_nodes=declaration_nodes,
                            symbols_out=symbols_out,
                        )

        if node.cst_type == "as_pattern" and len(node.child_ids) >= 2:
            target_wrap = by_id.get(node.child_ids[-1])
            if target_wrap is not None:
                for tnode in _extract_target_names(target_wrap, by_id):
                    if (
                        tnode.symbol_name
                        and tnode.symbol_name not in cur_scope.global_names
                        and tnode.symbol_name not in cur_scope.nonlocal_names
                    ):
                        _bind_symbol(
                            cur_scope,
                            name=tnode.symbol_name,
                            kind=SymbolKind.VARIABLE,
                            node=tnode,
                            snapshot_id=snapshot_id,
                            rule="as_pattern_binding",
                            declaration_nodes=declaration_nodes,
                            symbols_out=symbols_out,
                        )

        for cid in reversed(node.child_ids):
            child = by_id.get(cid)
            if child is not None:
                stack.append((child, cur_scope))

    # Re-resolve pending nonlocal/global assignments cleanly
    for _sc_id, tnode in pending_global_writes:
        tname = tnode.symbol_name or ""
        if tname not in root_mut.bindings:
            _bind_symbol(
                root_mut,
                name=tname,
                kind=SymbolKind.VARIABLE,
                node=tnode,
                snapshot_id=snapshot_id,
                rule="global_assignment",
                status=SymbolResolutionStatus.GLOBAL_DECLARED,
                declaration_nodes=declaration_nodes,
                symbols_out=symbols_out,
            )

    # Pass 1.5: Compute shadowing links on symbols
    symbol_shadows: dict[str, str] = {}
    for sym in symbols_out:
        sc = scopes_by_id[sym.scope_id]
        if sc.parent_scope_id is None:
            continue
        cursor: str | None = sc.parent_scope_id
        while cursor is not None:
            parent_sc = scopes_by_id[cursor]
            # Python class bodies aren't lexical enclosing scopes for nested defs,
            # though module scope is an enclosing scope
            if parent_sc.kind != ScopeKind.CLASS and sym.name in parent_sc.bindings:
                symbol_shadows[sym.symbol_id] = parent_sc.bindings[sym.name].symbol_id
                break
            cursor = parent_sc.parent_scope_id

    finalized_symbols = tuple(
        s.model_copy(update={"shadows_symbol_id": symbol_shadows[s.symbol_id]})
        if s.symbol_id in symbol_shadows
        else s
        for s in symbols_out
    )
    sym_by_id = {s.symbol_id: s for s in finalized_symbols}
    for sc in scopes_by_id.values():
        sc.bindings = {k: sym_by_id[v.symbol_id] for k, v in sc.bindings.items()}

    # Pre-mark attribute member identifiers and keyword-arg keys so they are not misclassified
    non_lexical_ident_ids: set[str] = set()
    for node in ir_module.nodes:
        if node.kind == IRNodeKind.ATTRIBUTE and len(node.child_ids) >= 2:
            # object.attr -> child_ids[1] is attribute name, not a lexical identifier
            non_lexical_ident_ids.add(node.child_ids[1])
            base = by_id.get(node.child_ids[0])
            if base is not None and base.kind == IRNodeKind.NAME_REF:
                type_or_decorator_ref_kind[base.node_id] = ReferenceKind.ATTRIBUTE_BASE
        elif node.cst_type == "keyword_argument" and node.child_ids:
            non_lexical_ident_ids.add(node.child_ids[0])
        elif node.kind == IRNodeKind.CALL and node.child_ids:
            callee = by_id.get(node.child_ids[0])
            if callee is not None and callee.kind == IRNodeKind.NAME_REF:
                type_or_decorator_ref_kind[callee.node_id] = ReferenceKind.CALL
        elif node.kind == IRNodeKind.DECORATOR:
            for cid in node.child_ids:
                child = by_id.get(cid)
                if child is not None and child.kind == IRNodeKind.NAME_REF:
                    type_or_decorator_ref_kind[child.node_id] = ReferenceKind.DECORATOR
        elif node.kind == IRNodeKind.TYPE_ANNOTATION:
            for cid in node.child_ids:
                child = by_id.get(cid)
                if child is not None and child.kind == IRNodeKind.NAME_REF:
                    type_or_decorator_ref_kind[child.node_id] = ReferenceKind.TYPE_ANNOTATION

    # Pass 2: Resolve references and record closure captures
    references_out: list[ReferenceRecord] = []
    captures_out: list[ClosureCaptureRecord] = []
    seen_captures: set[tuple[str, str, bool]] = set()

    def _resolve_nonlocal(name: str, from_scope: _MutableScope) -> tuple[SymbolRecord | None, str]:
        cursor = from_scope.parent_scope_id
        while cursor is not None:
            sc = scopes_by_id[cursor]
            if (
                sc.kind in {ScopeKind.FUNCTION, ScopeKind.ASYNC_FUNCTION, ScopeKind.LAMBDA}
                and name in sc.bindings
            ):
                return sc.bindings[name], sc.scope_id
            cursor = sc.parent_scope_id
        return None, ""

    def _record_capture(
        inner_scope: _MutableScope,
        outer_scope_id: str,
        target: SymbolRecord,
        is_nonlocal: bool,
        node: IRNode,
    ) -> None:
        key = (inner_scope.scope_id, target.symbol_id, is_nonlocal)
        if key in seen_captures:
            return
        seen_captures.add(key)
        captures_out.append(
            ClosureCaptureRecord(
                capture_id=_deterministic_id(
                    "cap",
                    ir_module.file_id,
                    inner_scope.scope_id,
                    outer_scope_id,
                    target.symbol_id,
                ),
                inner_scope_id=inner_scope.scope_id,
                outer_scope_id=outer_scope_id,
                symbol_name=target.name,
                target_symbol_id=target.symbol_id,
                is_nonlocal=is_nonlocal,
                evidence=_build_evidence(
                    ir_module.file_id,
                    ir_module.relative_path,
                    node,
                    "nonlocal_capture" if is_nonlocal else "closure_capture",
                ),
            )
        )

    for sc_id, tnode in pending_nonlocal_writes:
        tname = tnode.symbol_name or ""
        sc = scopes_by_id[sc_id]
        target, outer_sid = _resolve_nonlocal(tname, sc)
        if target is not None:
            _record_capture(sc, outer_sid, target, True, tnode)
        else:
            unsupported_out.append(
                UnsupportedSymbolConstruct(
                    record_id=_deterministic_id("unsym", ir_module.file_id, tnode.node_id, tname),
                    file_id=ir_module.file_id,
                    relative_path=ir_module.relative_path,
                    scope_id=sc_id,
                    ir_node_id=tnode.node_id,
                    construct_kind="nonlocal_missing_binding",
                    reason=f"No enclosing function binding found for nonlocal '{tname}'",
                    span=tnode.span,
                )
            )
            diagnostics_out.append(
                Diagnostic(
                    code=DiagnosticCode.UNRESOLVED_SYMBOL,
                    severity=DiagnosticSeverity.WARNING,
                    file_id=ir_module.file_id,
                    relative_path=ir_module.relative_path,
                    span=_diagnostic_span(tnode.span),
                    message=f"No enclosing function binding found for nonlocal '{tname}'",
                )
            )

    for node in ir_module.nodes:
        if node.kind == IRNodeKind.CALL and node.symbol_name in _DYNAMIC_BUILTINS:
            sc_id = node_to_eval_scope.get(node.node_id, root_id)
            unsupported_out.append(
                UnsupportedSymbolConstruct(
                    record_id=_deterministic_id("unsym", ir_module.file_id, node.node_id, "dyn"),
                    file_id=ir_module.file_id,
                    relative_path=ir_module.relative_path,
                    scope_id=sc_id,
                    ir_node_id=node.node_id,
                    construct_kind=f"dynamic_builtin:{node.symbol_name}",
                    reason=f"Dynamic builtin call '{node.symbol_name}' cannot be statically resolved",
                    span=node.span,
                )
            )
            diagnostics_out.append(
                Diagnostic(
                    code=DiagnosticCode.DYNAMIC_CONSTRUCT,
                    severity=DiagnosticSeverity.INFO,
                    file_id=ir_module.file_id,
                    relative_path=ir_module.relative_path,
                    span=_diagnostic_span(node.span),
                    message=f"Dynamic runtime builtin call: {node.symbol_name}",
                )
            )

        if node.kind != IRNodeKind.NAME_REF or not node.symbol_name:
            continue
        if (
            node.node_id in declaration_nodes
            or node.node_id in suppress_ref_nodes
            or node.node_id in non_lexical_ident_ids
        ):
            continue

        sc_id = node_to_eval_scope.get(node.node_id, root_id)
        sc = scopes_by_id[sc_id]
        name = node.symbol_name
        ref_kind = type_or_decorator_ref_kind.get(
            node.node_id,
            ReferenceKind.BASE_CLASS if node.node_id in class_base_node_ids else ReferenceKind.READ,
        )

        target_sym: SymbolRecord | None = None
        status = ReferenceResolutionStatus.UNRESOLVED
        reason = "unresolved_in_lexical_scope"

        if name in sc.nonlocal_names:
            target_sym, outer_sid = _resolve_nonlocal(name, sc)
            if target_sym is not None:
                status = ReferenceResolutionStatus.RESOLVED
                reason = "nonlocal_lexical_binding"
                _record_capture(sc, outer_sid, target_sym, True, node)
        elif name in sc.global_names:
            if name in root_mut.bindings:
                target_sym = root_mut.bindings[name]
                status = ReferenceResolutionStatus.RESOLVED
                reason = "global_module_binding"
        else:
            # L: Current scope
            if name in sc.bindings:
                target_sym = sc.bindings[name]
                status = ReferenceResolutionStatus.RESOLVED
                reason = "local_scope_binding"
            else:
                # E: Enclosing function/lambda/comprehension scopes (skip CLASS scopes per Python rule!)
                cursor = sc.parent_scope_id
                while cursor is not None:
                    anc = scopes_by_id[cursor]
                    if anc.kind == ScopeKind.MODULE:
                        if name in anc.bindings:
                            target_sym = anc.bindings[name]
                            status = ReferenceResolutionStatus.RESOLVED
                            reason = "module_scope_binding"
                        break
                    if anc.kind != ScopeKind.CLASS and name in anc.bindings:
                        target_sym = anc.bindings[name]
                        status = ReferenceResolutionStatus.RESOLVED
                        reason = "enclosing_closure_binding"
                        if anc.kind in {
                            ScopeKind.FUNCTION,
                            ScopeKind.ASYNC_FUNCTION,
                            ScopeKind.LAMBDA,
                        }:
                            _record_capture(sc, anc.scope_id, target_sym, False, node)
                        break
                    cursor = anc.parent_scope_id

        if status == ReferenceResolutionStatus.UNRESOLVED:
            if name in _DYNAMIC_BUILTINS:
                status = ReferenceResolutionStatus.DYNAMIC
                reason = f"dynamic_builtin:{name}"
            elif name in _PYTHON_BUILTINS:
                status = ReferenceResolutionStatus.EXTERNAL
                reason = "python_builtin"

        references_out.append(
            ReferenceRecord(
                reference_id=compute_reference_id(
                    snapshot_id,
                    ir_module.file_id,
                    ref_kind.value,
                    name,
                    node.span.start_byte,
                    node.span.end_byte,
                ),
                name=name,
                reference_kind=ref_kind,
                scope_id=sc_id,
                file_id=ir_module.file_id,
                relative_path=ir_module.relative_path,
                snapshot_id=snapshot_id,
                span=node.span,
                ir_node_id=node.node_id,
                resolution_status=status,
                target_symbol_id=target_sym.symbol_id if target_sym is not None else None,
                resolution_reason=reason,
                evidence=_build_evidence(ir_module.file_id, ir_module.relative_path, node, reason),
            )
        )

    final_scopes = tuple(
        ScopeRecord(
            scope_id=scopes_by_id[sid].scope_id,
            kind=scopes_by_id[sid].kind,
            name=scopes_by_id[sid].name,
            qualified_name=scopes_by_id[sid].qualified_name,
            parent_scope_id=scopes_by_id[sid].parent_scope_id,
            child_scope_ids=tuple(scopes_by_id[sid].child_scope_ids),
            file_id=scopes_by_id[sid].file_id,
            relative_path=scopes_by_id[sid].relative_path,
            span=scopes_by_id[sid].span,
            ir_node_id=scopes_by_id[sid].ir_node_id,
            global_names=tuple(scopes_by_id[sid].global_names),
            nonlocal_names=tuple(scopes_by_id[sid].nonlocal_names),
        )
        for sid in scope_order
    )

    completeness = ir_module.completeness
    if unsupported_out and completeness == "COMPLETE":
        completeness = "PARTIAL"

    return ModuleSymbolTable(
        file_id=ir_module.file_id,
        relative_path=ir_module.relative_path,
        module_name=mod_name,
        root_scope_id=root_id,
        scopes=final_scopes,
        symbols=finalized_symbols,
        references=tuple(references_out),
        closure_captures=tuple(captures_out),
        unsupported_constructs=tuple(unsupported_out),
        completeness=completeness,
        diagnostics=tuple(diagnostics_out),
    )


def build_repository_symbol_table(
    ir_document: IRDocument,
    *,
    source_by_file_id: dict[str, bytes] | None = None,
) -> RepositorySymbolTable:
    """Build deterministic symbol tables across all modules in an IRDocument."""
    src_map = source_by_file_id or {}
    modules = tuple(
        build_module_symbol_table(
            mod,
            source_bytes=src_map.get(mod.file_id),
            snapshot_id=ir_document.snapshot_id,
            repo_id=ir_document.repo_id,
        )
        for mod in sorted(ir_document.modules, key=lambda m: m.relative_path)
    )
    if ir_document.completeness == "INCOMPLETE" or any(
        m.completeness == "INCOMPLETE" for m in modules
    ):
        completeness = "INCOMPLETE"
    elif ir_document.completeness == "PARTIAL" or any(m.completeness == "PARTIAL" for m in modules):
        completeness = "PARTIAL"
    else:
        completeness = "COMPLETE"

    table = RepositorySymbolTable(
        repo_id=ir_document.repo_id,
        snapshot_id=ir_document.snapshot_id,
        modules=modules,
        completeness=completeness,
    )
    return table.model_copy(update={"content_hash": compute_symbol_table_hash(table)})
