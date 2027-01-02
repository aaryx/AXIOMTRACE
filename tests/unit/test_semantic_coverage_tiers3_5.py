"""Unit and property tests for M03.5 Semantic Coverage Tiers 3-5."""

from __future__ import annotations

from pathlib import Path

import pytest

from axiomtrace.coverage.graph_symbol_coverage import (
    compute_tier3_symbol_coverage,
    compute_tier4_graph_coverage,
    compute_tier5_workflow_coverage,
)
from axiomtrace.coverage.models import CoverageStatus
from axiomtrace.pipeline import run_foundation_pipeline, run_graph_pipeline

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures"


@pytest.mark.unit
def test_tier3_tier4_denominators_keep_ambiguous_dynamic_and_unresolved(tmp_path: Path) -> None:
    (tmp_path / "app.py").write_text(
        "import json\n"
        "from missing_pkg import helper\n"
        "class A:\n"
        "    def act(self):\n"
        "        return 1\n"
        "class B:\n"
        "    def act(self):\n"
        "        return 2\n"
        "def ok():\n"
        "    return 42\n"
        "def run(unknown):\n"
        "    a = ok()\n"
        "    b = unknown.act()\n"
        "    c = getattr(unknown, 'act')()\n"
        "    d = missing_call()\n"
        "    e = json.loads('{}')\n"
        "    return (a, b, c, d, e, ghost_name)\n",
        encoding="utf-8",
    )

    result = run_graph_pipeline(tmp_path)
    t1 = result.tier1_coverage
    t2 = result.tier2_coverage
    t3 = result.tier3_coverage
    t4 = result.tier4_coverage
    t5 = result.tier5_coverage

    assert t1.status == CoverageStatus.COMPLETE_COVERAGE
    assert t2.status == CoverageStatus.COMPLETE_COVERAGE

    # Tier 3: ambiguous/dynamic/unresolved/unsupported refs MUST stay in denominator
    assert t3.discovered_declarations == t3.indexed_declarations
    assert t3.unresolved_references >= 1  # `ghost_name`, `missing_call`, or `missing_pkg`
    assert t3.dynamic_references >= 1  # `getattr`
    assert t3.external_references >= 1  # `json`
    expected_denom = (
        t3.resolved_references
        + t3.ambiguous_references
        + t3.dynamic_references
        + t3.unresolved_references
        + t3.unsupported_references
    )
    assert t3.eligible_references == expected_denom
    assert t3.status == CoverageStatus.INCOMPLETE_COVERAGE
    assert t3.resolution_ratio is not None
    assert 0.0 <= t3.resolution_ratio < 1.0

    # Tier 4: resolved vs candidate/dynamic/unresolved call sites, external tracked separately
    assert t4.eligible_call_sites == (
        t4.resolved_call_sites
        + t4.candidate_call_sites
        + t4.dynamic_call_sites
        + t4.unresolved_call_sites
    )
    assert t4.resolved_call_sites >= 1  # `ok()`
    assert t4.candidate_call_sites >= 1  # `unknown.act()`
    assert t4.dynamic_call_sites >= 1  # `getattr(...)`
    assert t4.unresolved_call_sites >= 1  # `missing_call()`
    assert t4.external_call_sites >= 1  # `json.loads()`
    assert t4.candidate_relationships >= 2  # A.act & B.act
    assert t4.unresolved_graph_obligations >= 3
    assert t4.status == CoverageStatus.INCOMPLETE_COVERAGE
    assert t4.resolved_edge_ratio is not None
    assert 0.0 < t4.resolved_edge_ratio < 1.0

    # Tier 5: implemented in Mission 04; plain non-FastAPI repo reports EMPTY_DENOMINATOR
    assert t5.implemented is True
    assert t5.status == CoverageStatus.EMPTY_DENOMINATOR


@pytest.mark.unit
def test_zero_denominator_and_uncertain_upstream_guards_never_report_100_percent(
    tmp_path: Path,
) -> None:
    (tmp_path / "empty.py").write_text("", encoding="utf-8")
    result = run_graph_pipeline(tmp_path)

    assert result.tier3_coverage.eligible_references == 0
    assert result.tier3_coverage.resolution_ratio is None
    assert result.tier3_coverage.status == CoverageStatus.EMPTY_DENOMINATOR

    assert result.tier4_coverage.eligible_call_sites == 0
    assert result.tier4_coverage.resolved_edge_ratio is None
    assert result.tier4_coverage.status == CoverageStatus.EMPTY_DENOMINATOR

    # Preserve Tier 1-2 untouched on foundation pipeline
    f_res = run_foundation_pipeline(FIXTURES_DIR / "valid_commerce_app")
    assert f_res.tier1_coverage.status == CoverageStatus.COMPLETE_COVERAGE
    assert f_res.tier2_coverage.status == CoverageStatus.COMPLETE_COVERAGE

    # Upstream uncertainty propagates even when empty
    t3_unc = compute_tier3_symbol_coverage(
        result.symbol_table, result.import_result, discovery_incomplete=True
    )
    t4_unc = compute_tier4_graph_coverage(
        result.call_result, result.program_graph, discovery_incomplete=True
    )
    t5 = compute_tier5_workflow_coverage()
    assert t3_unc.status == CoverageStatus.DENOMINATOR_UNCERTAIN
    assert t4_unc.status == CoverageStatus.DENOMINATOR_UNCERTAIN
    assert t5.status == CoverageStatus.NOT_IMPLEMENTED


@pytest.mark.unit
def test_complete_tiers3_4_and_uncertain_nonempty_denominator(tmp_path: Path) -> None:
    (tmp_path / "clean.py").write_text(
        "def helper(x):\n    return x + 1\ndef entry(v):\n    return helper(v)\n",
        encoding="utf-8",
    )
    res = run_graph_pipeline(tmp_path)
    assert res.tier3_coverage.status == CoverageStatus.COMPLETE_COVERAGE
    assert res.tier3_coverage.resolution_ratio == pytest.approx(1.0)
    assert res.tier4_coverage.status == CoverageStatus.COMPLETE_COVERAGE
    assert res.tier4_coverage.resolved_edge_ratio == pytest.approx(1.0)

    # Even 100% resolved with incomplete discovery stays DENOMINATOR_UNCERTAIN
    t3_unc = compute_tier3_symbol_coverage(
        res.symbol_table, res.import_result, discovery_incomplete=True
    )
    t4_unc = compute_tier4_graph_coverage(
        res.call_result, res.program_graph, discovery_incomplete=True
    )
    assert t3_unc.status == CoverageStatus.DENOMINATOR_UNCERTAIN
    assert t4_unc.status == CoverageStatus.DENOMINATOR_UNCERTAIN
