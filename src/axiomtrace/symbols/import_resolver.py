"""Static cross-file Python module and import resolution without code execution."""

from __future__ import annotations

import hashlib
import re
import sys
import tomllib
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path, PurePosixPath

from pydantic import BaseModel, ConfigDict

from axiomtrace.core.diagnostics import (
    Diagnostic,
    DiagnosticCode,
    DiagnosticSeverity,
    DiagnosticSpan,
)
from axiomtrace.ir.nodes import IRDocument, IRModule, IRNode, IRNodeKind
from axiomtrace.symbols.models import (
    EvidenceProvenance,
    ModuleSymbolTable,
    RepositorySymbolTable,
    SymbolKind,
    SymbolRecord,
)
from axiomtrace.symbols.scope_builder import module_name_from_path

_DEP_NAME_RE = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)")


class ImportResolutionStatus(StrEnum):
    """Conservative cross-file import resolution states."""

    RESOLVED_INTERNAL = "RESOLVED_INTERNAL"
    RESOLVED_EXTERNAL = "RESOLVED_EXTERNAL"
    AMBIGUOUS = "AMBIGUOUS"
    UNRESOLVED = "UNRESOLVED"
    DYNAMIC = "DYNAMIC"
    UNSUPPORTED = "UNSUPPORTED"


class ImportBindingRecord(BaseModel):
    """Single resolved, external, ambiguous, dynamic, or unresolved import binding."""

    model_config = ConfigDict(frozen=True)

    binding_id: str
    source_file_id: str
    source_relative_path: str
    source_module: str
    source_scope_id: str
    local_name: str
    local_symbol_id: str | None = None
    raw_module_spec: str
    imported_symbol_name: str | None = None
    is_from_import: bool
    relative_level: int = 0
    status: ImportResolutionStatus
    target_file_id: str | None = None
    target_relative_path: str | None = None
    target_module: str | None = None
    target_symbol_name: str | None = None
    target_symbol_id: str | None = None
    candidate_module_names: tuple[str, ...] = ()
    reexport_chain: tuple[str, ...] = ()
    resolution_reason: str
    evidence: EvidenceProvenance


class ImportCycleRecord(BaseModel):
    """Detected directed internal module import cycle."""

    model_config = ConfigDict(frozen=True)

    cycle_id: str
    modules: tuple[str, ...]


class ImportResolutionResult(BaseModel):
    """Complete deterministic import resolution result across a repository snapshot."""

    model_config = ConfigDict(frozen=True)

    repo_id: str
    snapshot_id: str
    module_index: dict[str, str]
    namespace_packages: tuple[str, ...]
    bindings: tuple[ImportBindingRecord, ...]
    import_cycles: tuple[ImportCycleRecord, ...]
    diagnostics: tuple[Diagnostic, ...] = ()


def _stable_id(prefix: str, *parts: str) -> str:
    h = hashlib.sha256()
    for p in parts:
        h.update(p.encode("utf-8"))
        h.update(b"\x00")
    return f"{prefix}_{h.hexdigest()[:24]}"


def _norm_pkg_name(name: str) -> str:
    return name.strip().lower().replace("-", "_").replace(".", "_")


def extract_declared_dependencies(pyproject_path: Path | None) -> frozenset[str]:
    """Safely parse declared dependency names from pyproject.toml without code execution."""
    if pyproject_path is None:
        return frozenset()
    try:
        if (
            pyproject_path.is_symlink()
            or not pyproject_path.is_file()
            or pyproject_path.stat().st_size > 262_144
        ):
            return frozenset()
        raw = pyproject_path.read_text(encoding="utf-8")
        data = tomllib.loads(raw)
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return frozenset()

    declared: set[str] = set()
    specs: list[object] = []
    project = data.get("project")
    if isinstance(project, dict):
        deps = project.get("dependencies")
        if isinstance(deps, list):
            specs.extend(deps)
        opt = project.get("optional-dependencies")
        if isinstance(opt, dict):
            for grp in opt.values():
                if isinstance(grp, list):
                    specs.extend(grp)
    dep_groups = data.get("dependency-groups")
    if isinstance(dep_groups, dict):
        for grp in dep_groups.values():
            if isinstance(grp, list):
                specs.extend(grp)

    for item in specs:
        if isinstance(item, str):
            m = _DEP_NAME_RE.match(item)
            if m:
                declared.add(_norm_pkg_name(m.group(1)))
    return frozenset(declared)


