"""Conservative interprocedural Python call-target resolution over IR + Symbols + Imports."""

from __future__ import annotations

import hashlib
from enum import StrEnum

from pydantic import BaseModel, ConfigDict

from axiomtrace.core.diagnostics import (
    Diagnostic,
    DiagnosticCode,
    DiagnosticSeverity,
    DiagnosticSpan,
)
from axiomtrace.ir.nodes import IRDocument, IRModule, IRNode, IRNodeKind
from axiomtrace.ir.source_span import SourceSpan
from axiomtrace.symbols.import_resolver import (
    ImportBindingRecord,
    ImportResolutionResult,
    ImportResolutionStatus,
)
from axiomtrace.symbols.models import (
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
)
from axiomtrace.symbols.scope_builder import _DYNAMIC_BUILTINS


class CallTargetStatus(StrEnum):
    """Conservative resolution status for every syntactic call site."""

    RESOLVED = "RESOLVED"
    MULTIPLE_CANDIDATES = "MULTIPLE_CANDIDATES"
    UNRESOLVED = "UNRESOLVED"
    EXTERNAL = "EXTERNAL"
    UNSUPPORTED = "UNSUPPORTED"


class CallCandidate(BaseModel):
    """Static candidate target for a resolved or multi-candidate call."""

    model_config = ConfigDict(frozen=True)

    symbol_id: str | None = None
    qualified_name: str
    file_id: str | None = None
    relative_path: str | None = None
    module_name: str
    confidence: str


class CallResolutionRecord(BaseModel):
    """Recorded resolution and provenance for one call-site IR node."""

    model_config = ConfigDict(frozen=True)

    call_id: str
    caller_file_id: str
    caller_relative_path: str
    caller_module: str
    caller_scope_id: str
    caller_symbol_id: str | None = None
    call_ir_node_id: str
    raw_callee: str
    callee_span: SourceSpan
    call_span: SourceSpan
    status: CallTargetStatus
    is_dynamic: bool = False
    target: CallCandidate | None = None
    candidates: tuple[CallCandidate, ...] = ()
    external_target: str | None = None
    resolution_reason: str
    evidence: EvidenceProvenance


class CallResolutionResult(BaseModel):
    """Complete deterministic call-target resolution across a repository snapshot."""

    model_config = ConfigDict(frozen=True)

    repo_id: str
    snapshot_id: str
    total_call_sites: int
    calls: tuple[CallResolutionRecord, ...]
    diagnostics: tuple[Diagnostic, ...] = ()


def _stable_id(prefix: str, *parts: str) -> str:
    h = hashlib.sha256()
    for p in parts:
        h.update(p.encode("utf-8"))
        h.update(b"\x00")
    return f"{prefix}_{h.hexdigest()[:24]}"


def _candidate_from_symbol(
    sym: SymbolRecord,
    module_name: str,
    confidence: str,
) -> CallCandidate:
    return CallCandidate(
        symbol_id=sym.symbol_id,
        qualified_name=sym.qualified_name,
        file_id=sym.file_id,
        relative_path=sym.relative_path,
        module_name=module_name,
        confidence=confidence,
    )


