"""Targeted edge-case unit tests for git metadata, limits, IR errors, and coverage."""

from __future__ import annotations

import os
from pathlib import Path
from unittest.mock import patch

import pytest

from axiomtrace.core.diagnostics import DiagnosticCode
from axiomtrace.core.errors import IngestionError, IRValidationError
from axiomtrace.core.limits import ResourceLimits
from axiomtrace.coverage.models import CoverageStatus
from axiomtrace.coverage.parsing_coverage import compute_tier2_parsing_coverage
from axiomtrace.coverage.source_coverage import compute_tier1_source_coverage
from axiomtrace.ingestion.repository import ingest_repository
from axiomtrace.inventory.exclusions import ExclusionPolicy
from axiomtrace.inventory.manifest import manifest_from_json, manifest_to_json
from axiomtrace.inventory.models import EncodingStatus, FileStatus, InventoryEntry, LineEndingStyle
from axiomtrace.inventory.scanner import build_source_inventory
from axiomtrace.ir.nodes import IRDocument, IRModule, IRNode, IRNodeKind, NormalizationStatus
from axiomtrace.ir.normalization import normalize_parse_result
from axiomtrace.ir.serialization import ir_from_json, ir_to_json
from axiomtrace.ir.source_span import SourceSpan
from axiomtrace.ir.validation import validate_ir_document
from axiomtrace.parsing.diagnostics import ParseResult, ParserMetadata, ParseStatus
from axiomtrace.parsing.python_parser import PythonTreeSitterParser
from axiomtrace.parsing.registry import ParserRegistry


@pytest.mark.unit
def test_detached_git_head_and_unsafe_git_ref_ignored(tmp_path: Path) -> None:
    repo = tmp_path / "detached"
    (repo / ".git").mkdir(parents=True)
    sha = "b" * 40
    (repo / ".git" / "HEAD").write_text(sha + "\n", encoding="utf-8")
    (repo / "a.py").write_text("x = 1\n", encoding="utf-8")

    res = ingest_repository(repo)
    assert res.is_git_repo is True
    assert res.git_revision == sha

    # Unsafe ref traversal inside .git/HEAD must return None cleanly
    (repo / ".git" / "HEAD").write_text("ref: ../../etc/passwd\n", encoding="utf-8")
    res2 = ingest_repository(repo)
    assert res2.git_revision is None


@pytest.mark.unit
def test_total_bytes_limit_and_deadline_exceeded_mark_incomplete(tmp_path: Path) -> None:
    repo = tmp_path / "cap_repo"
    repo.mkdir()
    (repo / "a.py").write_bytes(b"a = 1\n" * 50)  # 300 bytes
    (repo / "b.py").write_bytes(b"b = 2\n" * 50)  # 300 bytes

    lim = ResourceLimits(max_file_bytes=400, max_total_bytes=400)
    res = ingest_repository(repo, limits=lim)
    assert res.incomplete is True
    assert any(e.status == "RESOURCE_LIMIT_BLOCKED" for e in res.discovered_entries)

    # Deadline exceeded simulation
    ticks = iter([0.0, 999.0])
    with patch(
        "axiomtrace.ingestion.repository.time.monotonic", side_effect=lambda: next(ticks, 999.0)
    ):
        res_dl = ingest_repository(repo, limits=ResourceLimits(deadline_seconds=1.0))
    assert res_dl.incomplete is True
    assert any(d.code == DiagnosticCode.DEADLINE_EXCEEDED for d in res_dl.diagnostics)


@pytest.mark.unit
def test_unreadable_directory_and_non_file_root_link(tmp_path: Path) -> None:
    repo = tmp_path / "scan_err"
    sub = repo / "locked_dir"
    sub.mkdir(parents=True)
    (repo / "ok.py").write_text("x = 1\n", encoding="utf-8")

    orig_scandir = os.scandir

    def fake_scandir(path: Path | str):  # type: ignore[no-untyped-def]
        if Path(path) == sub:
            raise PermissionError("locked")
        return orig_scandir(path)

    with patch("axiomtrace.ingestion.repository.os.scandir", side_effect=fake_scandir):
        res = ingest_repository(repo)
    assert res.incomplete is True
    assert any(d.code == DiagnosticCode.UNREADABLE_FILE for d in res.diagnostics)

    with (
        patch("axiomtrace.ingestion.repository.is_reparse_or_link", return_value=True),
        pytest.raises(IngestionError),
    ):
        ingest_repository(repo)