@dataclass(frozen=True)
class _ParsedImportStmt:
    source_file_id: str
    source_relative_path: str
    source_module: str
    source_scope_id: str
    local_name: str
    raw_module_spec: str
    imported_symbol_name: str | None
    is_from_import: bool
    relative_level: int
    is_wildcard: bool
    node: IRNode


def _extract_dotted_text(node: IRNode, by_id: dict[str, IRNode]) -> str:
    if node.kind == IRNodeKind.NAME_REF and node.symbol_name:
        return node.symbol_name
    parts: list[str] = []
    stack = [node]
    while stack:
        cur = stack.pop()
        if cur.kind == IRNodeKind.NAME_REF and cur.symbol_name:
            parts.append(cur.symbol_name)
        else:
            for cid in reversed(cur.child_ids):
                ch = by_id.get(cid)
                if ch is not None:
                    stack.append(ch)
    return ".".join(parts)


def _parse_relative_spec(
    mod_node: IRNode,
    by_id: dict[str, IRNode],
    source_bytes: bytes | None,
) -> tuple[int, str]:
    if mod_node.cst_type != "relative_import":
        return 0, _extract_dotted_text(mod_node, by_id)
    level = 0
    tail = ""
    for cid in mod_node.child_ids:
        ch = by_id.get(cid)
        if ch is None:
            continue
        if ch.cst_type == "import_prefix":
            if source_bytes is not None and ch.span.end_byte <= len(source_bytes):
                level = (
                    source_bytes[ch.span.start_byte : ch.span.end_byte]
                    .decode("utf-8", errors="ignore")
                    .count(".")
                )
            else:
                level = max(1, ch.span.end_byte - ch.span.start_byte)
        elif ch.cst_type == "dotted_name":
            tail = _extract_dotted_text(ch, by_id)
    return level, tail


def _package_parts_for_file(relative_path: str) -> list[str]:
    pure = PurePosixPath(relative_path)
    parts = list(pure.parts)
    if not parts:
        return []
    if parts[-1] == "__init__.py":
        return parts[:-1]
    return parts[:-1]


def _resolve_relative_module(
    relative_path: str,
    level: int,
    tail: str,
) -> str | None:
    pkg_parts = _package_parts_for_file(relative_path)
    # Relative import level=1 means sibling in current package; requires at least 1 package level
    if level - 1 >= len(pkg_parts):
        return None
    base_parts = pkg_parts[: len(pkg_parts) - (level - 1)]
    if tail:
        return ".".join([*base_parts, *tail.split(".")])
    return ".".join(base_parts)


