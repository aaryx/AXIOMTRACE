"""Purely static FastAPI workflow, router, dependency, and uncertainty extractor."""

from __future__ import annotations

import ast
import hashlib
from collections import deque

from axiomtrace.ir.nodes import IRDocument, IRModule, IRNode, IRNodeKind
from axiomtrace.ir.source_span import SourceSpan
from axiomtrace.symbols.call_resolver import (
    CallResolutionRecord,
    CallResolutionResult,
    CallTargetStatus,
)
from axiomtrace.symbols.import_resolver import ImportBindingRecord, ImportResolutionResult
from axiomtrace.symbols.models import (
    EvidenceProvenance,
    ModuleSymbolTable,
    ReferenceResolutionStatus,
    RepositorySymbolTable,
    SymbolRecord,
)
from axiomtrace.workflows.models import (
    FastAPIAppRecord,
    FastAPIRouterInclude,
    FastAPIRouterRecord,
    FastAPIWorkflowResult,
    WorkflowDependencySpec,
    WorkflowEntrypoint,
    WorkflowGraphEdge,
    WorkflowUncertaintyKind,
    WorkflowUncertaintyRecord,
)

_HTTP_METHODS = frozenset(
    {"get", "post", "put", "delete", "patch", "options", "head", "trace", "api_route", "websocket"}
)
_KNOWN_DB_OR_EXTERNAL_HINTS = frozenset(
    {
        "sqlalchemy",
        "psycopg",
        "asyncpg",
        "sqlite3",
        "pymysql",
        "motor",
        "pymongo",
        "redis",
        "httpx",
        "requests",
        "aiohttp",
        "urllib",
        "json",
    }
)


def _stable_id(prefix: str, *parts: str) -> str:
    h = hashlib.sha256()
    for p in parts:
        h.update(p.encode("utf-8"))
        h.update(b"\x00")
    return f"{prefix}_{h.hexdigest()[:24]}"


def _slice_text(src: bytes | None, span: SourceSpan) -> str:
    if src is None:
        return ""
    if span.start_byte < 0 or span.end_byte > len(src) or span.end_byte < span.start_byte:
        return ""
    return src[span.start_byte : span.end_byte].decode("utf-8", errors="replace")


def _extract_static_string_literal(
    node: IRNode,
    src: bytes | None,
) -> tuple[str | None, bool]:
    """Decode a plain Python string literal without executing anything via ast.literal_eval."""
    if node.cst_type != "string":
        return None, False
    # F-strings contain interpolation children in Tree-sitter
    if any(child_id for child_id in node.child_ids):
        # String concatenation or f-string interpolations -> treat as dynamic path conservatively
        raw = _slice_text(src, node.span)
        if raw.lstrip().startswith(("f", "F")):
            return None, False
    raw = _slice_text(src, node.span)
    if not raw:
        return None, False
    try:
        val = ast.literal_eval(raw)
    except (SyntaxError, ValueError):
        return None, False
    if isinstance(val, str):
        return val, True
    return None, False


def _join_paths(prefix: str, path: str) -> str:
    p1 = prefix.strip("/")
    p2 = path.strip("/")
    parts = [seg for seg in (p1, p2) if seg]
    if not parts:
        return "/"
    return "/" + "/".join(parts)


def _dotted_name_for_expr(node: IRNode, by_id: dict[str, IRNode]) -> str:
    if node.kind == IRNodeKind.NAME_REF and node.symbol_name:
        return node.symbol_name
    if node.kind == IRNodeKind.ATTRIBUTE and node.child_ids:
        base = by_id.get(node.child_ids[0])
        base_str = _dotted_name_for_expr(base, by_id) if base is not None else ""
        return (
            f"{base_str}.{node.symbol_name}"
            if base_str and node.symbol_name
            else (node.symbol_name or "")
        )
    return node.symbol_name or ""


def _resolve_symbol_by_ref(
    node: IRNode,
    mod_sym: ModuleSymbolTable,
    sym_by_id: dict[str, SymbolRecord],
) -> SymbolRecord | None:
    ref_by_ir = {r.ir_node_id: r for r in mod_sym.references}
    ref = ref_by_ir.get(node.node_id)
    if (
        ref is not None
        and ref.target_symbol_id
        and ref.resolution_status == ReferenceResolutionStatus.RESOLVED
    ):
        return sym_by_id.get(ref.target_symbol_id)
    return None