def resolve_repository_calls(
    ir_document: IRDocument,
    symbol_table: RepositorySymbolTable,
    import_result: ImportResolutionResult,
    *,
    source_by_file_id: dict[str, bytes] | None = None,
) -> CallResolutionResult:
    """Resolve call targets conservatively without dropping uncertain or dynamic sites."""
    del source_by_file_id  # IR spans and symbol/import indices suffice without raw byte reparsing
    sym_by_id: dict[str, SymbolRecord] = {}
    scope_by_id: dict[str, ScopeRecord] = {}
    mod_by_file_id: dict[str, ModuleSymbolTable] = {}
    module_name_by_file: dict[str, str] = {}
    ref_by_ir: dict[tuple[str, str], ReferenceRecord] = {}
    root_syms_by_file: dict[str, dict[str, SymbolRecord]] = {}

    for mod_sym in symbol_table.modules:
        mod_by_file_id[mod_sym.file_id] = mod_sym
        module_name_by_file[mod_sym.file_id] = mod_sym.module_name
        for sc in mod_sym.scopes:
            scope_by_id[sc.scope_id] = sc
        for sym in mod_sym.symbols:
            sym_by_id[sym.symbol_id] = sym
            if sym.scope_id == mod_sym.root_scope_id:
                root_syms_by_file.setdefault(mod_sym.file_id, {})[sym.name] = sym
        for ref in mod_sym.references:
            ref_by_ir[(mod_sym.file_id, ref.ir_node_id)] = ref

    import_by_key: dict[tuple[str, str, str], ImportBindingRecord] = {}
    for b in import_result.bindings:
        import_by_key[(b.source_file_id, b.source_scope_id, b.local_name)] = b

    # Build class -> methods map and class -> subclass hierarchy
    class_scope_to_sym: dict[str, SymbolRecord] = {}
    for mod_sym in symbol_table.modules:
        sym_by_ir = {s.ir_node_id: s for s in mod_sym.symbols}
        class_nodes_by_scope_ir = {
            sc.ir_node_id: sc for sc in mod_sym.scopes if sc.kind == ScopeKind.CLASS
        }
        for ir_mod in ir_document.modules:
            if ir_mod.file_id != mod_sym.file_id:
                continue
            for n in ir_mod.nodes:
                if (
                    n.kind == IRNodeKind.CLASS
                    and n.node_id in class_nodes_by_scope_ir
                    and n.child_ids
                ):
                    cls_sc = class_nodes_by_scope_ir[n.node_id]
                    cls_sym = sym_by_ir.get(n.child_ids[0])
                    if cls_sym is not None:
                        class_scope_to_sym[cls_sc.scope_id] = cls_sym

    class_methods: dict[str, dict[str, SymbolRecord]] = {}
    methods_by_name: dict[str, list[SymbolRecord]] = {}
    for mod_sym in symbol_table.modules:
        for sym in mod_sym.symbols:
            if sym.kind == SymbolKind.METHOD and sym.scope_id in class_scope_to_sym:
                cls_sym = class_scope_to_sym[sym.scope_id]
                class_methods.setdefault(cls_sym.symbol_id, {})[sym.name] = sym
                methods_by_name.setdefault(sym.name, []).append(sym)

    def _resolve_import_to_symbol(binding: ImportBindingRecord) -> SymbolRecord | None:
        if binding.status != ImportResolutionStatus.RESOLVED_INTERNAL:
            return None
        if binding.target_symbol_id and binding.target_symbol_id in sym_by_id:
            return sym_by_id[binding.target_symbol_id]
        return None

    def _resolve_class_symbol_from_ref(ref: ReferenceRecord | None) -> SymbolRecord | None:
        if ref is None or ref.target_symbol_id is None:
            return None
        sym = sym_by_id.get(ref.target_symbol_id)
        if sym is None:
            return None
        if sym.kind == SymbolKind.CLASS:
            return sym
        if sym.kind == SymbolKind.IMPORT_ALIAS:
            binding = import_by_key.get((sym.file_id, sym.scope_id, sym.name))
            if binding is not None:
                resolved = _resolve_import_to_symbol(binding)
                if resolved is not None and resolved.kind == SymbolKind.CLASS:
                    return resolved
        return None

    # Build static base -> subclasses inheritance edges
    class_bases: dict[str, list[str]] = {}
    class_subclasses: dict[str, list[str]] = {}
    ir_by_file: dict[str, IRModule] = {m.file_id: m for m in ir_document.modules}

    for mod_sym in symbol_table.modules:
        ir_mod_opt = ir_by_file.get(mod_sym.file_id)
        if ir_mod_opt is None:
            continue
        for cls_sc in mod_sym.scopes:
            if cls_sc.kind != ScopeKind.CLASS:
                continue
            cls_sym_opt = class_scope_to_sym.get(cls_sc.scope_id)
            if cls_sym_opt is None:
                continue
            parent_sc_id = cls_sc.parent_scope_id
            for ref in mod_sym.references:
                if (
                    ref.reference_kind == ReferenceKind.BASE_CLASS
                    and ref.scope_id == parent_sc_id
                    and cls_sc.span.start_byte <= ref.span.start_byte <= cls_sc.span.end_byte
                ):
                    base_cls = _resolve_class_symbol_from_ref(ref)
                    if base_cls is not None and base_cls.symbol_id != cls_sym_opt.symbol_id:
                        class_bases.setdefault(cls_sym_opt.symbol_id, []).append(base_cls.symbol_id)
                        class_subclasses.setdefault(base_cls.symbol_id, []).append(
                            cls_sym_opt.symbol_id
                        )

    def _resolve_method_on_class(
        cls_sym_id: str,
        method_name: str,
        *,
        include_subclass_overrides: bool,
    ) -> list[SymbolRecord]:
        """Collect method candidate along base chain and optionally subclass overrides."""
        found: list[SymbolRecord] = []
        seen_cls: set[str] = set()
        # Walk up MRO/base chain until first match
        queue: list[str] = [cls_sym_id]
        while queue:
            cid = queue.pop(0)
            if cid in seen_cls:
                continue
            seen_cls.add(cid)
            m = class_methods.get(cid, {}).get(method_name)
            if m is not None:
                found.append(m)
                break
            for base_id in class_bases.get(cid, ()):
                queue.append(base_id)

        if include_subclass_overrides:
            sub_queue: list[str] = list(class_subclasses.get(cls_sym_id, ()))
            seen_subs: set[str] = set()
            while sub_queue:
                sid = sub_queue.pop(0)
                if sid in seen_subs:
                    continue
                seen_subs.add(sid)
                ov = class_methods.get(sid, {}).get(method_name)
                if ov is not None and ov not in found:
                    found.append(ov)
                for nxt in class_subclasses.get(sid, ()):
                    sub_queue.append(nxt)
        return found

    def _resolve_external_type_from_ref(ref: ReferenceRecord | None) -> str | None:
        if ref is None or ref.target_symbol_id is None:
            return None
        sym = sym_by_id.get(ref.target_symbol_id)
        if sym is None or sym.kind != SymbolKind.IMPORT_ALIAS:
            return None
        binding = import_by_key.get((sym.file_id, sym.scope_id, sym.name))
        if (
            binding is not None
            and binding.status == ImportResolutionStatus.RESOLVED_EXTERNAL
            and binding.target_module
        ):
            target_part = binding.target_symbol_name or sym.name
            return f"ext:{binding.target_module}.{target_part}"
        return None

    # Extract conservative static type hints `(scope_id, var_name) -> class_sym_id | ext:<target> | "__CONFLICT__"`
    var_types: dict[tuple[str, str], str] = {}

    def _record_var_type(sc_id: str, var_name: str, cls_id: str) -> None:
        key = (sc_id, var_name)
        prev = var_types.get(key)
        if prev is None:
            var_types[key] = cls_id
        elif prev != cls_id:
            var_types[key] = "__CONFLICT__"

    for mod_sym in symbol_table.modules:
        maybe_ir = ir_by_file.get(mod_sym.file_id)
        if maybe_ir is None:
            continue
        by_id = {n.node_id: n for n in maybe_ir.nodes}
        scope_by_ir = {sc.ir_node_id: sc.scope_id for sc in mod_sym.scopes}

        def _scope_for_ir_node(
            node: IRNode,
            *,
            node_map: dict[str, IRNode] = by_id,
            sc_map: dict[str, str] = scope_by_ir,
            fallback: str = mod_sym.root_scope_id,
        ) -> str:
            cur: str | None = node.node_id
            while cur is not None:
                if cur in sc_map:
                    return sc_map[cur]
                pn = node_map.get(cur)
                cur = pn.parent_id if pn is not None else None
            return fallback

        for n in maybe_ir.nodes:
            if (
                n.kind == IRNodeKind.PARAMETER
                and n.cst_type in {"typed_parameter", "typed_default_parameter"}
                and len(n.child_ids) >= 2
            ):
                p_ident = by_id.get(n.child_ids[0])
                t_node = next(
                    (
                        by_id[cid]
                        for cid in n.child_ids
                        if cid in by_id and by_id[cid].kind == IRNodeKind.TYPE_ANNOTATION
                    ),
                    None,
                )
                if p_ident and p_ident.symbol_name and t_node and t_node.child_ids:
                    type_ident = by_id.get(t_node.child_ids[0])
                    if type_ident:
                        t_ref = ref_by_ir.get((mod_sym.file_id, type_ident.node_id))
                        cls_sym = _resolve_class_symbol_from_ref(t_ref)
                        if cls_sym is not None:
                            _record_var_type(
                                _scope_for_ir_node(n), p_ident.symbol_name, cls_sym.symbol_id
                            )
                        else:
                            ext_tag = _resolve_external_type_from_ref(t_ref)
                            if ext_tag is not None:
                                _record_var_type(
                                    _scope_for_ir_node(n), p_ident.symbol_name, ext_tag
                                )

            elif (
                n.kind == IRNodeKind.ASSIGNMENT
                and n.cst_type in {"assignment", "annotated_assignment"}
                and len(n.child_ids) >= 2
            ):
                lhs = by_id.get(n.child_ids[0])
                if lhs is None or lhs.kind != IRNodeKind.NAME_REF or not lhs.symbol_name:
                    continue
                sc_id = _scope_for_ir_node(n)
                t_node = next(
                    (
                        by_id[cid]
                        for cid in n.child_ids
                        if cid in by_id and by_id[cid].kind == IRNodeKind.TYPE_ANNOTATION
                    ),
                    None,
                )
                assigned_tag: str | None = None
                if t_node and t_node.child_ids:
                    type_ident = by_id.get(t_node.child_ids[0])
                    if type_ident:
                        t_ref = ref_by_ir.get((mod_sym.file_id, type_ident.node_id))
                        assigned_cls = _resolve_class_symbol_from_ref(t_ref)
                        assigned_tag = (
                            assigned_cls.symbol_id
                            if assigned_cls is not None
                            else _resolve_external_type_from_ref(t_ref)
                        )
                rhs = by_id.get(n.child_ids[-1])
                if (
                    assigned_tag is None
                    and rhs is not None
                    and rhs.kind == IRNodeKind.CALL
                    and rhs.child_ids
                ):
                    callee_ident = by_id.get(rhs.child_ids[0])
                    if callee_ident is not None:
                        c_ref = ref_by_ir.get((mod_sym.file_id, callee_ident.node_id))
                        ctor_cls = _resolve_class_symbol_from_ref(c_ref)
                        assigned_tag = (
                            ctor_cls.symbol_id
                            if ctor_cls is not None
                            else _resolve_external_type_from_ref(c_ref)
                        )
                if assigned_tag is not None:
                    _record_var_type(sc_id, lhs.symbol_name, assigned_tag)
                elif n.cst_type == "assignment":
                    # Non-constructor reassignment clears unambiguous static class type
                    var_types[(sc_id, lhs.symbol_name)] = "__CONFLICT__"

    def _lookup_var_class_id(scope_id: str, name: str) -> str | None:
        cursor: str | None = scope_id
        while cursor is not None:
            sc = scope_by_id.get(cursor)
            if sc is None:
                break
            val = var_types.get((cursor, name))
            if val is not None:
                return None if val == "__CONFLICT__" else val
            cursor = sc.parent_scope_id
        return None

    def _enclosing_class_sym(scope_id: str) -> SymbolRecord | None:
        cursor: str | None = scope_id
        while cursor is not None:
            sc = scope_by_id.get(cursor)
            if sc is None:
                break
            if sc.kind == ScopeKind.CLASS:
                return class_scope_to_sym.get(sc.scope_id)
            cursor = sc.parent_scope_id
        return None

    def _enclosing_callable_symbol_id(scope_id: str, mod_sym: ModuleSymbolTable) -> str | None:
        cursor: str | None = scope_id
        while cursor is not None:
            sc = scope_by_id.get(cursor)
            if sc is None:
                break
            if sc.kind in {ScopeKind.FUNCTION, ScopeKind.ASYNC_FUNCTION} and sc.parent_scope_id:
                parent_sc = scope_by_id.get(sc.parent_scope_id)
                if parent_sc:
                    for s in mod_sym.symbols:
                        if s.scope_id == parent_sc.scope_id and s.name == sc.name:
                            return s.symbol_id
            cursor = sc.parent_scope_id
        return None

    def _resolve_import_binding_for_sym(sym: SymbolRecord) -> ImportBindingRecord | None:
        return import_by_key.get((sym.file_id, sym.scope_id, sym.name))

    def _resolve_attr_on_import_chain(
        binding: ImportBindingRecord,
        attr_name: str,
    ) -> tuple[CallTargetStatus, CallCandidate | None, str | None, str]:
        if binding.status == ImportResolutionStatus.RESOLVED_EXTERNAL and binding.target_module:
            return (
                CallTargetStatus.EXTERNAL,
                None,
                f"{binding.target_module}.{attr_name}",
                f"external_module_attribute:{binding.resolution_reason}",
            )
        if binding.status == ImportResolutionStatus.RESOLVED_INTERNAL and binding.target_file_id:
            tgt_mod_sym = mod_by_file_id.get(binding.target_file_id)
            if tgt_mod_sym is not None:
                sym_in_mod = root_syms_by_file.get(binding.target_file_id, {}).get(attr_name)
                if sym_in_mod is not None:
                    if sym_in_mod.kind in {
                        SymbolKind.FUNCTION,
                        SymbolKind.ASYNC_FUNCTION,
                        SymbolKind.CLASS,
                    }:
                        return (
                            CallTargetStatus.RESOLVED,
                            _candidate_from_symbol(
                                sym_in_mod, tgt_mod_sym.module_name, "MODULE_ATTRIBUTE"
                            ),
                            None,
                            "resolved_internal_module_member",
                        )
                    if sym_in_mod.kind == SymbolKind.IMPORT_ALIAS:
                        re_bind = _resolve_import_binding_for_sym(sym_in_mod)
                        if re_bind is not None:
                            if (
                                re_bind.status == ImportResolutionStatus.RESOLVED_INTERNAL
                                and re_bind.target_symbol_id in sym_by_id
                            ):
                                fin = sym_by_id[re_bind.target_symbol_id]
                                return (
                                    CallTargetStatus.RESOLVED,
                                    _candidate_from_symbol(
                                        fin,
                                        module_name_by_file.get(fin.file_id, ""),
                                        "MODULE_REEXPORT",
                                    ),
                                    None,
                                    "resolved_module_reexport_member",
                                )
                            if (
                                re_bind.status == ImportResolutionStatus.RESOLVED_EXTERNAL
                                and re_bind.target_module
                            ):
                                return (
                                    CallTargetStatus.EXTERNAL,
                                    None,
                                    f"{re_bind.target_module}.{re_bind.target_symbol_name or attr_name}",
                                    "external_reexport_member",
                                )
            return (
                CallTargetStatus.UNRESOLVED,
                None,
                None,
                "attribute_not_found_in_internal_module",
            )
        if binding.status in {ImportResolutionStatus.DYNAMIC, ImportResolutionStatus.UNSUPPORTED}:
            return (
                CallTargetStatus.UNSUPPORTED,
                None,
                None,
                f"dynamic_import_module:{binding.resolution_reason}",
            )
        if binding.status == ImportResolutionStatus.AMBIGUOUS:
            return (
                CallTargetStatus.MULTIPLE_CANDIDATES,
                None,
                None,
                "ambiguous_imported_module",
            )
        return (
            CallTargetStatus.UNRESOLVED,
            None,
            None,
            f"unresolved_imported_module:{binding.resolution_reason}",
        )

    calls_out: list[CallResolutionRecord] = []
    diagnostics_out: list[Diagnostic] = []

    for ir_mod in sorted(ir_document.modules, key=lambda m: m.relative_path):
        mod_sym_opt = mod_by_file_id.get(ir_mod.file_id)
        if mod_sym_opt is None:
            continue
        mod_sym = mod_sym_opt
        by_id = {n.node_id: n for n in ir_mod.nodes}
        scope_by_ir = {sc.ir_node_id: sc.scope_id for sc in mod_sym.scopes}

        def _scope_for_call(
            node: IRNode,
            *,
            node_map: dict[str, IRNode] = by_id,
            sc_map: dict[str, str] = scope_by_ir,
            fallback: str = mod_sym.root_scope_id,
        ) -> str:
            cur: str | None = node.node_id
            while cur is not None:
                if cur in sc_map:
                    return sc_map[cur]
                pn = node_map.get(cur)
                cur = pn.parent_id if pn is not None else None
            return fallback

        for node in ir_mod.nodes:
            if node.kind != IRNodeKind.CALL or not node.child_ids:
                continue
            callee_node = by_id.get(node.child_ids[0])
            if callee_node is None:
                continue

            caller_sc_id = _scope_for_call(node)
            caller_sym_id = _enclosing_callable_symbol_id(caller_sc_id, mod_sym)
            raw_callee = node.symbol_name or callee_node.symbol_name or "<expr>"
            prov = EvidenceProvenance(
                file_id=ir_mod.file_id,
                relative_path=ir_mod.relative_path,
                ir_node_id=node.node_id,
                span=node.span,
                rule="static_call_resolution",
            )

            status = CallTargetStatus.UNRESOLVED
            is_dynamic = False
            target_cand: CallCandidate | None = None
            candidates: tuple[CallCandidate, ...] = ()
            external_target: str | None = None
            reason = "unresolved_call_target"

            if callee_node.kind == IRNodeKind.NAME_REF and callee_node.symbol_name:
                cname = callee_node.symbol_name
                if cname in _DYNAMIC_BUILTINS:
                    status = CallTargetStatus.UNSUPPORTED
                    is_dynamic = True
                    reason = f"dynamic_builtin:{cname}"
                else:
                    callee_ref = ref_by_ir.get((ir_mod.file_id, callee_node.node_id))
                    if (
                        callee_ref is not None
                        and callee_ref.resolution_status == ReferenceResolutionStatus.EXTERNAL
                    ):
                        status = CallTargetStatus.EXTERNAL
                        external_target = f"builtins.{cname}"
                        reason = "python_builtin_call"
                    elif callee_ref is not None and callee_ref.target_symbol_id in sym_by_id:
                        tsym = sym_by_id[callee_ref.target_symbol_id]
                        if tsym.kind in {
                            SymbolKind.FUNCTION,
                            SymbolKind.ASYNC_FUNCTION,
                            SymbolKind.METHOD,
                            SymbolKind.CLASS,
                        }:
                            status = CallTargetStatus.RESOLVED
                            target_cand = _candidate_from_symbol(
                                tsym, module_name_by_file.get(tsym.file_id, ""), "EXACT"
                            )
                            reason = "lexical_direct_call"
                        elif tsym.kind == SymbolKind.IMPORT_ALIAS:
                            imp = _resolve_import_binding_for_sym(tsym)
                            if imp is None:
                                status = CallTargetStatus.UNRESOLVED
                                reason = "missing_import_binding"
                            elif imp.status == ImportResolutionStatus.RESOLVED_INTERNAL:
                                res_sym = _resolve_import_to_symbol(imp)
                                if res_sym is not None and res_sym.kind in {
                                    SymbolKind.FUNCTION,
                                    SymbolKind.ASYNC_FUNCTION,
                                    SymbolKind.METHOD,
                                    SymbolKind.CLASS,
                                }:
                                    status = CallTargetStatus.RESOLVED
                                    target_cand = _candidate_from_symbol(
                                        res_sym,
                                        module_name_by_file.get(res_sym.file_id, ""),
                                        "EXACT",
                                    )
                                    reason = "resolved_imported_callable"
                                else:
                                    status = CallTargetStatus.UNRESOLVED
                                    reason = imp.resolution_reason
                            elif imp.status == ImportResolutionStatus.RESOLVED_EXTERNAL:
                                status = CallTargetStatus.EXTERNAL
                                external_target = (
                                    f"{imp.target_module}.{imp.target_symbol_name or cname}"
                                )
                                reason = imp.resolution_reason
                            elif imp.status in {
                                ImportResolutionStatus.DYNAMIC,
                                ImportResolutionStatus.UNSUPPORTED,
                            }:
                                status = CallTargetStatus.UNSUPPORTED
                                is_dynamic = True
                                reason = imp.resolution_reason
                            elif imp.status == ImportResolutionStatus.AMBIGUOUS:
                                status = CallTargetStatus.MULTIPLE_CANDIDATES
                                reason = imp.resolution_reason
                            else:
                                status = CallTargetStatus.UNRESOLVED
                                reason = imp.resolution_reason
                        else:
                            status = CallTargetStatus.UNSUPPORTED
                            is_dynamic = True
                            reason = "higher_order_or_callable_variable"

            elif callee_node.kind == IRNodeKind.ATTRIBUTE and len(callee_node.child_ids) >= 2:
                recv = by_id.get(callee_node.child_ids[0])
                attr = by_id.get(callee_node.child_ids[-1])
                attr_name = attr.symbol_name if attr and attr.symbol_name else ""
                if recv is not None and attr_name:
                    # 1. `self.method()` / `cls.method()`
                    if (
                        recv.kind == IRNodeKind.NAME_REF
                        and recv.symbol_name in {"self", "cls"}
                        and _enclosing_class_sym(caller_sc_id) is not None
                    ):
                        encl_cls = _enclosing_class_sym(caller_sc_id)
                        if encl_cls is not None:
                            cands = _resolve_method_on_class(
                                encl_cls.symbol_id,
                                attr_name,
                                include_subclass_overrides=True,
                            )
                            if len(cands) == 1:
                                status = CallTargetStatus.RESOLVED
                                target_cand = _candidate_from_symbol(
                                    cands[0],
                                    module_name_by_file.get(cands[0].file_id, ""),
                                    "EXACT",
                                )
                                reason = "self_class_method_call"
                            elif len(cands) > 1:
                                status = CallTargetStatus.MULTIPLE_CANDIDATES
                                candidates = tuple(
                                    _candidate_from_symbol(
                                        c,
                                        module_name_by_file.get(c.file_id, ""),
                                        "INHERITANCE_OVERRIDE",
                                    )
                                    for c in cands
                                )
                                reason = "polymorphic_self_method_overrides"

                    # 2. Typed / locally instantiated receiver (`gw.charge()` or `Service().run()`)
                    if status == CallTargetStatus.UNRESOLVED:
                        typed_cls_id: str | None = None
                        conf_tag = "TYPE_ANNOTATED"
                        if recv.kind == IRNodeKind.NAME_REF and recv.symbol_name:
                            typed_cls_id = _lookup_var_class_id(caller_sc_id, recv.symbol_name)
                        elif recv.kind == IRNodeKind.CALL and recv.child_ids:
                            ctor_ident = by_id.get(recv.child_ids[0])
                            if ctor_ident is not None:
                                ctor_cls = _resolve_class_symbol_from_ref(
                                    ref_by_ir.get((ir_mod.file_id, ctor_ident.node_id))
                                )
                                if ctor_cls is not None:
                                    typed_cls_id = ctor_cls.symbol_id
                                    conf_tag = "EXACT"

                        if typed_cls_id is not None and typed_cls_id.startswith("ext:"):
                            status = CallTargetStatus.EXTERNAL
                            external_target = f"{typed_cls_id[4:]}.{attr_name}"
                            reason = "external_receiver_method_call"
                        elif typed_cls_id is not None:
                            cands = _resolve_method_on_class(
                                typed_cls_id,
                                attr_name,
                                include_subclass_overrides=True,
                            )
                            if len(cands) == 1:
                                status = CallTargetStatus.RESOLVED
                                target_cand = _candidate_from_symbol(
                                    cands[0],
                                    module_name_by_file.get(cands[0].file_id, ""),
                                    conf_tag,
                                )
                                reason = "typed_receiver_method_call"
                            elif len(cands) > 1:
                                status = CallTargetStatus.MULTIPLE_CANDIDATES
                                candidates = tuple(
                                    _candidate_from_symbol(
                                        c,
                                        module_name_by_file.get(c.file_id, ""),
                                        "INHERITANCE_OVERRIDE",
                                    )
                                    for c in cands
                                )
                                reason = "polymorphic_typed_receiver_overrides"

                    # 3. Module alias attribute call (`pay_mod.validate_token()`, `json.loads()`)
                    if (
                        status == CallTargetStatus.UNRESOLVED
                        and recv.kind == IRNodeKind.NAME_REF
                        and recv.symbol_name
                    ):
                        recv_ref = ref_by_ir.get((ir_mod.file_id, recv.node_id))
                        if recv_ref is not None and recv_ref.target_symbol_id in sym_by_id:
                            rsym = sym_by_id[recv_ref.target_symbol_id]
                            if rsym.kind == SymbolKind.IMPORT_ALIAS:
                                imp = _resolve_import_binding_for_sym(rsym)
                                if imp is not None:
                                    (
                                        status,
                                        target_cand,
                                        external_target,
                                        reason,
                                    ) = _resolve_attr_on_import_chain(imp, attr_name)
                                    if imp.status == ImportResolutionStatus.DYNAMIC or (
                                        imp.status == ImportResolutionStatus.UNSUPPORTED
                                    ):
                                        is_dynamic = True

                    # 4. Fallback for completely untyped attribute call -> MULTIPLE_CANDIDATES if >=2 else UNRESOLVED
                    if status == CallTargetStatus.UNRESOLVED:
                        matching = methods_by_name.get(attr_name, [])
                        if len(matching) >= 2:
                            status = CallTargetStatus.MULTIPLE_CANDIDATES
                            candidates = tuple(
                                _candidate_from_symbol(
                                    m,
                                    module_name_by_file.get(m.file_id, ""),
                                    "ATTRIBUTE_NAME_MATCH",
                                )
                                for m in matching
                            )
                            reason = "untyped_receiver_multiple_candidates"
                        elif len(matching) == 1:
                            candidates = (
                                _candidate_from_symbol(
                                    matching[0],
                                    module_name_by_file.get(matching[0].file_id, ""),
                                    "ATTRIBUTE_NAME_MATCH",
                                ),
                            )
                            reason = "untyped_receiver_single_repo_candidate"
            else:
                status = CallTargetStatus.UNSUPPORTED
                is_dynamic = True
                reason = f"dynamic_or_computed_callee:{callee_node.cst_type}"

            if is_dynamic:
                diagnostics_out.append(
                    Diagnostic(
                        code=DiagnosticCode.DYNAMIC_CONSTRUCT,
                        severity=DiagnosticSeverity.INFO,
                        file_id=ir_mod.file_id,
                        relative_path=ir_mod.relative_path,
                        span=DiagnosticSpan(
                            start_byte=node.span.start_byte,
                            end_byte=node.span.end_byte,
                            start_line=node.span.start_line,
                            start_column=node.span.start_column,
                            end_line=node.span.end_line,
                            end_column=node.span.end_column,
                        ),
                        message=f"Conservative dynamic/unsupported call site: {raw_callee} ({reason})",
                    )
                )

            calls_out.append(
                CallResolutionRecord(
                    call_id=_stable_id("call", ir_mod.file_id, node.node_id, raw_callee),
                    caller_file_id=ir_mod.file_id,
                    caller_relative_path=ir_mod.relative_path,
                    caller_module=mod_sym.module_name,
                    caller_scope_id=caller_sc_id,
                    caller_symbol_id=caller_sym_id,
                    call_ir_node_id=node.node_id,
                    raw_callee=raw_callee,
                    callee_span=callee_node.span,
                    call_span=node.span,
                    status=status,
                    is_dynamic=is_dynamic,
                    target=target_cand,
                    candidates=candidates,
                    external_target=external_target,
                    resolution_reason=reason,
                    evidence=prov,
                )
            )

    return CallResolutionResult(
        repo_id=ir_document.repo_id,
        snapshot_id=symbol_table.snapshot_id,
        total_call_sites=len(calls_out),
        calls=tuple(calls_out),
        diagnostics=tuple(diagnostics_out),
    )
