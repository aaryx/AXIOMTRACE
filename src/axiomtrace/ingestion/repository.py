"""Repository root validation, read-only Git metadata extraction, and bounded traversal."""

from __future__ import annotations

import hashlib
import os
import re
import time
from collections import deque
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from axiomtrace.core.diagnostics import Diagnostic, DiagnosticCode, DiagnosticSeverity
from axiomtrace.core.errors import IngestionError, UnsafePathError
from axiomtrace.core.identifiers import compute_repo_id, compute_snapshot_id
from axiomtrace.core.limits import ResourceLimits
from axiomtrace.ingestion.filesystem import safe_read_bounded_bytes
from axiomtrace.ingestion.path_guard import (
    detect_case_collisions,
    is_reparse_or_link,
    validate_relative_path,
)
from axiomtrace.ingestion.policies import PathSecurityPolicy

_HEX_SHA_RE = re.compile(r"^[0-9a-fA-F]{40,64}$")
_SAFE_REF_RE = re.compile(r"^refs/[A-Za-z0-9_./-]+$")


class IngestedFileRecord(BaseModel):
    """Metadata and bounded content record for a single ingested repository entry."""

    model_config = ConfigDict(frozen=True)

    relative_path: str
    size: int = Field(ge=0)
    sha256: str | None = None
    status: str  # ELIGIBLE_DISCOVERED | OVERSIZED | UNREADABLE | UNSAFE_PATH | CHANGED_DURING_ANALYSIS | RESOURCE_LIMIT_BLOCKED
    content: bytes | None = Field(default=None, repr=False, exclude=True)


class RepoIngestionResult(BaseModel):
    """Immutable snapshot produced by Component 1 Repository Ingestion."""

    model_config = ConfigDict(frozen=True)

    repo_id: str
    snapshot_id: str
    repo_label: str
    resolved_root: str
    is_git_repo: bool
    git_revision: str | None = None
    incomplete: bool = False
    incomplete_reasons: tuple[str, ...] = ()
    discovered_entries: tuple[IngestedFileRecord, ...] = ()
    diagnostics: tuple[Diagnostic, ...] = ()


def _read_git_revision_safely(repo_root: Path, limits: ResourceLimits) -> str | None:
    """Inspect .git/HEAD and loose ref files in pure Python without executing git or hooks."""
    git_dir = repo_root / ".git"
    if not git_dir.exists() or is_reparse_or_link(git_dir):
        return None
    if not git_dir.is_dir():
        # Worktree .git file pointer is not followed in untrusted MVP mode
        return None

    head_path = git_dir / "HEAD"
    if not head_path.exists() or is_reparse_or_link(head_path):
        return None
    head_read = safe_read_bounded_bytes(head_path, max_bytes=4096)
    if head_read.status != "OK":
        return None
    head_text = head_read.data.decode("utf-8", errors="replace").strip()
    if _HEX_SHA_RE.match(head_text):
        return head_text.lower()

    if head_text.startswith("ref:"):
        ref_rel = head_text[4:].strip()
        if not _SAFE_REF_RE.match(ref_rel) or ".." in ref_rel:
            return None
        try:
            ref_path = (git_dir / ref_rel).resolve()
            if not ref_path.is_relative_to(git_dir.resolve()):
                return None
            if ref_path.exists() and not is_reparse_or_link(ref_path):
                ref_read = safe_read_bounded_bytes(ref_path, max_bytes=512)
                if ref_read.status == "OK":
                    sha = ref_read.data.decode("utf-8", errors="replace").strip()
                    if _HEX_SHA_RE.match(sha):
                        return sha.lower()
        except OSError:
            return None
    return None


