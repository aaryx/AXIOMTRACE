"""Deterministic content-derived identifiers independent of host paths or clocks."""

from __future__ import annotations

import hashlib
from collections.abc import Iterable


def _sha256_hex(parts: Iterable[str]) -> str:
    h = hashlib.sha256()
    for part in parts:
        h.update(part.encode("utf-8"))
        h.update(b"\x00")
    return h.hexdigest()


def compute_file_id(relative_posix_path: str, content_sha256: str) -> str:
    """Compute stable file identifier from repo-relative POSIX path and content hash."""
    return f"file_{_sha256_hex(['file', relative_posix_path, content_sha256])[:24]}"


def compute_snapshot_id(
    file_digests: Iterable[tuple[str, str]],
    config_digest: str,
) -> str:
    """Compute deterministic snapshot identity independent of traversal order or timestamps."""
    ordered = sorted((path, digest) for path, digest in file_digests)
    parts = ["snapshot", config_digest]
    for path, digest in ordered:
        parts.append(path)
        parts.append(digest)
    return f"snap_{_sha256_hex(parts)[:24]}"


def compute_repo_id(repo_label: str, snapshot_id: str) -> str:
    """Compute deterministic repository identity for a snapshot."""
    return f"repo_{_sha256_hex(['repo', repo_label, snapshot_id])[:24]}"


def compute_ir_node_id(
    file_id: str,
    kind: str,
    start_byte: int,
    end_byte: int,
    ordinal: int,
) -> str:
    """Compute deterministic IR node identifier from provenance and pre-order ordinal."""
    return f"ir_{_sha256_hex(['ir', file_id, kind, str(start_byte), str(end_byte), str(ordinal)])[:24]}"


def compute_scope_id(
    file_id: str,
    kind: str,
    qualified_name: str,
    start_byte: int,
    end_byte: int,
) -> str:
    """Compute deterministic lexical scope identifier."""
    return f"scope_{_sha256_hex(['scope', file_id, kind, qualified_name, str(start_byte), str(end_byte)])[:24]}"


def compute_symbol_id(
    snapshot_id: str,
    file_id: str,
    qualified_name: str,
    kind: str,
    start_byte: int,
    end_byte: int,
) -> str:
    """Compute deterministic canonical symbol identifier."""
    return f"sym_{_sha256_hex(['sym', snapshot_id, file_id, qualified_name, kind, str(start_byte), str(end_byte)])[:24]}"


def compute_reference_id(
    snapshot_id: str,
    file_id: str,
    reference_kind: str,
    name: str,
    start_byte: int,
    end_byte: int,
) -> str:
    """Compute deterministic symbol reference identifier."""
    return f"ref_{_sha256_hex(['ref', snapshot_id, file_id, reference_kind, name, str(start_byte), str(end_byte)])[:24]}"