def _extract_module_imports(
    ir_module: IRModule,
    mod_sym: ModuleSymbolTable,
    source_bytes: bytes | None,
) -> list[_ParsedImportStmt]:
    by_id = {n.node_id: n for n in ir_module.nodes}
    extracted: list[_ParsedImportStmt] = []
    # Map scope ir_node_id -> scope_id so imports inside functions get the right enclosing scope
    scope_by_ir = {sc.ir_node_id: sc.scope_id for sc in mod_sym.scopes}

    def _enclosing_scope_id(node: IRNode) -> str:
        cur = node.parent_id
        while cur is not None:
            if cur in scope_by_ir:
                return scope_by_ir[cur]
            pnode = by_id.get(cur)
            cur = pnode.parent_id if pnode is not None else None
        return mod_sym.root_scope_id

    for node in ir_module.nodes:
        if node.kind != IRNodeKind.IMPORT:
            continue
        scope_id = _enclosing_scope_id(node)
        children = [by_id[cid] for cid in node.child_ids if cid in by_id]

        if node.cst_type == "import_statement":
            for ch in children:
                if ch.cst_type == "aliased_import" and len(ch.child_ids) >= 2:
                    mod_spec = _extract_dotted_text(by_id[ch.child_ids[0]], by_id)
                    alias_node = by_id.get(ch.child_ids[-1])
                    local = alias_node.symbol_name if alias_node and alias_node.symbol_name else ""
                    if local:
                        extracted.append(
                            _ParsedImportStmt(
                                source_file_id=ir_module.file_id,
                                source_relative_path=ir_module.relative_path,
                                source_module=mod_sym.module_name,
                                source_scope_id=scope_id,
                                local_name=local,
                                raw_module_spec=mod_spec,
                                imported_symbol_name=None,
                                is_from_import=False,
                                relative_level=0,
                                is_wildcard=False,
                                node=ch,
                            )
                        )
                elif ch.cst_type == "dotted_name":
                    mod_spec = _extract_dotted_text(ch, by_id)
                    local = mod_spec.split(".", 1)[0] if mod_spec else ""
                    if local:
                        extracted.append(
                            _ParsedImportStmt(
                                source_file_id=ir_module.file_id,
                                source_relative_path=ir_module.relative_path,
                                source_module=mod_sym.module_name,
                                source_scope_id=scope_id,
                                local_name=local,
                                raw_module_spec=mod_spec,
                                imported_symbol_name=None,
                                is_from_import=False,
                                relative_level=0,
                                is_wildcard=False,
                                node=ch,
                            )
                        )
        elif node.cst_type == "import_from_statement" and children:
            level, mod_spec = _parse_relative_spec(children[0], by_id, source_bytes)
            for ch in children[1:]:
                if ch.cst_type == "wildcard_import":
                    extracted.append(
                        _ParsedImportStmt(
                            source_file_id=ir_module.file_id,
                            source_relative_path=ir_module.relative_path,
                            source_module=mod_sym.module_name,
                            source_scope_id=scope_id,
                            local_name="*",
                            raw_module_spec=mod_spec,
                            imported_symbol_name="*",
                            is_from_import=True,
                            relative_level=level,
                            is_wildcard=True,
                            node=ch,
                        )
                    )
                elif ch.cst_type == "aliased_import" and len(ch.child_ids) >= 2:
                    sym_name = _extract_dotted_text(by_id[ch.child_ids[0]], by_id)
                    alias_node = by_id.get(ch.child_ids[-1])
                    local = (
                        alias_node.symbol_name
                        if alias_node and alias_node.symbol_name
                        else sym_name
                    )
                    extracted.append(
                        _ParsedImportStmt(
                            source_file_id=ir_module.file_id,
                            source_relative_path=ir_module.relative_path,
                            source_module=mod_sym.module_name,
                            source_scope_id=scope_id,
                            local_name=local,
                            raw_module_spec=mod_spec,
                            imported_symbol_name=sym_name,
                            is_from_import=True,
                            relative_level=level,
                            is_wildcard=False,
                            node=ch,
                        )
                    )
                else:
                    sym_name = _extract_dotted_text(ch, by_id)
                    if sym_name:
                        extracted.append(
                            _ParsedImportStmt(
                                source_file_id=ir_module.file_id,
                                source_relative_path=ir_module.relative_path,
                                source_module=mod_sym.module_name,
                                source_scope_id=scope_id,
                                local_name=sym_name,
                                raw_module_spec=mod_spec,
                                imported_symbol_name=sym_name,
                                is_from_import=True,
                                relative_level=level,
                                is_wildcard=False,
                                node=ch,
                            )
                        )
    return extracted


