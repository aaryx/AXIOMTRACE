"""Unit and integration tests for M03.1 lexical scopes and deterministic symbol tables."""

from __future__ import annotations

from pathlib import Path

import pytest

from axiomtrace.core.errors import IRValidationError
from axiomtrace.core.limits import ResourceLimits
from axiomtrace.ir.nodes import IRDocument, IRModule
from axiomtrace.ir.normalization import normalize_parse_result
from axiomtrace.parsing.python_parser import PythonTreeSitterParser
from axiomtrace.pipeline import run_foundation_pipeline
from axiomtrace.symbols.models import (
    ClosureCaptureRecord,
    ReferenceKind,
    ReferenceResolutionStatus,
    ScopeKind,
    SymbolKind,
    SymbolResolutionStatus,
)
from axiomtrace.symbols.scope_builder import (
    build_module_symbol_table,
    build_repository_symbol_table,
)
from axiomtrace.symbols.serialization import symbol_table_from_json, symbol_table_to_json
from axiomtrace.symbols.validation import validate_symbol_table

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures"


def _parse_single(
    src: bytes,
    rel_path: str = "app/sample.py",
    file_id: str = "file_sample_0001",
    snapshot_id: str = "snap_sample_0001",
) -> tuple[IRModule, bytes]:
    parser = PythonTreeSitterParser()
    pr = parser.parse_bytes(file_id, rel_path, src, ResourceLimits())
    ir_mod = normalize_parse_result(pr, ResourceLimits())
    return ir_mod, src


@pytest.mark.unit
def test_lexical_scopes_nested_closures_global_nonlocal_and_shadowing() -> None:
    src = (
        b"g_state = 0\n"
        b"x = 100\n"
        b"def outer(p, x: int = 1, *args, **kwargs):\n"
        b"    global g_state\n"
        b"    g_state = 1\n"
        b"    captured = 10\n"
        b"    def inner(y):\n"
        b"        nonlocal captured\n"
        b"        captured = captured + y + p\n"
        b"        return captured + x\n"
        b"    return inner(2)\n"
    )
    ir_mod, raw = _parse_single(src)
    mod_sym = build_module_symbol_table(
        ir_mod,
        source_bytes=raw,
        snapshot_id="snap_1",
        repo_id="repo_1",
    )

    assert mod_sym.module_name == "app.sample"
    scope_kinds = {s.name: s.kind for s in mod_sym.scopes}
    assert scope_kinds["<module>"] == ScopeKind.MODULE
    assert scope_kinds["outer"] == ScopeKind.FUNCTION
    assert scope_kinds["inner"] == ScopeKind.FUNCTION

    outer_scope = next(s for s in mod_sym.scopes if s.name == "outer")
    inner_scope = next(s for s in mod_sym.scopes if s.name == "inner")
    assert outer_scope.parent_scope_id == mod_sym.root_scope_id
    assert inner_scope.parent_scope_id == outer_scope.scope_id
    assert "g_state" in outer_scope.global_names
    assert "captured" in inner_scope.nonlocal_names

    # Parameter x shadows module-level x
    mod_x = next(
        s for s in mod_sym.symbols if s.name == "x" and s.scope_id == mod_sym.root_scope_id
    )
    outer_x = next(
        s for s in mod_sym.symbols if s.name == "x" and s.scope_id == outer_scope.scope_id
    )
    assert outer_x.kind == SymbolKind.PARAMETER
    assert outer_x.shadows_symbol_id == mod_x.symbol_id

    # global g_state does not create a local variable inside outer
    assert not any(
        s.name == "g_state" and s.scope_id == outer_scope.scope_id for s in mod_sym.symbols
    )

    # nonlocal captured and closure-captured p are tracked explicitly
    captures = {(c.symbol_name, c.is_nonlocal) for c in mod_sym.closure_captures}
    assert ("captured", True) in captures
    assert ("p", False) in captures

    # No duplicate symbol declaration for inner references inside inner
    read_refs = [
        r
        for r in mod_sym.references
        if r.scope_id == inner_scope.scope_id and r.reference_kind == ReferenceKind.READ
    ]
    ref_targets = {r.name: r.target_symbol_id for r in read_refs}
    outer_p = next(
        s for s in mod_sym.symbols if s.name == "p" and s.scope_id == outer_scope.scope_id
    )
    outer_captured = next(
        s for s in mod_sym.symbols if s.name == "captured" and s.scope_id == outer_scope.scope_id
    )
    assert ref_targets["p"] == outer_p.symbol_id
    assert ref_targets["x"] == outer_x.symbol_id
    assert ref_targets["captured"] == outer_captured.symbol_id


