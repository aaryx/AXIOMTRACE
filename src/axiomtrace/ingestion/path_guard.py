"""Path normalization, symlink/junction/reparse-point detection, and containment guards."""

from __future__ import annotations

import os
import re
import stat
import unicodedata
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from axiomtrace.core.errors import UnsafePathError
from axiomtrace.ingestion.policies import PathSecurityPolicy

_WINDOWS_RESERVED_NAMES = frozenset(
    {
        "CON",
        "PRN",
        "AUX",
        "NUL",
        *(f"COM{i}" for i in range(1, 10)),
        *(f"LPT{i}" for i in range(1, 10)),
    }
)
_DRIVE_OR_SCHEME_RE = re.compile(r"^[A-Za-z]:")


@dataclass(frozen=True)
class ValidatedPath:
    """Validated relative path inside a repository root."""

    normalized_posix: str
    resolved_path: Path


def is_reparse_or_link(path: Path) -> bool:
    """Detect symlinks, Windows directory junctions, and Windows reparse points."""
    try:
        if path.is_symlink():
            return True
        is_junc = getattr(path, "is_junction", None)
        if is_junc and is_junc():
            return True
        st = os.lstat(path)
        if stat.S_ISLNK(st.st_mode):
            return True
        file_attrs = getattr(st, "st_file_attributes", 0)
        reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x0400)
        return bool(file_attrs & reparse_flag)
    except OSError:
        # Broken link or inaccessible stat -> treat conservatively as unsafe if exists as link
        return path.is_symlink()


def _check_raw_path_safety(raw_path: str, policy: PathSecurityPolicy) -> str:
    if not raw_path or raw_path.strip() == "":
        raise UnsafePathError("Empty path is not permitted")
    if policy.reject_control_characters and any(ord(ch) < 32 for ch in raw_path):
        raise UnsafePathError("Control character or NUL byte in path")
    if raw_path.startswith(("\\\\", "//")):
        raise UnsafePathError(f"UNC or extended-length path rejected: {raw_path!r}")
    if _DRIVE_OR_SCHEME_RE.match(raw_path):
        raise UnsafePathError(f"Drive-qualified path rejected: {raw_path!r}")
    if raw_path.startswith(("/", "\\")):
        raise UnsafePathError(f"Absolute path rejected: {raw_path!r}")

    unified = raw_path.replace("\\", "/")
    normalized = unicodedata.normalize(policy.unicode_normalization_form, unified)
    parts = [p for p in normalized.split("/") if p != ""]
    if not parts:
        raise UnsafePathError(f"Path resolves to empty segment list: {raw_path!r}")

    for seg in parts:
        if seg in {".", ".."}:
            raise UnsafePathError(f"Relative traversal segment {seg!r} rejected in {raw_path!r}")
        if policy.reject_alternate_data_streams and ":" in seg:
            raise UnsafePathError(f"Alternate data stream or colon rejected in {raw_path!r}")
        if policy.reject_windows_reserved_names:
            stem = seg.split(".", 1)[0].upper()
            if stem in _WINDOWS_RESERVED_NAMES:
                raise UnsafePathError(f"Windows reserved device name rejected: {seg!r}")

    return PurePosixPath(*parts).as_posix()


def validate_relative_path(
    repo_root: Path,
    candidate: str | Path,
    policy: PathSecurityPolicy | None = None,
) -> ValidatedPath:
    """Validate that candidate stays strictly inside repo_root and violates no path rule."""
    pol = policy or PathSecurityPolicy()
    raw = str(candidate)
    norm_posix = _check_raw_path_safety(raw, pol)

    root_resolved = repo_root.resolve()
    target = root_resolved.joinpath(*norm_posix.split("/"))

    # Walk ancestor segments to ensure no intermediate symlink/junction exists
    curr = root_resolved
    for seg in norm_posix.split("/"):
        curr = curr / seg
        if (
            (curr.exists() or curr.is_symlink())
            and is_reparse_or_link(curr)
            and not (pol.follow_symlinks and pol.follow_junctions)
        ):
            raise UnsafePathError(f"Symlink/junction/reparse point rejected: {curr}")

    resolved = target.resolve()
    if not resolved.is_relative_to(root_resolved):
        raise UnsafePathError(f"Path escapes repository root {root_resolved}: {candidate!r}")

    return ValidatedPath(normalized_posix=norm_posix, resolved_path=resolved)


def detect_case_collisions(relative_paths: list[str]) -> list[tuple[str, ...]]:
    """Return groups of distinct paths that collide under case-insensitive comparison."""
    buckets: dict[str, list[str]] = {}
    for rel in relative_paths:
        buckets.setdefault(rel.casefold(), []).append(rel)
    return [tuple(sorted(group)) for group in buckets.values() if len(group) > 1]