def _detect_cycles(edges: dict[str, set[str]]) -> tuple[ImportCycleRecord, ...]:
    """Iteratively detect simple cycles on internal module import graph."""
    visited: set[str] = set()
    on_stack: set[str] = set()
    path: list[str] = []
    seen_cycles: set[tuple[str, ...]] = set()

    for start in sorted(edges):
        if start in visited:
            continue
        stack: list[tuple[str, list[str], int]] = [(start, sorted(edges.get(start, ())), 0)]
        visited.add(start)
        on_stack.add(start)
        path.append(start)

        while stack:
            node, neighbors, idx = stack[-1]
            if idx < len(neighbors):
                stack[-1] = (node, neighbors, idx + 1)
                nxt = neighbors[idx]
                if nxt not in visited:
                    visited.add(nxt)
                    on_stack.add(nxt)
                    path.append(nxt)
                    stack.append((nxt, sorted(edges.get(nxt, ())), 0))
                elif nxt in on_stack:
                    pos = path.index(nxt)
                    cyc = path[pos:]
                    min_idx = min(range(len(cyc)), key=lambda i: cyc[i])
                    canonical = tuple(cyc[min_idx:] + cyc[:min_idx])
                    seen_cycles.add(canonical)
            else:
                stack.pop()
                on_stack.discard(node)
                path.pop()

    return tuple(
        ImportCycleRecord(
            cycle_id=_stable_id("impcyc", *cyc),
            modules=cyc,
        )
        for cyc in sorted(seen_cycles)
    )


