"""Unit tests for AXIOMTRACE core identifiers, limits, and diagnostics."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from axiomtrace.core.diagnostics import Diagnostic, DiagnosticCode, DiagnosticSeverity
from axiomtrace.core.identifiers import (
    compute_file_id,
    compute_ir_node_id,
    compute_repo_id,
    compute_snapshot_id,
)
from axiomtrace.core.limits import ResourceLimits


@pytest.mark.unit
def test_resource_limits_defaults_and_validation() -> None:
    limits = ResourceLimits()
    assert limits.max_file_bytes > 0
    assert limits.max_total_bytes >= limits.max_file_bytes
    assert limits.max_file_count > 0
    assert limits.max_dir_depth > 0
    assert limits.max_parse_bytes > 0
    assert limits.max_diagnostics > 0
    assert limits.max_ir_nodes > 0

    with pytest.raises(ValidationError):
        ResourceLimits(max_file_bytes=0)

    with pytest.raises(ValidationError):
        ResourceLimits(max_dir_depth=-1)

    with pytest.raises(ValidationError):
        ResourceLimits(max_total_bytes=100, max_file_bytes=1024)

    with pytest.raises(ValidationError):
        ResourceLimits(deadline_seconds=0.0)


@pytest.mark.unit
def test_deterministic_identifiers_independent_of_machine_paths() -> None:
    fid1 = compute_file_id("app/routes.py", "abc123")
    fid2 = compute_file_id("app/routes.py", "abc123")
    fid3 = compute_file_id("app/other.py", "abc123")
    assert fid1 == fid2
    assert fid1 != fid3

    nid1 = compute_ir_node_id(fid1, "FUNCTION", 10, 42, 0)
    nid2 = compute_ir_node_id(fid1, "FUNCTION", 10, 42, 0)
    nid3 = compute_ir_node_id(fid1, "FUNCTION", 10, 42, 1)
    assert nid1 == nid2
    assert nid1 != nid3

    snap1 = compute_snapshot_id([("b.py", "222"), ("a.py", "111")], "cfg1")
    snap2 = compute_snapshot_id([("a.py", "111"), ("b.py", "222")], "cfg1")
    assert snap1 == snap2
    assert compute_repo_id("my-service", snap1) == compute_repo_id("my-service", snap2)


@pytest.mark.unit
def test_diagnostic_structure() -> None:
    diag = Diagnostic(
        code=DiagnosticCode.UNSAFE_PATH,
        severity=DiagnosticSeverity.ERROR,
        message="Rejected path escaping repository root",
        relative_path="../secret.py",
    )
    assert diag.code == DiagnosticCode.UNSAFE_PATH
    assert diag.severity == DiagnosticSeverity.ERROR
    assert diag.relative_path == "../secret.py"