@pytest.mark.unit
def test_inventory_mixed_newlines_manifest_roundtrip_and_uncertain_coverage(tmp_path: Path) -> None:
    repo = tmp_path / "mixed_nl"
    repo.mkdir()
    (repo / "mixed.py").write_bytes(b"a = 1\r\nb = 2\nc = 3\n")
    (repo / "empty.py").write_bytes(b"")

    ing = ingest_repository(repo)
    inv = build_source_inventory(ing, ExclusionPolicy())
    by_p = {e.relative_path: e for e in inv.entries}
    assert by_p["mixed.py"].line_ending == LineEndingStyle.MIXED
    assert by_p["empty.py"].line_ending == LineEndingStyle.NONE

    rt = manifest_from_json(manifest_to_json(inv))
    assert rt == inv

    # Uncertain denominator checks
    t1_unc = compute_tier1_source_coverage([], discovery_incomplete=True)
    assert t1_unc.status == CoverageStatus.DENOMINATOR_UNCERTAIN
    t1_unc_nonempty = compute_tier1_source_coverage(inv.entries, discovery_incomplete=True)
    assert t1_unc_nonempty.status == CoverageStatus.DENOMINATOR_UNCERTAIN

    t2_unc = compute_tier2_parsing_coverage([], [], discovery_incomplete=True)
    assert t2_unc.status == CoverageStatus.DENOMINATOR_UNCERTAIN

    # Resource limit / encoding failure entries in Tier 2
    meta = ParserMetadata("python", "tree-sitter", "0.27.0", "tree-sitter-python", "0.25.0", 15)
    lim_entry = InventoryEntry(
        file_id="f_lim",
        relative_path="lim.py",
        detected_language="python",
        size=100,
        sha256="c" * 64,
        read_ok=True,
        encoding_status=EncodingStatus.UTF8,
        line_ending=LineEndingStyle.LF,
        status=FileStatus.ELIGIBLE,
    )
    lim_pr = ParseResult(
        file_id="f_lim",
        relative_path="lim.py",
        status=ParseStatus.RESOURCE_LIMIT_EXCEEDED,
        metadata=meta,
        total_bytes=100,
        parsed_bytes=0,
        error_bytes=100,
        max_cst_depth=0,
        error_node_count=0,
        missing_node_count=0,
        tree=None,
        diagnostics=(),
    )
    t2_lim = compute_tier2_parsing_coverage([lim_entry], [lim_pr], discovery_incomplete=False)
    assert t2_lim.resource_limit_blocked_files == 1
    assert t2_lim.status == CoverageStatus.INCOMPLETE_COVERAGE


@pytest.mark.unit
def test_ir_max_nodes_limit_and_validation_edge_cases() -> None:
    parser = PythonTreeSitterParser()
    src = b"def f(a, b, c):\n    x = a + b + c\n    return x\n"
    pr = parser.parse_bytes("f1", "f.py", src, ResourceLimits())
    capped_mod = normalize_parse_result(pr, ResourceLimits(max_ir_nodes=3))
    assert capped_mod.completeness == "INCOMPLETE"
    assert len(capped_mod.nodes) == 3

    reg = ParserRegistry.default()
    assert reg.supported_languages() == ("python",)

    # Validation edge cases: schema version, wrong root kind, child_ids mismatch, span escape
    sp_root = SourceSpan(
        start_byte=0, end_byte=10, start_line=1, start_column=0, end_line=1, end_column=10
    )
    sp_escape = SourceSpan(
        start_byte=0, end_byte=12, start_line=1, start_column=0, end_line=1, end_column=12
    )
    root_bad_kind = IRNode(
        node_id="r1",
        kind=IRNodeKind.LITERAL,
        parent_id=None,
        child_ids=("missing_c",),
        file_id="f1",
        span=sp_root,
        normalization_status=NormalizationStatus.NORMALIZED,
    )
    child_escape = IRNode(
        node_id="c1",
        kind=IRNodeKind.NAME_REF,
        parent_id="r1",
        child_ids=(),
        file_id="f1",
        span=sp_escape,
        normalization_status=NormalizationStatus.NORMALIZED,
    )
    mod = IRModule(
        file_id="f1",
        relative_path="f.py",
        file_byte_length=12,
        parse_status="PARSED_FULL",
        completeness="COMPLETE",
        nodes=(root_bad_kind, child_escape),
    )
    doc = IRDocument(
        schema_version="0.0.1",
        repo_id="r",
        snapshot_id="s",
        manifest_snapshot_id="s",
        modules=(mod, mod),
        completeness="COMPLETE",
    )
    errs = validate_ir_document(doc)
    assert any("Unsupported IR schema_version" in e for e in errs)
    assert any("Duplicate IRModule file_id" in e for e in errs)
    assert any("Root node must have kind MODULE" in e for e in errs)
    assert any("Missing child reference" in e for e in errs)
    assert any("missing child link" in e for e in errs)
    assert any("escapes parent" in e for e in errs)

    with pytest.raises(IRValidationError):
        ir_from_json("{not valid json")
    with pytest.raises(IRValidationError):
        ir_from_json("[1, 2, 3]")
    with pytest.raises(IRValidationError):
        ir_to_json(doc)