@pytest.mark.unit
def test_class_scope_skip_rule_and_comprehension_scope_isolation() -> None:
    src = (
        b"rate = 5\n"
        b"class Order:\n"
        b"    rate = 99\n"
        b"    def compute(self, items):\n"
        b"        total = [item + rate for item in items]\n"
        b"        return total\n"
    )
    ir_mod, raw = _parse_single(src)
    mod_sym = build_module_symbol_table(
        ir_mod, source_bytes=raw, snapshot_id="snap_1", repo_id="repo_1"
    )

    mod_rate = next(
        s for s in mod_sym.symbols if s.name == "rate" and s.scope_id == mod_sym.root_scope_id
    )
    cls_scope = next(s for s in mod_sym.scopes if s.kind == ScopeKind.CLASS)
    cls_rate = next(
        s for s in mod_sym.symbols if s.name == "rate" and s.scope_id == cls_scope.scope_id
    )
    method_sym = next(s for s in mod_sym.symbols if s.name == "compute")
    assert method_sym.kind == SymbolKind.METHOD

    comp_scope = next(s for s in mod_sym.scopes if s.kind == ScopeKind.COMPREHENSION)
    # Loop variable `item` belongs to comprehension scope, not compute() scope
    assert any(s.name == "item" and s.scope_id == comp_scope.scope_id for s in mod_sym.symbols)
    compute_scope = next(s for s in mod_sym.scopes if s.name == "compute")
    assert not any(
        s.name == "item" and s.scope_id == compute_scope.scope_id for s in mod_sym.symbols
    )

    # Python LEGB skips class scopes: `rate` inside list comprehension resolves to module `rate`, NOT `Order.rate`
    rate_ref = next(
        r for r in mod_sym.references if r.name == "rate" and r.scope_id == comp_scope.scope_id
    )
    assert rate_ref.target_symbol_id == mod_rate.symbol_id
    assert rate_ref.target_symbol_id != cls_rate.symbol_id


@pytest.mark.unit
def test_dynamic_and_missing_nonlocal_constructs_stay_explicit() -> None:
    src = (
        b"def dangerous(code_str):\n"
        b"    nonlocal ghost\n"
        b"    ghost = 1\n"
        b"    fn = lambda a: a + missing_name\n"
        b"    return eval(code_str)\n"
    )
    ir_mod, raw = _parse_single(src)
    mod_sym = build_module_symbol_table(
        ir_mod, source_bytes=raw, snapshot_id="snap_1", repo_id="repo_1"
    )

    assert any(s.kind == ScopeKind.LAMBDA for s in mod_sym.scopes)
    assert any("eval" in u.reason or "dynamic" in u.reason for u in mod_sym.unsupported_constructs)
    missing_ref = next(r for r in mod_sym.references if r.name == "missing_name")
    assert missing_ref.resolution_status == ReferenceResolutionStatus.UNRESOLVED
    assert missing_ref.target_symbol_id is None
    ghost_sym = next((s for s in mod_sym.symbols if s.name == "ghost"), None)
    assert ghost_sym is None or ghost_sym.resolution_status == SymbolResolutionStatus.UNRESOLVED


@pytest.mark.unit
def test_symbol_table_serialization_roundtrip_and_validation() -> None:
    res = run_foundation_pipeline(FIXTURES_DIR / "valid_commerce_app")
    src_by_id = {}
    for entry in res.manifest.entries:
        p = FIXTURES_DIR / "valid_commerce_app" / entry.relative_path
        if p.is_file():
            src_by_id[entry.file_id] = p.read_bytes()

    repo_sym = build_repository_symbol_table(
        res.ir_document,
        source_by_file_id=src_by_id,
    )
    assert validate_symbol_table(repo_sym) == []
    json_payload = symbol_table_to_json(repo_sym)
    restored = symbol_table_from_json(json_payload)
    assert restored == repo_sym
    assert validate_symbol_table(restored) == []

    # Repeated build gives identical symbol IDs and JSON output
    repo_sym_2 = build_repository_symbol_table(res.ir_document, source_by_file_id=src_by_id)
    assert symbol_table_to_json(repo_sym_2) == json_payload