def ingest_repository(
    root_path: str | Path,
    limits: ResourceLimits | None = None,
    policy: PathSecurityPolicy | None = None,
) -> RepoIngestionResult:
    """Ingest a local directory safely in read-only mode without executing repository code."""
    lim = limits or ResourceLimits()
    pol = policy or PathSecurityPolicy()

    raw_root = Path(root_path)
    if not raw_root.exists():
        raise IngestionError(f"Repository root does not exist: {root_path}")
    if is_reparse_or_link(raw_root) and not (pol.follow_symlinks and pol.follow_junctions):
        raise IngestionError(f"Repository root cannot be a symlink or junction: {root_path}")
    if not raw_root.is_dir():
        raise IngestionError(f"Repository root is not a directory: {root_path}")

    resolved_root = raw_root.resolve()
    repo_label = resolved_root.name or "repository"
    is_git_repo = (resolved_root / ".git").exists()
    git_revision = _read_git_revision_safely(resolved_root, lim) if is_git_repo else None

    diagnostics: list[Diagnostic] = []
    incomplete_reasons: list[str] = []
    entries: list[IngestedFileRecord] = []
    seen_dirs: set[tuple[int, int]] = set()

    def _add_diag(diag: Diagnostic) -> None:
        if len(diagnostics) < lim.max_diagnostics:
            diagnostics.append(diag)

    def _mark_incomplete(reason: str) -> None:
        if reason not in incomplete_reasons:
            incomplete_reasons.append(reason)

    start_time = time.monotonic()
    total_bytes = 0
    file_count = 0

    # Breadth-first bounded directory traversal (no unbounded recursion)
    queue: deque[tuple[Path, str, int]] = deque([(resolved_root, "", 0)])
    while queue:
        if (
            lim.deadline_seconds is not None
            and (time.monotonic() - start_time) > lim.deadline_seconds
        ):
            _mark_incomplete("deadline_exceeded")
            _add_diag(
                Diagnostic(
                    code=DiagnosticCode.DEADLINE_EXCEEDED,
                    severity=DiagnosticSeverity.ERROR,
                    message=f"Ingestion exceeded deadline of {lim.deadline_seconds}s",
                )
            )
            break

        curr_dir, curr_rel, depth = queue.popleft()
        try:
            st_dir = os.lstat(curr_dir)
            if st_dir.st_ino:
                key = (st_dir.st_dev, st_dir.st_ino)
                if key in seen_dirs:
                    continue
                seen_dirs.add(key)
            dir_children = sorted(os.scandir(curr_dir), key=lambda e: e.name)
        except OSError as exc:
            _mark_incomplete("unreadable_directory")
            _add_diag(
                Diagnostic(
                    code=DiagnosticCode.UNREADABLE_FILE,
                    severity=DiagnosticSeverity.ERROR,
                    relative_path=curr_rel or ".",
                    message=f"Cannot scan directory: {exc}",
                )
            )
            continue

        for entry in dir_children:
            if entry.name == ".git" and pol.skip_internal_git_dir and depth == 0:
                continue

            rel_candidate = f"{curr_rel}/{entry.name}" if curr_rel else entry.name
            entry_path = Path(entry.path)

            if is_reparse_or_link(entry_path) and not (
                pol.follow_symlinks and pol.follow_junctions
            ):
                _add_diag(
                    Diagnostic(
                        code=DiagnosticCode.UNSAFE_SYMLINK_OR_JUNCTION,
                        severity=DiagnosticSeverity.WARNING,
                        relative_path=rel_candidate,
                        message="Skipped symlink, junction, or reparse point",
                    )
                )
                entries.append(
                    IngestedFileRecord(
                        relative_path=rel_candidate,
                        size=0,
                        status="UNSAFE_PATH",
                    )
                )
                continue

            try:
                validated = validate_relative_path(resolved_root, rel_candidate, pol)
            except UnsafePathError as exc:
                _add_diag(
                    Diagnostic(
                        code=DiagnosticCode.UNSAFE_PATH,
                        severity=DiagnosticSeverity.ERROR,
                        relative_path=rel_candidate,
                        message=str(exc),
                    )
                )
                entries.append(
                    IngestedFileRecord(
                        relative_path=rel_candidate,
                        size=0,
                        status="UNSAFE_PATH",
                    )
                )
                continue

            try:
                is_dir = entry.is_dir(follow_symlinks=False)
                is_file = entry.is_file(follow_symlinks=False)
            except OSError as exc:
                _add_diag(
                    Diagnostic(
                        code=DiagnosticCode.UNREADABLE_FILE,
                        severity=DiagnosticSeverity.ERROR,
                        relative_path=validated.normalized_posix,
                        message=f"Cannot stat entry: {exc}",
                    )
                )
                entries.append(
                    IngestedFileRecord(
                        relative_path=validated.normalized_posix,
                        size=0,
                        status="UNREADABLE",
                    )
                )
                continue

            if is_dir:
                next_depth = depth + 1
                if next_depth > lim.max_dir_depth:
                    _mark_incomplete("max_dir_depth_exceeded")
                    _add_diag(
                        Diagnostic(
                            code=DiagnosticCode.RESOURCE_LIMIT_EXCEEDED,
                            severity=DiagnosticSeverity.WARNING,
                            relative_path=validated.normalized_posix,
                            message=f"Directory depth {next_depth} exceeds max_dir_depth={lim.max_dir_depth}",
                        )
                    )
                    continue
                queue.append((validated.resolved_path, validated.normalized_posix, next_depth))
                continue

            if not is_file:
                continue

            if file_count >= lim.max_file_count:
                _mark_incomplete("max_file_count_exceeded")
                _add_diag(
                    Diagnostic(
                        code=DiagnosticCode.RESOURCE_LIMIT_EXCEEDED,
                        severity=DiagnosticSeverity.WARNING,
                        relative_path=validated.normalized_posix,
                        message=f"File count reached max_file_count={lim.max_file_count}",
                    )
                )
                queue.clear()
                break

            try:
                st_before = os.lstat(validated.resolved_path)
            except OSError as exc:
                entries.append(
                    IngestedFileRecord(
                        relative_path=validated.normalized_posix,
                        size=0,
                        status="UNREADABLE",
                    )
                )
                _add_diag(
                    Diagnostic(
                        code=DiagnosticCode.UNREADABLE_FILE,
                        severity=DiagnosticSeverity.ERROR,
                        relative_path=validated.normalized_posix,
                        message=f"Failed pre-open stat: {exc}",
                    )
                )
                continue

            if total_bytes + st_before.st_size > lim.max_total_bytes:
                _mark_incomplete("max_total_bytes_exceeded")
                _add_diag(
                    Diagnostic(
                        code=DiagnosticCode.RESOURCE_LIMIT_EXCEEDED,
                        severity=DiagnosticSeverity.WARNING,
                        relative_path=validated.normalized_posix,
                        message=f"Adding file ({st_before.st_size}B) exceeds max_total_bytes={lim.max_total_bytes}",
                    )
                )
                entries.append(
                    IngestedFileRecord(
                        relative_path=validated.normalized_posix,
                        size=st_before.st_size,
                        status="RESOURCE_LIMIT_BLOCKED",
                    )
                )
                continue

            outcome = safe_read_bounded_bytes(
                validated.resolved_path,
                max_bytes=lim.max_file_bytes,
                expected_stat=st_before,
            )
            file_count += 1

            if outcome.status == "OK":
                total_bytes += outcome.size
                digest = hashlib.sha256(outcome.data).hexdigest()
                entries.append(
                    IngestedFileRecord(
                        relative_path=validated.normalized_posix,
                        size=outcome.size,
                        sha256=digest,
                        status="ELIGIBLE_DISCOVERED",
                        content=outcome.data,
                    )
                )
            elif outcome.status == "OVERSIZED":
                _mark_incomplete("oversized_file_encountered")
                _add_diag(
                    Diagnostic(
                        code=DiagnosticCode.OVERSIZED_FILE,
                        severity=DiagnosticSeverity.WARNING,
                        relative_path=validated.normalized_posix,
                        message=outcome.error_detail or "File exceeds max_file_bytes",
                    )
                )
                entries.append(
                    IngestedFileRecord(
                        relative_path=validated.normalized_posix,
                        size=outcome.size,
                        status="OVERSIZED",
                    )
                )
            elif outcome.status == "CHANGED_DURING_ANALYSIS":
                _mark_incomplete("file_changed_during_analysis")
                _add_diag(
                    Diagnostic(
                        code=DiagnosticCode.CHANGED_DURING_ANALYSIS,
                        severity=DiagnosticSeverity.ERROR,
                        relative_path=validated.normalized_posix,
                        message=outcome.error_detail or "File changed during ingestion",
                    )
                )
                entries.append(
                    IngestedFileRecord(
                        relative_path=validated.normalized_posix,
                        size=outcome.size,
                        status="CHANGED_DURING_ANALYSIS",
                    )
                )
            else:
                _add_diag(
                    Diagnostic(
                        code=DiagnosticCode.UNREADABLE_FILE,
                        severity=DiagnosticSeverity.ERROR,
                        relative_path=validated.normalized_posix,
                        message=outcome.error_detail or "Unreadable file",
                    )
                )
                entries.append(
                    IngestedFileRecord(
                        relative_path=validated.normalized_posix,
                        size=outcome.size,
                        status="UNREADABLE",
                    )
                )

    entries.sort(key=lambda r: r.relative_path)
    for group in detect_case_collisions([e.relative_path for e in entries]):
        _add_diag(
            Diagnostic(
                code=DiagnosticCode.CASE_COLLISION,
                severity=DiagnosticSeverity.WARNING,
                relative_path=group[0],
                message=f"Case-insensitive path collision among: {', '.join(group)}",
            )
        )

    cfg_digest = hashlib.sha256(lim.model_dump_json().encode("utf-8")).hexdigest()
    snapshot_id = compute_snapshot_id(
        [(e.relative_path, e.sha256 or e.status) for e in entries],
        cfg_digest,
    )
    repo_id = compute_repo_id(repo_label, snapshot_id)

    return RepoIngestionResult(
        repo_id=repo_id,
        snapshot_id=snapshot_id,
        repo_label=repo_label,
        resolved_root=str(resolved_root),
        is_git_repo=is_git_repo,
        git_revision=git_revision,
        incomplete=bool(incomplete_reasons),
        incomplete_reasons=tuple(incomplete_reasons),
        discovered_entries=tuple(entries),
        diagnostics=tuple(diagnostics),
    )
