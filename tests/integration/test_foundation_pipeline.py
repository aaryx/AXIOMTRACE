"""End-to-end integration tests for Components 1-4 and Tier 1-2 coverage."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from axiomtrace.coverage.models import CoverageStatus
from axiomtrace.ir.serialization import ir_from_json, ir_to_json
from axiomtrace.ir.validation import validate_ir_document
from axiomtrace.pipeline import run_foundation_pipeline

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures"


@pytest.mark.integration
def test_end_to_end_valid_commerce_fixture_deterministic_and_readonly() -> None:
    fixture = FIXTURES_DIR / "valid_commerce_app"
    before_files = sorted(
        (p.relative_to(fixture).as_posix(), p.read_bytes())
        for p in fixture.rglob("*")
        if p.is_file()
    )

    r1 = run_foundation_pipeline(fixture)
    r2 = run_foundation_pipeline(fixture)

    assert r1.manifest.snapshot_id == r2.manifest.snapshot_id
    assert ir_to_json(r1.ir_document) == ir_to_json(r2.ir_document)
    assert validate_ir_document(r1.ir_document) == []
    assert ir_from_json(ir_to_json(r1.ir_document)).modules == r1.ir_document.modules

    assert r1.tier1_coverage.status == CoverageStatus.COMPLETE_COVERAGE
    assert r1.tier1_coverage.eligible_python_files == 3
    assert r1.tier1_coverage.read_ratio == pytest.approx(1.0)
    assert r1.tier2_coverage.status == CoverageStatus.COMPLETE_COVERAGE
    assert r1.tier2_coverage.fully_parsed_files == 3
    assert r1.tier2_coverage.full_parse_ratio == pytest.approx(1.0)

    after_files = sorted(
        (p.relative_to(fixture).as_posix(), p.read_bytes())
        for p in fixture.rglob("*")
        if p.is_file()
    )
    assert before_files == after_files


@pytest.mark.integration
def test_end_to_end_mixed_quality_repo_preserves_incomplete_accounting(tmp_path: Path) -> None:
    repo = tmp_path / "mixed"
    shutil.copytree(FIXTURES_DIR / "mixed_quality_repo", repo)
    # Add invalid UTF-8 and excluded venv dynamically to avoid raw binary encoding warnings in git
    (repo / "bad_encoding.py").write_bytes(b"\xff\xfe\x00\x00invalid")
    (repo / ".venv" / "lib").mkdir(parents=True)
    (repo / ".venv" / "lib" / "dep.py").write_text("x = 1\n", encoding="utf-8")

    res = run_foundation_pipeline(repo)
    assert validate_ir_document(res.ir_document) == []

    # 3 non-excluded Python files: good_module.py (full), broken_syntax.py (partial), bad_encoding.py (unsupported encoding)
    assert res.tier1_coverage.excluded_by_policy_files == 1
    assert res.tier1_coverage.unsupported_language_files == 1
    assert res.tier1_coverage.eligible_python_files == 3
    assert res.tier2_coverage.fully_parsed_files == 1
    assert res.tier2_coverage.partially_parsed_files == 1
    assert res.tier2_coverage.unsupported_encoding_files == 1
    assert res.tier2_coverage.full_parse_ratio == pytest.approx(1 / 3)
    assert res.tier2_coverage.status == CoverageStatus.INCOMPLETE_COVERAGE
    assert res.ir_document.completeness in {"PARTIAL", "INCOMPLETE"}