@pytest.mark.unit
def test_validator_catches_dangling_parent_and_duplicate_symbol_ids() -> None:
    src = b"def ok(a):\n    return a\n"
    ir_mod, raw = _parse_single(src)
    mod_sym = build_module_symbol_table(
        ir_mod, source_bytes=raw, snapshot_id="snap_1", repo_id="repo_1"
    )
    doc = IRDocument(
        repo_id="repo_1",
        snapshot_id="snap_1",
        manifest_snapshot_id="snap_1",
        modules=(ir_mod,),
        completeness="COMPLETE",
    )
    repo_sym = build_repository_symbol_table(doc, source_by_file_id={ir_mod.file_id: raw})
    assert validate_symbol_table(repo_sym) == []

    # Corrupt parent_scope_id
    bad_scope = mod_sym.scopes[0].model_copy(update={"parent_scope_id": "missing_scope"})
    bad_mod = mod_sym.model_copy(update={"scopes": (bad_scope, *mod_sym.scopes[1:])})
    bad_repo = repo_sym.model_copy(update={"modules": (bad_mod,)})
    errs = validate_symbol_table(bad_repo)
    assert any("parent_scope_id" in e for e in errs)

    # Corrupt duplicate symbol ID
    dup_sym = mod_sym.symbols[0]
    bad_mod2 = mod_sym.model_copy(update={"symbols": (*mod_sym.symbols, dup_sym)})
    bad_repo2 = repo_sym.model_copy(update={"modules": (bad_mod2,)})
    errs2 = validate_symbol_table(bad_repo2)
    assert any("Duplicate symbol_id" in e for e in errs2)

    # Corrupt root/scope/shadow/reference/closure integrity
    bad_mod3 = mod_sym.model_copy(
        update={
            "root_scope_id": "nonexistent_root",
            "scopes": (
                mod_sym.scopes[0].model_copy(update={"child_scope_ids": ("missing_child",)}),
                mod_sym.scopes[0],
            ),
            "symbols": (
                mod_sym.symbols[0].model_copy(
                    update={"scope_id": "bad_scope", "shadows_symbol_id": "missing_shadow"}
                ),
            ),
            "references": (
                mod_sym.references[0].model_copy(
                    update={
                        "scope_id": "bad_scope",
                        "resolution_status": ReferenceResolutionStatus.RESOLVED,
                        "target_symbol_id": None,
                    }
                ),
                mod_sym.references[0].model_copy(
                    update={"reference_id": "ref_bad_target", "target_symbol_id": "missing_sym"}
                ),
                mod_sym.references[0].model_copy(
                    update={"reference_id": mod_sym.references[0].reference_id}
                ),
            ),
            "closure_captures": (
                ClosureCaptureRecord(
                    capture_id="cap_bad",
                    inner_scope_id="missing_inner",
                    outer_scope_id="missing_outer",
                    symbol_name="x",
                    target_symbol_id="missing_sym",
                    is_nonlocal=False,
                    evidence=mod_sym.symbols[0].evidence,
                ),
            ),
        }
    )
    errs3 = validate_symbol_table(repo_sym.model_copy(update={"modules": (bad_mod3,)}))
    assert any("Missing root_scope_id" in e for e in errs3)
    assert any("Duplicate reference_id" in e for e in errs3)
    assert any("Closure capture cap_bad" in e for e in errs3)
    assert any("Duplicate scope_id" in e for e in errs3)
    assert any("Dangling child_scope_id" in e for e in errs3)
    assert any("missing scope_id" in e for e in errs3)
    assert any("shadows missing symbol_id" in e for e in errs3)
    assert any("RESOLVED with null target" in e for e in errs3)
    assert any("targets missing symbol_id" in e for e in errs3)

    with pytest.raises(IRValidationError):
        symbol_table_from_json("{not valid json")


@pytest.mark.unit
def test_async_imports_loops_context_managers_inheritance_and_empty_module() -> None:
    src = (
        b"import pkg.sub as sub_alias\n"
        b"from mod import *\n"
        b"class Base:\n"
        b"    pass\n"
        b"class Derived(Base):\n"
        b"    async def run(self, pairs):\n"
        b"        global late_global\n"
        b"        late_global = 1\n"
        b"        for left, right in pairs:\n"
        b"            try:\n"
        b"                with open('f') as handle:\n"
        b"                    print(left, right, handle, sub_alias)\n"
        b"            except Exception as err:\n"
        b"                print(err)\n"
    )
    ir_mod, raw = _parse_single(src, rel_path="pkg/__init__.py", file_id="file_init")
    mod_sym = build_module_symbol_table(
        ir_mod, source_bytes=raw, snapshot_id="snap_1", repo_id="repo_1"
    )
    assert mod_sym.module_name == "pkg"
    assert any(u.construct_kind == "wildcard_import" for u in mod_sym.unsupported_constructs)
    assert any(
        s.kind == SymbolKind.ASYNC_FUNCTION or s.kind == SymbolKind.METHOD for s in mod_sym.symbols
    )
    assert any(
        s.name == "late_global" and s.resolution_status == SymbolResolutionStatus.GLOBAL_DECLARED
        for s in mod_sym.symbols
    )
    assert any(s.name == "left" and s.kind == SymbolKind.VARIABLE for s in mod_sym.symbols)
    assert any(s.name == "handle" and s.kind == SymbolKind.VARIABLE for s in mod_sym.symbols)
    assert any(s.name == "err" and s.kind == SymbolKind.VARIABLE for s in mod_sym.symbols)
    base_ref = next(r for r in mod_sym.references if r.name == "Base")
    assert base_ref.reference_kind == ReferenceKind.BASE_CLASS
    assert base_ref.resolution_status == ReferenceResolutionStatus.RESOLVED

    # Empty module fallback
    empty_ir, empty_raw = _parse_single(b"", rel_path="empty.py", file_id="file_empty")
    empty_no_nodes = empty_ir.model_copy(update={"nodes": ()})
    empty_sym = build_module_symbol_table(
        empty_no_nodes, source_bytes=empty_raw, snapshot_id="snap_1", repo_id="repo_1"
    )
    assert len(empty_sym.scopes) == 1
    assert empty_sym.scopes[0].name == "<module>"
