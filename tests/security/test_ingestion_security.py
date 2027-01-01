"""Security and adversarial boundary tests for repository ingestion."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest

from axiomtrace.core.diagnostics import DiagnosticCode
from axiomtrace.core.errors import UnsafePathError
from axiomtrace.core.limits import ResourceLimits
from axiomtrace.ingestion.filesystem import safe_read_bounded_bytes
from axiomtrace.ingestion.path_guard import (
    detect_case_collisions,
    validate_relative_path,
)
from axiomtrace.ingestion.repository import ingest_repository


@pytest.mark.security
@pytest.mark.parametrize(
    "bad_path",
    [
        "../secret.py",
        "sub/../../escape.py",
        "/etc/passwd",
        "C:\\Windows\\System32\\cmd.exe",
        "D:drive_relative.py",
        "\\\\evilserver\\share\\payload.py",
        "\\\\?\\C:\\temp\\ext.py",
        "src/app.py:hidden_ads",
        "CON.py",
        "nested/NUL",
        "nested/COM1.txt",
        "bad\x00name.py",
    ],
)
def test_path_guard_rejects_unsafe_paths(tmp_path: Path, bad_path: str) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    with pytest.raises(UnsafePathError):
        validate_relative_path(repo, bad_path)


@pytest.mark.security
def test_case_collision_and_unicode_normalization(tmp_path: Path) -> None:
    collisions = detect_case_collisions(["pkg/Auth.py", "pkg/auth.py", "pkg/other.py"])
    assert len(collisions) == 1
    assert set(collisions[0]) == {"pkg/Auth.py", "pkg/auth.py"}

    repo = tmp_path / "repo"
    repo.mkdir()
    # Decomposed vs composed Unicode should normalize consistently
    decomposed = "cafe\u0301.py"
    res = validate_relative_path(repo, decomposed)
    assert res.normalized_posix == "caf\u00e9.py"


@pytest.mark.security
def test_symlink_and_windows_junction_escapes_rejected(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.py").write_text("SECRET = 'top'\n", encoding="utf-8")
    (repo / "legit.py").write_text("x = 1\n", encoding="utf-8")

    # Symlink file / dir or Windows junction escape
    link_dir = repo / "linked_out"
    created_link = False
    try:
        os.symlink(outside, link_dir, target_is_directory=True)
        created_link = True
    except OSError:
        if os.name == "nt":
            proc = subprocess.run(
                ["cmd", "/c", "mklink", "/J", str(link_dir), str(outside)],
                capture_output=True,
                text=True,
                check=False,
            )
            created_link = proc.returncode == 0

    if not created_link:
        pytest.skip("Platform privilege prevented creating symlink or junction")

    res = ingest_repository(repo)
    assert [
        e.relative_path for e in res.discovered_entries if e.status == "ELIGIBLE_DISCOVERED"
    ] == ["legit.py"]
    assert any(d.code == DiagnosticCode.UNSAFE_SYMLINK_OR_JUNCTION for d in res.diagnostics)


@pytest.mark.security
def test_broken_symlink_and_symlink_loop_if_supported(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    broken = repo / "broken.py"
    loop_a = repo / "loop_a"
    loop_b = repo / "loop_b"
    try:
        os.symlink(tmp_path / "missing_target.py", broken)
        loop_a.mkdir()
        os.symlink(loop_a, loop_a / "self_loop", target_is_directory=True)
        os.symlink(loop_b, loop_a / "to_b", target_is_directory=True)
    except OSError:
        pytest.skip("Symbolic link creation requires elevated/Developer privileges on Windows")

    res = ingest_repository(repo)
    assert any(d.code == DiagnosticCode.UNSAFE_SYMLINK_OR_JUNCTION for d in res.diagnostics)


@pytest.mark.security
def test_oversized_file_not_loaded_into_memory(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    big = repo / "huge.py"
    big.write_bytes(b"a = 1\n" * 500)  # 3000 bytes

    limits = ResourceLimits(max_file_bytes=256, max_total_bytes=10000)
    res = ingest_repository(repo, limits=limits)
    assert res.incomplete is True
    assert any(d.code == DiagnosticCode.OVERSIZED_FILE for d in res.diagnostics)
    assert any(e.status == "OVERSIZED" for e in res.discovered_entries)


@pytest.mark.security
def test_file_changed_during_analysis_detected(tmp_path: Path) -> None:
    target = tmp_path / "mutable.py"
    target.write_bytes(b"x = 1\n")
    st_before = target.lstat()

    # Simulate concurrent file replacement changing size between stat and open/fstat
    class FakeStat:
        st_mode = st_before.st_mode
        st_size = st_before.st_size + 100
        st_ino = st_before.st_ino
        st_mtime_ns = st_before.st_mtime_ns

    with patch("axiomtrace.ingestion.filesystem.os.fstat", return_value=FakeStat()):
        outcome = safe_read_bounded_bytes(target, max_bytes=1024, expected_stat=st_before)
    assert outcome.status == "CHANGED_DURING_ANALYSIS"


@pytest.mark.security
def test_target_side_effect_code_is_never_executed(tmp_path: Path) -> None:
    repo = tmp_path / "hostile_repo"
    repo.mkdir()
    marker = tmp_path / "PWNED.txt"
    (repo / "evil.py").write_text(
        f"import pathlib\npathlib.Path({str(marker)!r}).write_text('pwned')\nraise SystemExit(99)\n",
        encoding="utf-8",
    )
    res = ingest_repository(repo)
    assert not marker.exists()
    assert len(res.discovered_entries) == 1
    res = ingest_repository(repo)
    assert not marker.exists()
    assert len(res.discovered_entries) == 1


@pytest.mark.security
def test_permission_denied_file_produces_unreadable_diagnostic(tmp_path: Path) -> None:
    repo = tmp_path / "perm_repo"
    repo.mkdir()
    locked = repo / "secret.py"
    locked.write_text("x = 1\n", encoding="utf-8")

    with patch("axiomtrace.ingestion.filesystem.os.open", side_effect=PermissionError("denied")):
        res = ingest_repository(repo)
    assert any(d.code == DiagnosticCode.UNREADABLE_FILE for d in res.diagnostics)
    assert any(e.status == "UNREADABLE" for e in res.discovered_entries)


@pytest.mark.security
def test_symlink_loop_inode_cycle_guard(tmp_path: Path) -> None:
    repo = tmp_path / "loop_repo"
    sub = repo / "sub"
    sub.mkdir(parents=True)
    (repo / "ok.py").write_text("x = 1\n", encoding="utf-8")

    orig_lstat = os.lstat

    def fake_lstat_both(path: Path | str, *args: object, **kwargs: object) -> os.stat_result:
        st = orig_lstat(path)
        if Path(path) in {repo, sub}:

            class PinInode:
                st_mode = st.st_mode
                st_dev = 1
                st_ino = 999
                st_size = st.st_size
                st_mtime_ns = st.st_mtime_ns
                st_file_attributes = getattr(st, "st_file_attributes", 0)
                st_reparse_tag = getattr(st, "st_reparse_tag", 0)

            return PinInode()  # type: ignore[return-value]
        return st

    with patch("axiomtrace.ingestion.repository.os.lstat", side_effect=fake_lstat_both):
        res = ingest_repository(repo)
    assert [e.relative_path for e in res.discovered_entries] == ["ok.py"]