def _collect_depends_calls(
    root: IRNode,
    by_id: dict[str, IRNode],
    depends_names: set[str],
) -> list[tuple[IRNode, IRNode | None]]:
    """Find all `Depends(target)` calls inside an IR subtree statically."""
    found: list[tuple[IRNode, IRNode | None]] = []
    stack: list[IRNode] = [root]
    while stack:
        cur = stack.pop()
        if cur.kind == IRNodeKind.CALL and cur.child_ids:
            callee = by_id.get(cur.child_ids[0])
            if callee is not None:
                cname = _dotted_name_for_expr(callee, by_id)
                if cname in depends_names or cname.endswith(".Depends"):
                    target_arg = by_id.get(cur.child_ids[1]) if len(cur.child_ids) >= 2 else None
                    found.append((cur, target_arg))
        for cid in reversed(cur.child_ids):
            ch = by_id.get(cid)
            if ch is not None:
                stack.append(ch)
    return found


def discover_fastapi_workflows(
    ir_document: IRDocument,
    symbol_table: RepositorySymbolTable,
    call_result: CallResolutionResult,
    *,
    import_result: ImportResolutionResult | None = None,
    source_by_file_id: dict[str, bytes] | None = None,
    max_call_depth: int = 8,
) -> FastAPIWorkflowResult:
    """Statically discover FastAPI apps, routers, routes, Depends guards, and workflow call chains."""
    src_map = source_by_file_id or {}
    sym_by_file: dict[str, ModuleSymbolTable] = {m.file_id: m for m in symbol_table.modules}
    sym_by_id: dict[str, SymbolRecord] = {
        s.symbol_id: s for ms in symbol_table.modules for s in ms.symbols
    }
    bindings_by_file: dict[str, list[ImportBindingRecord]] = {}
    if import_result is not None:
        for b in import_result.bindings:
            bindings_by_file.setdefault(b.source_file_id, []).append(b)

    # Build internal adjacency by caller symbol_id for cross-file service traversal
    adj_by_caller_sym: dict[str, list[CallResolutionRecord]] = {}
    for crec in call_result.calls:
        if crec.caller_symbol_id:
            adj_by_caller_sym.setdefault(crec.caller_symbol_id, []).append(crec)

    apps: list[FastAPIAppRecord] = []
    routers: list[FastAPIRouterRecord] = []
    router_by_sym_id: dict[str, FastAPIRouterRecord] = {}
    router_by_file_var: dict[tuple[str, str], FastAPIRouterRecord] = {}
    app_vars_by_file: dict[str, set[str]] = {}
    fastapi_names_by_file: dict[str, set[str]] = {}
    router_ctor_names_by_file: dict[str, set[str]] = {}
    depends_names_by_file: dict[str, set[str]] = {}

    # Pass 1: Identify FastAPI imports, FastAPI apps, and APIRouter instances across modules
    for mod in sorted(ir_document.modules, key=lambda m: m.relative_path):
        mod_sym = sym_by_file.get(mod.file_id)
        if mod_sym is None or not mod.nodes:
            continue
        by_id = {n.node_id: n for n in mod.nodes}
        src = src_map.get(mod.file_id)
        f_names = {"FastAPI", "fastapi.FastAPI"}
        r_names = {"APIRouter", "fastapi.APIRouter"}
        d_names = {"Depends", "fastapi.Depends"}
        fastapi_imported = False

        for b in bindings_by_file.get(mod.file_id, ()):
            mod_spec = b.raw_module_spec or b.target_module or ""
            if mod_spec == "fastapi" or mod_spec.startswith("fastapi."):
                fastapi_imported = True
                if b.imported_symbol_name == "FastAPI":
                    f_names.add(b.local_name)
                elif b.imported_symbol_name == "APIRouter":
                    r_names.add(b.local_name)
                elif b.imported_symbol_name == "Depends":
                    d_names.add(b.local_name)
                elif b.imported_symbol_name == "*" or not b.is_from_import:
                    f_names.update({"FastAPI", f"{b.local_name}.FastAPI"})
                    r_names.update({"APIRouter", f"{b.local_name}.APIRouter"})
                    d_names.update({"Depends", f"{b.local_name}.Depends"})

        fastapi_names_by_file[mod.file_id] = f_names
        router_ctor_names_by_file[mod.file_id] = r_names
        depends_names_by_file[mod.file_id] = d_names
        app_vars: set[str] = set()
        app_vars_by_file[mod.file_id] = app_vars

        if not fastapi_imported:
            continue

        # Scan top-level and function/module assignments for app = FastAPI(...) / router = APIRouter(...)
        sym_by_ir_node = {s.ir_node_id: s for s in mod_sym.symbols}
        for node in mod.nodes:
            if (
                node.kind == IRNodeKind.ASSIGNMENT
                and node.cst_type == "assignment"
                and len(node.child_ids) >= 2
            ):
                lhs = by_id.get(node.child_ids[0])
                rhs = by_id.get(node.child_ids[-1])
                if (
                    lhs is None
                    or lhs.kind != IRNodeKind.NAME_REF
                    or not lhs.symbol_name
                    or rhs is None
                ):
                    continue
                if rhs.kind != IRNodeKind.CALL or not rhs.child_ids:
                    continue
                callee = by_id.get(rhs.child_ids[0])
                if callee is None:
                    continue
                cname = _dotted_name_for_expr(callee, by_id)
                if cname in f_names:
                    app_vars.add(lhs.symbol_name)
                    apps.append(
                        FastAPIAppRecord(
                            app_id=_stable_id("wfapp", mod.file_id, lhs.node_id, lhs.symbol_name),
                            variable_name=lhs.symbol_name,
                            qualified_name=f"{mod_sym.module_name}.{lhs.symbol_name}",
                            file_id=mod.file_id,
                            relative_path=mod.relative_path,
                            span=node.span,
                        )
                    )
                elif cname in r_names:
                    prefix_val = ""
                    prefix_static = True
                    router_deps: list[str] = []
                    for arg_id in rhs.child_ids[1:]:
                        arg = by_id.get(arg_id)
                        if arg is None:
                            continue
                        if arg.cst_type == "keyword_argument" and len(arg.child_ids) >= 2:
                            kw_key = by_id.get(arg.child_ids[0])
                            kw_val = by_id.get(arg.child_ids[-1])
                            if (
                                kw_key is not None
                                and kw_key.symbol_name == "prefix"
                                and kw_val is not None
                            ):
                                s_val, is_lit = _extract_static_string_literal(kw_val, src)
                                if is_lit and s_val is not None:
                                    prefix_val = s_val
                                else:
                                    prefix_static = False
                            elif (
                                kw_key is not None
                                and kw_key.symbol_name == "dependencies"
                                and kw_val is not None
                            ):
                                for _, dep_tgt in _collect_depends_calls(kw_val, by_id, d_names):
                                    if dep_tgt is not None:
                                        router_deps.append(_dotted_name_for_expr(dep_tgt, by_id))
                    sym = sym_by_ir_node.get(lhs.node_id)
                    rec = FastAPIRouterRecord(
                        router_id=_stable_id("wfrtr", mod.file_id, lhs.node_id, lhs.symbol_name),
                        variable_name=lhs.symbol_name,
                        qualified_name=f"{mod_sym.module_name}.{lhs.symbol_name}",
                        symbol_id=sym.symbol_id if sym is not None else None,
                        file_id=mod.file_id,
                        relative_path=mod.relative_path,
                        prefix=prefix_val,
                        prefix_is_static=prefix_static,
                        dependency_targets=tuple(router_deps),
                        span=node.span,
                    )
                    routers.append(rec)
                    router_by_file_var[(mod.file_id, lhs.symbol_name)] = rec
                    if sym is not None:
                        router_by_sym_id[sym.symbol_id] = rec

    # Build lookup for resolved imported symbols -> target router record
    imported_router_by_file_and_var: dict[tuple[str, str], FastAPIRouterRecord] = dict(
        router_by_file_var
    )
    for mod in ir_document.modules:
        mod_sym = sym_by_file.get(mod.file_id)
        if mod_sym is None:
            continue
        by_id = {n.node_id: n for n in mod.nodes}
        ref_by_ir = {r.ir_node_id: r for r in mod_sym.references}
        # Match symbols declared via import alias to target router qualified name
        router_by_qname = {r.qualified_name: r for r in routers}
        for sym in mod_sym.symbols:
            if (
                sym.name not in {r.variable_name for r in routers}
                and sym.qualified_name in router_by_qname
            ):
                imported_router_by_file_and_var[(mod.file_id, sym.name)] = router_by_qname[
                    sym.qualified_name
                ]
        for ref in ref_by_ir.values():
            if ref.target_symbol_id and ref.target_symbol_id in router_by_sym_id:
                imported_router_by_file_and_var[(mod.file_id, ref.name)] = router_by_sym_id[
                    ref.target_symbol_id
                ]
        # Fallback match via resolved ImportBindingRecord
        for b in bindings_by_file.get(mod.file_id, ()):
            if b.target_symbol_id and b.target_symbol_id in router_by_sym_id:
                imported_router_by_file_and_var[(mod.file_id, b.local_name)] = router_by_sym_id[
                    b.target_symbol_id
                ]
            elif b.target_module and b.target_symbol_name:
                fq = f"{b.target_module}.{b.target_symbol_name}"
                if fq in router_by_qname:
                    imported_router_by_file_and_var[(mod.file_id, b.local_name)] = router_by_qname[
                        fq
                    ]

    # Pass 2: include_router + middleware + routes + Depends + cross-file workflows
    includes: list[FastAPIRouterInclude] = []
    include_prefix_by_router_id: dict[str, list[str]] = {}
    include_deps_by_router_id: dict[str, list[WorkflowDependencySpec]] = {}
    entrypoints: list[WorkflowEntrypoint] = []
    wf_edges: list[WorkflowGraphEdge] = []
    seen_wf_edges: set[str] = set()
    uncertainties: list[WorkflowUncertaintyRecord] = []
    unmapped_candidates = 0

    def _add_wf_edge(edge: WorkflowGraphEdge) -> str:
        if edge.edge_id not in seen_wf_edges:
            seen_wf_edges.add(edge.edge_id)
            wf_edges.append(edge)
        return edge.edge_id

    def _resolve_dep_spec(
        source_kind: str,
        dep_call: IRNode,
        dep_arg: IRNode | None,
        mod: IRModule,
        mod_sym: ModuleSymbolTable,
        by_id: dict[str, IRNode],
    ) -> WorkflowDependencySpec:
        raw_t = _dotted_name_for_expr(dep_arg, by_id) if dep_arg is not None else "<missing>"
        res_sym: SymbolRecord | None = None
        if dep_arg is not None:
            res_sym = _resolve_symbol_by_ref(dep_arg, mod_sym, sym_by_id)
            if res_sym is None:
                # Try matching same-module symbol or import alias by name
                for sy in mod_sym.symbols:
                    if sy.name == raw_t and sy.kind.value != "IMPORT_ALIAS":
                        res_sym = sy
                        break
                if res_sym is None:
                    for b in bindings_by_file.get(mod.file_id, ()):
                        if b.local_name == raw_t:
                            if b.target_symbol_id and b.target_symbol_id in sym_by_id:
                                res_sym = sym_by_id[b.target_symbol_id]
                                break
                            if b.target_module and b.target_symbol_name:
                                target_fq = f"{b.target_module}.{b.target_symbol_name}"
                                for sy in sym_by_id.values():
                                    if sy.qualified_name == target_fq:
                                        res_sym = sy
                                        break
                            if res_sym is not None:
                                break
        is_res = res_sym is not None
        return WorkflowDependencySpec(
            dep_id=_stable_id("wfdep", mod.file_id, dep_call.node_id, raw_t),
            source_kind=source_kind,
            raw_target=raw_t,
            resolved_symbol_id=res_sym.symbol_id if res_sym is not None else None,
            resolved_qualified_name=res_sym.qualified_name if res_sym is not None else None,
            is_resolved=is_res,
            span=dep_call.span,
            evidence=EvidenceProvenance(
                file_id=mod.file_id,
                relative_path=mod.relative_path,
                ir_node_id=dep_call.node_id,
                span=dep_call.span,
                rule=f"depends_{source_kind.lower()}",
            ),
        )

    for mod in sorted(ir_document.modules, key=lambda m: m.relative_path):
        mod_sym = sym_by_file.get(mod.file_id)
        if mod_sym is None or not mod.nodes:
            continue
        by_id = {n.node_id: n for n in mod.nodes}
        src = src_map.get(mod.file_id)
        d_names = depends_names_by_file.get(mod.file_id, {"Depends"})
        app_vars = app_vars_by_file.get(mod.file_id, set())

        # Scan for include_router and add_middleware calls
        for node in mod.nodes:
            if node.kind != IRNodeKind.CALL or not node.child_ids:
                continue
            callee = by_id.get(node.child_ids[0])
            if callee is None or callee.kind != IRNodeKind.ATTRIBUTE or not callee.child_ids:
                continue
            recv = by_id.get(callee.child_ids[0])
            recv_name = _dotted_name_for_expr(recv, by_id) if recv is not None else ""
            attr_name = callee.symbol_name or ""

            if attr_name == "add_middleware" and (
                recv_name in app_vars or (mod.file_id, recv_name) in router_by_file_var
            ):
                uncertainties.append(
                    WorkflowUncertaintyRecord(
                        uncertainty_id=_stable_id("wfu", mod.file_id, node.node_id, "mw"),
                        kind=WorkflowUncertaintyKind.MIDDLEWARE_UNMODELED,
                        file_id=mod.file_id,
                        relative_path=mod.relative_path,
                        qualified_name=mod_sym.module_name,
                        detail=f"Middleware registration `{recv_name}.add_middleware(...)` alters request/response execution outside static handler CFG",
                        span=node.span,
                    )
                )
            elif attr_name == "include_router" and (
                recv_name in app_vars or (mod.file_id, recv_name) in router_by_file_var
            ):
                arg1 = by_id.get(node.child_ids[1]) if len(node.child_ids) >= 2 else None
                r_raw = _dotted_name_for_expr(arg1, by_id) if arg1 is not None else ""
                inc_prefix = ""
                inc_static = True
                inc_deps: list[WorkflowDependencySpec] = []
                for arg_cid in node.child_ids[1:]:
                    arg = by_id.get(arg_cid)
                    if arg is None:
                        continue
                    if arg.cst_type == "keyword_argument" and len(arg.child_ids) >= 2:
                        k = by_id.get(arg.child_ids[0])
                        v = by_id.get(arg.child_ids[-1])
                        if k is not None and k.symbol_name == "router" and v is not None:
                            r_raw = _dotted_name_for_expr(v, by_id)
                        elif k is not None and k.symbol_name == "prefix" and v is not None:
                            sv, ok_s = _extract_static_string_literal(v, src)
                            if ok_s and sv is not None:
                                inc_prefix = sv
                            else:
                                inc_static = False
                        elif k is not None and k.symbol_name == "dependencies" and v is not None:
                            for dc, da in _collect_depends_calls(v, by_id, d_names):
                                inc_deps.append(
                                    _resolve_dep_spec("INCLUDE_ROUTER", dc, da, mod, mod_sym, by_id)
                                )
                target_router = imported_router_by_file_and_var.get((mod.file_id, r_raw))
                includes.append(
                    FastAPIRouterInclude(
                        include_id=_stable_id("wfinc", mod.file_id, node.node_id, r_raw),
                        parent_var_name=recv_name,
                        router_raw_expr=r_raw,
                        router_symbol_id=target_router.symbol_id if target_router else None,
                        prefix=inc_prefix,
                        prefix_is_static=inc_static,
                        file_id=mod.file_id,
                        relative_path=mod.relative_path,
                        span=node.span,
                    )
                )
                if target_router is not None:
                    include_prefix_by_router_id.setdefault(target_router.router_id, []).append(
                        inc_prefix
                    )
                    include_deps_by_router_id.setdefault(target_router.router_id, []).extend(
                        inc_deps
                    )
                    if not inc_static:
                        uncertainties.append(
                            WorkflowUncertaintyRecord(
                                uncertainty_id=_stable_id("wfu", mod.file_id, node.node_id, "incp"),
                                kind=WorkflowUncertaintyKind.DYNAMIC_ROUTE_PATH,
                                file_id=mod.file_id,
                                relative_path=mod.relative_path,
                                detail=f"Dynamic include_router prefix for `{r_raw}`",
                                span=node.span,
                            )
                        )
                else:
                    uncertainties.append(
                        WorkflowUncertaintyRecord(
                            uncertainty_id=_stable_id("wfu", mod.file_id, node.node_id, "dynr"),
                            kind=WorkflowUncertaintyKind.DYNAMIC_ROUTER,
                            file_id=mod.file_id,
                            relative_path=mod.relative_path,
                            detail=f"Unresolved router target `{r_raw}` passed to include_router",
                            span=node.span,
                        )
                    )

    # Pass 3: Scan decorated functions in each container node (MODULE, CLASS, FUNCTION)
    scope_by_ir = (
        {sc.ir_node_id: sc for sc in sym_by_file[next(iter(sym_by_file))].scopes}
        if sym_by_file
        else {}
    )
    scope_by_ir = {sc.ir_node_id: sc for ms in symbol_table.modules for sc in ms.scopes}
    sym_by_ir = {s.ir_node_id: s for s in sym_by_id.values()}

    for mod in sorted(ir_document.modules, key=lambda m: m.relative_path):
        mod_sym = sym_by_file.get(mod.file_id)
        if mod_sym is None or not mod.nodes:
            continue
        by_id = {n.node_id: n for n in mod.nodes}
        src = src_map.get(mod.file_id)
        d_names = depends_names_by_file.get(mod.file_id, {"Depends"})
        app_vars = app_vars_by_file.get(mod.file_id, set())

        for container in mod.nodes:
            pending_decorators: list[IRNode] = []
            for cid in container.child_ids:
                child = by_id.get(cid)
                if child is None:
                    continue
                if child.kind == IRNodeKind.DECORATOR:
                    pending_decorators.append(child)
                    continue
                if (
                    child.kind in {IRNodeKind.FUNCTION, IRNodeKind.ASYNC_FUNCTION}
                    and pending_decorators
                ):
                    decs = pending_decorators
                    pending_decorators = []
                else:
                    pending_decorators = []
                    continue

                fn_name = child.symbol_name or f"<anon_{child.span.start_byte}>"
                sc = scope_by_ir.get(child.node_id)
                handler_qname = (
                    sc.qualified_name if sc is not None else f"{mod_sym.module_name}.{fn_name}"
                )
                name_nid = child.child_ids[0] if child.child_ids else child.node_id
                handler_sym = sym_by_ir.get(name_nid)
                handler_sym_id = handler_sym.symbol_id if handler_sym is not None else None

                # Inspect parameter Depends(...) once per decorated function
                param_deps: list[WorkflowDependencySpec] = []
                for p_cid in child.child_ids:
                    p_node = by_id.get(p_cid)
                    if p_node is not None and p_node.kind == IRNodeKind.PARAMETER:
                        for dc, da in _collect_depends_calls(p_node, by_id, d_names):
                            param_deps.append(
                                _resolve_dep_spec("PARAMETER", dc, da, mod, mod_sym, by_id)
                            )

                for dec in decs:
                    if not dec.child_ids:
                        continue
                    dec_expr = by_id.get(dec.child_ids[0])
                    if dec_expr is None:
                        continue
                    if dec_expr.kind != IRNodeKind.CALL or not dec_expr.child_ids:
                        continue
                    callee = by_id.get(dec_expr.child_ids[0])
                    if (
                        callee is None
                        or callee.kind != IRNodeKind.ATTRIBUTE
                        or not callee.child_ids
                    ):
                        continue
                    recv = by_id.get(callee.child_ids[0])
                    recv_name = _dotted_name_for_expr(recv, by_id) if recv is not None else ""
                    method_attr = callee.symbol_name or ""

                    if method_attr == "middleware" and (
                        recv_name in app_vars or (mod.file_id, recv_name) in router_by_file_var
                    ):
                        uncertainties.append(
                            WorkflowUncertaintyRecord(
                                uncertainty_id=_stable_id("wfu", mod.file_id, dec.node_id, "mwdec"),
                                kind=WorkflowUncertaintyKind.MIDDLEWARE_UNMODELED,
                                file_id=mod.file_id,
                                relative_path=mod.relative_path,
                                qualified_name=handler_qname,
                                detail=f"Decorator middleware `@{recv_name}.middleware(...)` on `{fn_name}`",
                                span=dec.span,
                            )
                        )
                        continue

                    if method_attr not in _HTTP_METHODS:
                        continue

                    known_router = router_by_file_var.get((mod.file_id, recv_name))
                    is_known_app = recv_name in app_vars
                    if not is_known_app and known_router is None:
                        # Skip explicitly local non-FastAPI classes (e.g. local FakeRouter) vs unresolved dynamic router
                        local_router_sym = next(
                            (s for s in mod_sym.symbols if s.name == recv_name), None
                        )
                        if local_router_sym is None:
                            unmapped_candidates += 1
                            uncertainties.append(
                                WorkflowUncertaintyRecord(
                                    uncertainty_id=_stable_id(
                                        "wfu", mod.file_id, dec.node_id, "dyn_dec"
                                    ),
                                    kind=WorkflowUncertaintyKind.DYNAMIC_DECORATOR,
                                    file_id=mod.file_id,
                                    relative_path=mod.relative_path,
                                    qualified_name=handler_qname,
                                    detail=f"Route-like decorator `@{recv_name}.{method_attr}(...)` has unresolved FastAPI app/router binding",
                                    span=dec.span,
                                )
                            )
                        continue

                    # Extract path + decorator dependencies
                    route_path = "<dynamic>"
                    path_static = False
                    dec_deps: list[WorkflowDependencySpec] = []
                    if len(dec_expr.child_ids) >= 2:
                        first_arg = by_id.get(dec_expr.child_ids[1])
                        if first_arg is not None and first_arg.cst_type != "keyword_argument":
                            sp_val, ok_s = _extract_static_string_literal(first_arg, src)
                            if ok_s and sp_val is not None:
                                route_path = sp_val
                                path_static = True
                    for arg_cid in dec_expr.child_ids[1:]:
                        arg = by_id.get(arg_cid)
                        if arg is None:
                            continue
                        if arg.cst_type == "keyword_argument" and len(arg.child_ids) >= 2:
                            k = by_id.get(arg.child_ids[0])
                            v = by_id.get(arg.child_ids[-1])
                            if k is not None and k.symbol_name == "path" and v is not None:
                                sp_val, ok_s = _extract_static_string_literal(v, src)
                                if ok_s and sp_val is not None:
                                    route_path = sp_val
                                    path_static = True
                            elif (
                                k is not None and k.symbol_name == "dependencies" and v is not None
                            ):
                                for dc, da in _collect_depends_calls(v, by_id, d_names):
                                    dec_deps.append(
                                        _resolve_dep_spec("DECORATOR", dc, da, mod, mod_sym, by_id)
                                    )

                    if not path_static:
                        uncertainties.append(
                            WorkflowUncertaintyRecord(
                                uncertainty_id=_stable_id(
                                    "wfu", mod.file_id, dec.node_id, "dyn_path"
                                ),
                                kind=WorkflowUncertaintyKind.DYNAMIC_ROUTE_PATH,
                                file_id=mod.file_id,
                                relative_path=mod.relative_path,
                                qualified_name=handler_qname,
                                detail=f"Non-literal route path on `{handler_qname}` via `@{recv_name}.{method_attr}`",
                                span=dec.span,
                            )
                        )

                    # Router prefix + include prefixes
                    router_prefix = ""
                    inherited_deps: list[WorkflowDependencySpec] = []
                    if known_router is not None:
                        inc_prefixes = include_prefix_by_router_id.get(known_router.router_id, [""])
                        router_prefix = _join_paths(inc_prefixes[0], known_router.prefix)
                        if not known_router.prefix_is_static:
                            path_static = False
                        for r_dep_raw in known_router.dependency_targets:
                            # Find matching target symbol in repo
                            tgt_sym = next(
                                (
                                    s
                                    for s in sym_by_id.values()
                                    if s.name == r_dep_raw or s.qualified_name == r_dep_raw
                                ),
                                None,
                            )
                            inherited_deps.append(
                                WorkflowDependencySpec(
                                    dep_id=_stable_id("wfdep", known_router.router_id, r_dep_raw),
                                    source_kind="ROUTER",
                                    raw_target=r_dep_raw,
                                    resolved_symbol_id=tgt_sym.symbol_id if tgt_sym else None,
                                    resolved_qualified_name=tgt_sym.qualified_name
                                    if tgt_sym
                                    else None,
                                    is_resolved=tgt_sym is not None,
                                    span=known_router.span,
                                )
                            )
                        inherited_deps.extend(
                            include_deps_by_router_id.get(known_router.router_id, ())
                        )

                    all_deps = [*inherited_deps, *dec_deps, *param_deps]
                    resolved_dep_qnames = tuple(
                        sorted(
                            {
                                d.resolved_qualified_name
                                for d in all_deps
                                if d.resolved_qualified_name is not None
                            }
                        )
                    )
                    unresolved_dep_raws = tuple(
                        sorted({d.raw_target for d in all_deps if not d.is_resolved})
                    )
                    for dspec in all_deps:
                        if not dspec.is_resolved:
                            uncertainties.append(
                                WorkflowUncertaintyRecord(
                                    uncertainty_id=_stable_id(
                                        "wfu", mod.file_id, dspec.dep_id, "dep"
                                    ),
                                    kind=WorkflowUncertaintyKind.UNRESOLVED_DEPENDENCY,
                                    file_id=mod.file_id,
                                    relative_path=mod.relative_path,
                                    qualified_name=handler_qname,
                                    detail=f"Unresolved FastAPI Depends target `{dspec.raw_target}` on `{handler_qname}`",
                                    span=dspec.span,
                                    evidence=dspec.evidence,
                                )
                            )

                    # Bounded BFS across static CallResolutionResult starting from handler (and resolved deps)
                    ep_edge_ids: list[str] = []
                    for dep_q in resolved_dep_qnames:
                        ep_edge_ids.append(
                            _add_wf_edge(
                                WorkflowGraphEdge(
                                    edge_id=_stable_id("wfe", "dep", handler_qname, dep_q),
                                    kind="DEPENDS_ON",
                                    source_qualified_name=handler_qname,
                                    target_qualified_name=dep_q,
                                    certainty="RESOLVED",
                                )
                            )
                        )

                    reachable_services: list[str] = []
                    if handler_sym_id is not None:
                        visited_syms: set[str] = {handler_sym_id}
                        bfs_q: deque[tuple[str, str, int]] = deque(
                            [(handler_sym_id, handler_qname, 0)]
                        )
                        while bfs_q:
                            cur_sid, cur_qname, depth = bfs_q.popleft()
                            if depth >= max_call_depth:
                                uncertainties.append(
                                    WorkflowUncertaintyRecord(
                                        uncertainty_id=_stable_id(
                                            "wfu", mod.file_id, cur_sid, "depth"
                                        ),
                                        kind=WorkflowUncertaintyKind.INCOMPLETE_CALL_GRAPH,
                                        file_id=mod.file_id,
                                        relative_path=mod.relative_path,
                                        qualified_name=cur_qname,
                                        detail=f"Workflow service traversal reached max_call_depth={max_call_depth}",
                                    )
                                )
                                continue
                            for crec in adj_by_caller_sym.get(cur_sid, ()):
                                if crec.status == CallTargetStatus.EXTERNAL or (
                                    crec.external_target
                                    and crec.external_target.split(".")[0]
                                    in _KNOWN_DB_OR_EXTERNAL_HINTS
                                ):
                                    uncertainties.append(
                                        WorkflowUncertaintyRecord(
                                            uncertainty_id=_stable_id(
                                                "wfu",
                                                crec.caller_file_id,
                                                crec.call_ir_node_id,
                                                "ext",
                                            ),
                                            kind=WorkflowUncertaintyKind.EXTERNAL_OR_DB_EFFECT,
                                            file_id=crec.caller_file_id,
                                            relative_path=crec.caller_relative_path,
                                            qualified_name=cur_qname,
                                            detail=f"External/DB call `{crec.raw_callee}` inside workflow `{handler_qname}`",
                                            span=crec.call_span,
                                            evidence=crec.evidence,
                                        )
                                    )
                                    continue

                                tgts = ([crec.target] if crec.target else []) + list(
                                    crec.candidates
                                )
                                for tgt in tgts:
                                    if tgt.qualified_name not in reachable_services:
                                        reachable_services.append(tgt.qualified_name)
                                    ep_edge_ids.append(
                                        _add_wf_edge(
                                            WorkflowGraphEdge(
                                                edge_id=_stable_id(
                                                    "wfe",
                                                    "call",
                                                    cur_qname,
                                                    tgt.qualified_name,
                                                    crec.call_ir_node_id,
                                                ),
                                                kind="ENTRYPOINT_CALLS"
                                                if cur_sid == handler_sym_id
                                                else "SERVICE_CALLS",
                                                source_qualified_name=cur_qname,
                                                target_qualified_name=tgt.qualified_name,
                                                certainty=crec.status.value,
                                                call_ir_node_id=crec.call_ir_node_id,
                                                span=crec.call_span,
                                            )
                                        )
                                    )
                                    if tgt.symbol_id and tgt.symbol_id not in visited_syms:
                                        visited_syms.add(tgt.symbol_id)
                                        bfs_q.append((tgt.symbol_id, tgt.qualified_name, depth + 1))

                    full_path = (
                        _join_paths(router_prefix, route_path)
                        if path_static
                        else f"{router_prefix}/{route_path}".replace("//", "/")
                    )
                    entrypoints.append(
                        WorkflowEntrypoint(
                            entrypoint_id=_stable_id(
                                "wfep", mod.file_id, dec.node_id, handler_qname, method_attr.upper()
                            ),
                            http_method=method_attr.upper(),
                            route_path=route_path,
                            router_prefix=router_prefix,
                            full_path=full_path,
                            path_is_static=path_static,
                            router_var_name=recv_name,
                            handler_name=fn_name,
                            handler_qualified_name=handler_qname,
                            handler_symbol_id=handler_sym_id,
                            file_id=mod.file_id,
                            relative_path=mod.relative_path,
                            span=child.span,
                            dependencies=tuple(all_deps),
                            resolved_dependency_targets=resolved_dep_qnames,
                            unresolved_dependency_targets=unresolved_dep_raws,
                            reachable_service_qualified_names=tuple(sorted(reachable_services)),
                            workflow_edge_ids=tuple(ep_edge_ids),
                            invariant_verified=False,
                            evidence=EvidenceProvenance(
                                file_id=mod.file_id,
                                relative_path=mod.relative_path,
                                ir_node_id=dec.node_id,
                                span=dec.span,
                                rule="fastapi_route_decorator",
                            ),
                        )
                    )

    if ir_document.completeness == "INCOMPLETE":
        comp = "INCOMPLETE"
    elif ir_document.completeness == "PARTIAL" or uncertainties or unmapped_candidates > 0:
        comp = "PARTIAL"
    else:
        comp = "COMPLETE"

    return FastAPIWorkflowResult(
        repo_id=ir_document.repo_id,
        snapshot_id=ir_document.snapshot_id,
        apps=tuple(sorted(apps, key=lambda a: (a.relative_path, a.span.start_byte))),
        routers=tuple(sorted(routers, key=lambda r: (r.relative_path, r.span.start_byte))),
        router_includes=tuple(sorted(includes, key=lambda i: (i.relative_path, i.span.start_byte))),
        entrypoints=tuple(sorted(entrypoints, key=lambda e: (e.relative_path, e.span.start_byte))),
        workflow_edges=tuple(sorted(wf_edges, key=lambda ed: ed.edge_id)),
        uncertainties=tuple(uncertainties),
        unmapped_route_candidates=unmapped_candidates,
        completeness=comp,
    )