def resolve_repository_imports(
    ir_document: IRDocument,
    symbol_table: RepositorySymbolTable,
    *,
    declared_dependencies: frozenset[str] = frozenset(),
    source_by_file_id: dict[str, bytes] | None = None,
    max_reexport_hops: int = 8,
) -> ImportResolutionResult:
    """Resolve static cross-file imports deterministically across repository modules."""
    src_map = source_by_file_id or {}
    sym_by_file_id: dict[str, ModuleSymbolTable] = {m.file_id: m for m in symbol_table.modules}
    ir_by_file_id: dict[str, IRModule] = {m.file_id: m for m in ir_document.modules}

    # Build module index and namespace packages
    module_index: dict[str, str] = {}
    ambiguous_modules: dict[str, list[str]] = {}
    rel_path_by_file: dict[str, str] = {}
    has_src_init = any(m.relative_path == "src/__init__.py" for m in ir_document.modules)
    init_dirs: set[str] = set()
    all_parent_dirs: set[str] = set()

    for ir_mod in ir_document.modules:
        rel_path_by_file[ir_mod.file_id] = ir_mod.relative_path
        pure = PurePosixPath(ir_mod.relative_path)
        parts = list(pure.parts)
        if parts and parts[-1] == "__init__.py" and len(parts) > 1:
            init_dirs.add(".".join(parts[:-1]))
        for d in range(1, len(parts)):
            all_parent_dirs.add(".".join(parts[:d]))

        mname = module_name_from_path(ir_mod.relative_path)
        candidates = [mname]
        if not has_src_init and ir_mod.relative_path.startswith("src/"):
            stripped = module_name_from_path(ir_mod.relative_path[4:])
            if stripped not in candidates:
                candidates.append(stripped)

        for cand in candidates:
            if cand in module_index and module_index[cand] != ir_mod.file_id:
                ambiguous_modules.setdefault(cand, [module_index[cand]]).append(ir_mod.file_id)
            else:
                module_index[cand] = ir_mod.file_id

    namespace_packages = tuple(sorted(all_parent_dirs - init_dirs))

    # Map local symbol lookup per file_id (invariant across `src/` aliases)
    root_sym_by_file: dict[str, dict[str, SymbolRecord]] = {}
    parsed_by_file_local: dict[tuple[str, str], _ParsedImportStmt] = {}
    all_parsed: list[_ParsedImportStmt] = []

    for mod_sym in symbol_table.modules:
        root_syms = {s.name: s for s in mod_sym.symbols if s.scope_id == mod_sym.root_scope_id}
        root_sym_by_file[mod_sym.file_id] = root_syms
        maybe_ir_mod = ir_by_file_id.get(mod_sym.file_id)
        if maybe_ir_mod is None:
            continue
        stmts = _extract_module_imports(maybe_ir_mod, mod_sym, src_map.get(mod_sym.file_id))
        for st in stmts:
            all_parsed.append(st)
            if st.source_scope_id == mod_sym.root_scope_id and not st.is_wildcard:
                parsed_by_file_local[(mod_sym.file_id, st.local_name)] = st

    # Build local symbol id index: (file_id, scope_id, local_name) -> symbol_id
    local_sym_id_map: dict[tuple[str, str, str], str] = {}
    for mod_sym in symbol_table.modules:
        for s in mod_sym.symbols:
            local_sym_id_map[(mod_sym.file_id, s.scope_id, s.name)] = s.symbol_id

    def _resolve_target_module(stmt: _ParsedImportStmt) -> str | None:
        if stmt.relative_level > 0:
            return _resolve_relative_module(
                stmt.source_relative_path, stmt.relative_level, stmt.raw_module_spec
            )
        return stmt.raw_module_spec

    def _follow_reexport(
        start_module: str,
        symbol_name: str,
    ) -> tuple[
        ImportResolutionStatus,
        str | None,
        str | None,
        str | None,
        tuple[str, ...],
        str,
    ]:
        """Follow internal symbol or bounded re-export alias chain."""
        cur_mod = start_module
        cur_name = symbol_name
        visited: set[tuple[str, str]] = set()
        chain: list[str] = []

        for _hop in range(max_reexport_hops + 1):
            sub_mod_candidate = f"{cur_mod}.{cur_name}"
            if sub_mod_candidate in module_index:
                return (
                    ImportResolutionStatus.RESOLVED_INTERNAL,
                    sub_mod_candidate,
                    None,
                    None,
                    tuple(chain),
                    "package_submodule_import",
                )

            cur_file_id = module_index.get(cur_mod)
            if cur_file_id is None:
                return (
                    ImportResolutionStatus.UNRESOLVED,
                    cur_mod,
                    cur_name,
                    None,
                    tuple(chain),
                    "reexport_target_module_unresolved",
                )

            if (cur_file_id, cur_name) in visited:
                return (
                    ImportResolutionStatus.AMBIGUOUS,
                    cur_mod,
                    cur_name,
                    None,
                    tuple(chain),
                    "circular_reexport_cycle",
                )
            visited.add((cur_file_id, cur_name))

            mod_syms = root_sym_by_file.get(cur_file_id, {})
            target_rec = mod_syms.get(cur_name)
            if target_rec is not None and target_rec.kind != SymbolKind.IMPORT_ALIAS:
                return (
                    ImportResolutionStatus.RESOLVED_INTERNAL,
                    cur_mod,
                    target_rec.name,
                    target_rec.symbol_id,
                    tuple(chain),
                    "internal_symbol_declaration",
                )

            reexport_stmt = parsed_by_file_local.get((cur_file_id, cur_name))
            if reexport_stmt is None:
                return (
                    ImportResolutionStatus.UNRESOLVED,
                    cur_mod,
                    cur_name,
                    None,
                    tuple(chain),
                    "symbol_not_found_in_internal_module",
                )

            next_mod = _resolve_target_module(reexport_stmt)
            if not next_mod or next_mod not in module_index:
                return (
                    ImportResolutionStatus.UNRESOLVED,
                    cur_mod,
                    cur_name,
                    None,
                    tuple(chain),
                    "reexport_target_module_unresolved",
                )
            next_name = reexport_stmt.imported_symbol_name
            if next_name is None:
                return (
                    ImportResolutionStatus.RESOLVED_INTERNAL,
                    next_mod,
                    None,
                    None,
                    (*chain, f"{cur_mod}:{cur_name}->{next_mod}"),
                    "reexport_submodule_alias",
                )
            chain.append(f"{cur_mod}:{cur_name}->{next_mod}.{next_name}")
            cur_mod = next_mod
            cur_name = next_name

        return (
            ImportResolutionStatus.UNRESOLVED,
            cur_mod,
            cur_name,
            None,
            tuple(chain),
            "reexport_hop_limit_exceeded",
        )

    bindings: list[ImportBindingRecord] = []
    diagnostics: list[Diagnostic] = []
    internal_edges: dict[str, set[str]] = {}
    ns_set = set(namespace_packages)

    for st in all_parsed:
        prov = EvidenceProvenance(
            file_id=st.source_file_id,
            relative_path=st.source_relative_path,
            ir_node_id=st.node.node_id,
            span=st.node.span,
            rule="static_import_analysis",
        )
        local_sym_id = local_sym_id_map.get((st.source_file_id, st.source_scope_id, st.local_name))

        if st.is_wildcard:
            bindings.append(
                ImportBindingRecord(
                    binding_id=_stable_id("imp", st.source_file_id, st.node.node_id, st.local_name),
                    source_file_id=st.source_file_id,
                    source_relative_path=st.source_relative_path,
                    source_module=st.source_module,
                    source_scope_id=st.source_scope_id,
                    local_name=st.local_name,
                    local_symbol_id=local_sym_id,
                    raw_module_spec=st.raw_module_spec,
                    imported_symbol_name=st.imported_symbol_name,
                    is_from_import=st.is_from_import,
                    relative_level=st.relative_level,
                    status=ImportResolutionStatus.UNSUPPORTED,
                    resolution_reason="wildcard_import",
                    evidence=prov,
                )
            )
            continue

        resolved_mod = _resolve_target_module(st)
        if resolved_mod is None:
            bindings.append(
                ImportBindingRecord(
                    binding_id=_stable_id("imp", st.source_file_id, st.node.node_id, st.local_name),
                    source_file_id=st.source_file_id,
                    source_relative_path=st.source_relative_path,
                    source_module=st.source_module,
                    source_scope_id=st.source_scope_id,
                    local_name=st.local_name,
                    local_symbol_id=local_sym_id,
                    raw_module_spec=st.raw_module_spec,
                    imported_symbol_name=st.imported_symbol_name,
                    is_from_import=st.is_from_import,
                    relative_level=st.relative_level,
                    status=ImportResolutionStatus.UNRESOLVED,
                    resolution_reason="relative_import_beyond_top_level_package",
                    evidence=prov,
                )
            )
            continue

        if resolved_mod in ambiguous_modules:
            bindings.append(
                ImportBindingRecord(
                    binding_id=_stable_id("imp", st.source_file_id, st.node.node_id, st.local_name),
                    source_file_id=st.source_file_id,
                    source_relative_path=st.source_relative_path,
                    source_module=st.source_module,
                    source_scope_id=st.source_scope_id,
                    local_name=st.local_name,
                    local_symbol_id=local_sym_id,
                    raw_module_spec=st.raw_module_spec,
                    imported_symbol_name=st.imported_symbol_name,
                    is_from_import=st.is_from_import,
                    relative_level=st.relative_level,
                    status=ImportResolutionStatus.AMBIGUOUS,
                    candidate_module_names=tuple(sorted(ambiguous_modules[resolved_mod])),
                    resolution_reason="multiple_internal_module_matches",
                    evidence=prov,
                )
            )
            continue

        if resolved_mod in module_index:
            if st.is_from_import and st.imported_symbol_name:
                (
                    sym_status,
                    fin_mod,
                    fin_sym_name,
                    fin_sym_id,
                    chain,
                    reason,
                ) = _follow_reexport(resolved_mod, st.imported_symbol_name)
                fin_file_id = module_index.get(fin_mod) if fin_mod else None
                fin_rel = rel_path_by_file.get(fin_file_id) if fin_file_id else None
                if sym_status == ImportResolutionStatus.RESOLVED_INTERNAL and fin_mod:
                    internal_edges.setdefault(st.source_module, set()).add(fin_mod)
                bindings.append(
                    ImportBindingRecord(
                        binding_id=_stable_id(
                            "imp", st.source_file_id, st.node.node_id, st.local_name
                        ),
                        source_file_id=st.source_file_id,
                        source_relative_path=st.source_relative_path,
                        source_module=st.source_module,
                        source_scope_id=st.source_scope_id,
                        local_name=st.local_name,
                        local_symbol_id=local_sym_id,
                        raw_module_spec=st.raw_module_spec,
                        imported_symbol_name=st.imported_symbol_name,
                        is_from_import=st.is_from_import,
                        relative_level=st.relative_level,
                        status=sym_status,
                        target_file_id=fin_file_id,
                        target_relative_path=fin_rel,
                        target_module=fin_mod,
                        target_symbol_name=fin_sym_name,
                        target_symbol_id=fin_sym_id,
                        reexport_chain=chain,
                        resolution_reason=reason,
                        evidence=prov,
                    )
                )
            else:
                tgt_fid = module_index[resolved_mod]
                internal_edges.setdefault(st.source_module, set()).add(resolved_mod)
                bindings.append(
                    ImportBindingRecord(
                        binding_id=_stable_id(
                            "imp", st.source_file_id, st.node.node_id, st.local_name
                        ),
                        source_file_id=st.source_file_id,
                        source_relative_path=st.source_relative_path,
                        source_module=st.source_module,
                        source_scope_id=st.source_scope_id,
                        local_name=st.local_name,
                        local_symbol_id=local_sym_id,
                        raw_module_spec=st.raw_module_spec,
                        imported_symbol_name=None,
                        is_from_import=st.is_from_import,
                        relative_level=st.relative_level,
                        status=ImportResolutionStatus.RESOLVED_INTERNAL,
                        target_file_id=tgt_fid,
                        target_relative_path=rel_path_by_file[tgt_fid],
                        target_module=resolved_mod,
                        resolution_reason="internal_module_match",
                        evidence=prov,
                    )
                )
            continue

        if resolved_mod in ns_set:
            sub_mod = (
                f"{resolved_mod}.{st.imported_symbol_name}"
                if st.is_from_import and st.imported_symbol_name
                else resolved_mod
            )
            if sub_mod in module_index:
                tgt_fid = module_index[sub_mod]
                internal_edges.setdefault(st.source_module, set()).add(sub_mod)
                bindings.append(
                    ImportBindingRecord(
                        binding_id=_stable_id(
                            "imp", st.source_file_id, st.node.node_id, st.local_name
                        ),
                        source_file_id=st.source_file_id,
                        source_relative_path=st.source_relative_path,
                        source_module=st.source_module,
                        source_scope_id=st.source_scope_id,
                        local_name=st.local_name,
                        local_symbol_id=local_sym_id,
                        raw_module_spec=st.raw_module_spec,
                        imported_symbol_name=st.imported_symbol_name,
                        is_from_import=st.is_from_import,
                        relative_level=st.relative_level,
                        status=ImportResolutionStatus.RESOLVED_INTERNAL,
                        target_file_id=tgt_fid,
                        target_relative_path=rel_path_by_file[tgt_fid],
                        target_module=sub_mod,
                        resolution_reason="internal_namespace_submodule",
                        evidence=prov,
                    )
                )
            else:
                bindings.append(
                    ImportBindingRecord(
                        binding_id=_stable_id(
                            "imp", st.source_file_id, st.node.node_id, st.local_name
                        ),
                        source_file_id=st.source_file_id,
                        source_relative_path=st.source_relative_path,
                        source_module=st.source_module,
                        source_scope_id=st.source_scope_id,
                        local_name=st.local_name,
                        local_symbol_id=local_sym_id,
                        raw_module_spec=st.raw_module_spec,
                        imported_symbol_name=st.imported_symbol_name,
                        is_from_import=st.is_from_import,
                        relative_level=st.relative_level,
                        status=ImportResolutionStatus.RESOLVED_INTERNAL,
                        target_module=resolved_mod,
                        resolution_reason="internal_namespace_package",
                        evidence=prov,
                    )
                )
            continue

        # Check static external establishment only for non-relative imports
        status = ImportResolutionStatus.UNRESOLVED
        reason = "unverified_external_or_missing_module"
        if st.relative_level == 0 and resolved_mod:
            root_pkg = resolved_mod.split(".", 1)[0]
            if root_pkg in sys.stdlib_module_names:
                status = ImportResolutionStatus.RESOLVED_EXTERNAL
                reason = "python_stdlib"
            elif _norm_pkg_name(root_pkg) in declared_dependencies:
                status = ImportResolutionStatus.RESOLVED_EXTERNAL
                reason = "declared_pyproject_dependency"

        bindings.append(
            ImportBindingRecord(
                binding_id=_stable_id("imp", st.source_file_id, st.node.node_id, st.local_name),
                source_file_id=st.source_file_id,
                source_relative_path=st.source_relative_path,
                source_module=st.source_module,
                source_scope_id=st.source_scope_id,
                local_name=st.local_name,
                local_symbol_id=local_sym_id,
                raw_module_spec=st.raw_module_spec,
                imported_symbol_name=st.imported_symbol_name,
                is_from_import=st.is_from_import,
                relative_level=st.relative_level,
                status=status,
                target_module=resolved_mod
                if status == ImportResolutionStatus.RESOLVED_EXTERNAL
                else None,
                target_symbol_name=st.imported_symbol_name
                if status == ImportResolutionStatus.RESOLVED_EXTERNAL
                else None,
                resolution_reason=reason,
                evidence=prov,
            )
        )

    # Also detect dynamic runtime imports (`importlib.import_module(...)`, `__import__(...)`)
    for ir_mod in ir_document.modules:
        maybe_mod_sym = sym_by_file_id.get(ir_mod.file_id)
        if maybe_mod_sym is None:
            continue
        for node in ir_mod.nodes:
            if node.kind == IRNodeKind.CALL and node.symbol_name in {
                "__import__",
                "importlib.import_module",
                "import_module",
            }:
                prov = EvidenceProvenance(
                    file_id=ir_mod.file_id,
                    relative_path=ir_mod.relative_path,
                    ir_node_id=node.node_id,
                    span=node.span,
                    rule="dynamic_import_call",
                )
                bindings.append(
                    ImportBindingRecord(
                        binding_id=_stable_id("imp", ir_mod.file_id, node.node_id, "dynamic"),
                        source_file_id=ir_mod.file_id,
                        source_relative_path=ir_mod.relative_path,
                        source_module=maybe_mod_sym.module_name,
                        source_scope_id=maybe_mod_sym.root_scope_id,
                        local_name=node.symbol_name,
                        raw_module_spec="<dynamic>",
                        imported_symbol_name=None,
                        is_from_import=False,
                        relative_level=0,
                        status=ImportResolutionStatus.DYNAMIC,
                        resolution_reason=f"dynamic_import_call:{node.symbol_name}",
                        evidence=prov,
                    )
                )

    cycles = _detect_cycles(internal_edges)
    for cyc in cycles:
        diagnostics.append(
            Diagnostic(
                code=DiagnosticCode.AMBIGUOUS_SYMBOL,
                severity=DiagnosticSeverity.WARNING,
                message=f"Circular internal import cycle detected: {' -> '.join(cyc.modules)}",
                span=DiagnosticSpan(
                    start_byte=0,
                    end_byte=0,
                    start_line=1,
                    start_column=0,
                    end_line=1,
                    end_column=0,
                ),
            )
        )

    return ImportResolutionResult(
        repo_id=ir_document.repo_id,
        snapshot_id=symbol_table.snapshot_id,
        module_index=dict(sorted(module_index.items())),
        namespace_packages=namespace_packages,
        bindings=tuple(bindings),
        import_cycles=cycles,
        diagnostics=tuple(diagnostics),
    )
