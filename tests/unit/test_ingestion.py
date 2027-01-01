"""Unit tests for Component 1: Secure Repository Ingestion."""

from __future__ import annotations

from pathlib import Path

import pytest

from axiomtrace.core.diagnostics import DiagnosticCode
from axiomtrace.core.errors import IngestionError
from axiomtrace.core.limits import ResourceLimits
from axiomtrace.ingestion.repository import ingest_repository


@pytest.mark.unit
def test_rejects_nonexistent_and_file_roots(tmp_path: Path) -> None:
    with pytest.raises(IngestionError):
        ingest_repository(tmp_path / "does_not_exist")

    file_root = tmp_path / "not_a_dir.py"
    file_root.write_text("x = 1\n", encoding="utf-8")
    with pytest.raises(IngestionError):
        ingest_repository(file_root)


@pytest.mark.unit
def test_ingests_non_git_and_git_repositories_without_executing_hooks(tmp_path: Path) -> None:
    repo = tmp_path / "sample_repo"
    (repo / "pkg").mkdir(parents=True)
    (repo / "pkg" / "main.py").write_text(
        "def hello() -> str:\n    return 'ok'\n", encoding="utf-8"
    )

    res_non_git = ingest_repository(repo)
    assert not res_non_git.incomplete
    assert res_non_git.git_revision is None
    assert [e.relative_path for e in res_non_git.discovered_entries] == ["pkg/main.py"]

    # Simulate git repository metadata + malicious hook that must NEVER execute
    git_dir = repo / ".git"
    (git_dir / "refs" / "heads").mkdir(parents=True)
    (git_dir / "hooks").mkdir(parents=True)
    marker = tmp_path / "HOOK_EXECUTED.txt"
    (git_dir / "hooks" / "post-checkout").write_text(
        f"#!/bin/sh\ntouch '{marker}'\n", encoding="utf-8"
    )
    (git_dir / "config").write_text(
        "[core]\n\tfsmonitor = python -c \"open('pwn','w')\"\n", encoding="utf-8"
    )
    fake_sha = "a" * 40
    (git_dir / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
    (git_dir / "refs" / "heads" / "main").write_text(fake_sha + "\n", encoding="utf-8")

    res_git = ingest_repository(repo)
    assert res_git.git_revision == fake_sha
    assert not marker.exists()
    assert not (repo / "pwn").exists()


@pytest.mark.unit
def test_enforces_file_count_and_dir_depth_limits_as_incomplete(tmp_path: Path) -> None:
    repo = tmp_path / "bounded_repo"
    deep = repo / "a" / "b" / "c" / "d"
    deep.mkdir(parents=True)
    (repo / "top.py").write_text("x = 1\n", encoding="utf-8")
    (deep / "too_deep.py").write_text("y = 2\n", encoding="utf-8")

    res_depth = ingest_repository(repo, limits=ResourceLimits(max_dir_depth=2))
    assert res_depth.incomplete is True
    assert any(d.code == DiagnosticCode.RESOURCE_LIMIT_EXCEEDED for d in res_depth.diagnostics)
    paths = [e.relative_path for e in res_depth.discovered_entries]
    assert "top.py" in paths
    assert "a/b/c/d/too_deep.py" not in paths

    (repo / "second.py").write_text("z = 3\n", encoding="utf-8")
    res_count = ingest_repository(repo, limits=ResourceLimits(max_file_count=1))
    assert res_count.incomplete is True
    assert len(res_count.discovered_entries) == 1
    assert any(d.code == DiagnosticCode.RESOURCE_LIMIT_EXCEEDED for d in res_count.diagnostics)


@pytest.mark.unit
def test_stable_ordering_across_repeated_ingestions(tmp_path: Path) -> None:
    repo = tmp_path / "ordered_repo"
    repo.mkdir()
    for name in ["z.py", "a.py", "m/sub.py", "b.py"]:
        p = repo / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("pass\n", encoding="utf-8")

    r1 = ingest_repository(repo)
    r2 = ingest_repository(repo)
    assert [e.relative_path for e in r1.discovered_entries] == [
        "a.py",
        "b.py",
        "m/sub.py",
        "z.py",
    ]
    assert [e.relative_path for e in r1.discovered_entries] == [
        e.relative_path for e in r2.discovered_entries
    ]
    assert r1.snapshot_id == r2.snapshot_id
