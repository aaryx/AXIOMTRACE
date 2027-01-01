"""Source inventory classification, encoding detection, and language mapping."""

from __future__ import annotations

import hashlib
from pathlib import PurePosixPath

from axiomtrace.core.identifiers import compute_file_id, compute_repo_id, compute_snapshot_id
from axiomtrace.ingestion.repository import RepoIngestionResult
from axiomtrace.inventory.exclusions import ExclusionPolicy
from axiomtrace.inventory.models import (
    EncodingStatus,
    FileStatus,
    InventoryEntry,
    LineEndingStyle,
    SourceInventoryManifest,
)

_PYTHON_SUFFIXES = frozenset({".py", ".pyi"})

_INGEST_STATUS_MAP: dict[str, FileStatus] = {
    "OVERSIZED": FileStatus.OVERSIZED,
    "UNREADABLE": FileStatus.UNREADABLE,
    "UNSAFE_PATH": FileStatus.UNSAFE_PATH,
    "CHANGED_DURING_ANALYSIS": FileStatus.CHANGED_DURING_ANALYSIS,
    "RESOURCE_LIMIT_BLOCKED": FileStatus.RESOURCE_LIMIT_BLOCKED,
}


def _detect_language(relative_posix_path: str) -> str:
    suffix = PurePosixPath(relative_posix_path).suffix.lower()
    if suffix in _PYTHON_SUFFIXES:
        return "python"
    return "unknown"


def _inspect_encoding_and_newlines(raw: bytes | None) -> tuple[EncodingStatus, LineEndingStyle]:
    if raw is None:
        return EncodingStatus.NOT_READ, LineEndingStyle.NONE
    if b"\x00" in raw:
        return EncodingStatus.BINARY_OR_NULL_BYTES, LineEndingStyle.NONE

    has_bom = raw.startswith(b"\xef\xbb\xbf")
    payload = raw[3:] if has_bom else raw
    try:
        payload.decode("utf-8")
    except UnicodeDecodeError:
        return EncodingStatus.UNSUPPORTED_ENCODING, LineEndingStyle.NONE

    crlf_count = payload.count(b"\r\n")
    lf_only_count = payload.count(b"\n") - crlf_count
    if crlf_count > 0 and lf_only_count > 0:
        newlines = LineEndingStyle.MIXED
    elif crlf_count > 0:
        newlines = LineEndingStyle.CRLF
    elif lf_only_count > 0:
        newlines = LineEndingStyle.LF
    else:
        newlines = LineEndingStyle.NONE

    enc = EncodingStatus.UTF8_BOM if has_bom else EncodingStatus.UTF8
    return enc, newlines


def build_source_inventory(
    ingestion: RepoIngestionResult,
    policy: ExclusionPolicy | None = None,
) -> SourceInventoryManifest:
    """Classify ingested repository records into a deterministic SourceInventoryManifest."""
    pol = policy or ExclusionPolicy()
    entries: list[InventoryEntry] = []

    for rec in sorted(ingestion.discovered_entries, key=lambda r: r.relative_path):
        file_digest_token = rec.sha256 or rec.status
        fid = compute_file_id(rec.relative_path, file_digest_token)
        lang = _detect_language(rec.relative_path)

        exclusion_reason = pol.match_exclusion(rec.relative_path)
        if exclusion_reason is not None and rec.status != "UNSAFE_PATH":
            entries.append(
                InventoryEntry(
                    file_id=fid,
                    relative_path=rec.relative_path,
                    detected_language=lang,
                    size=rec.size,
                    sha256=rec.sha256,
                    read_ok=rec.status == "ELIGIBLE_DISCOVERED",
                    encoding_status=EncodingStatus.NOT_READ
                    if rec.content is None
                    else EncodingStatus.UTF8,
                    line_ending=LineEndingStyle.NONE,
                    status=FileStatus.EXCLUDED_BY_POLICY,
                    exclusion_reason=exclusion_reason,
                )
            )
            continue

        if rec.status in _INGEST_STATUS_MAP:
            entries.append(
                InventoryEntry(
                    file_id=fid,
                    relative_path=rec.relative_path,
                    detected_language=lang,
                    size=rec.size,
                    sha256=rec.sha256,
                    read_ok=False,
                    encoding_status=EncodingStatus.NOT_READ,
                    line_ending=LineEndingStyle.NONE,
                    status=_INGEST_STATUS_MAP[rec.status],
                    exclusion_reason=None,
                )
            )
            continue

        if rec.status != "ELIGIBLE_DISCOVERED":
            entries.append(
                InventoryEntry(
                    file_id=fid,
                    relative_path=rec.relative_path,
                    detected_language=lang,
                    size=rec.size,
                    sha256=rec.sha256,
                    read_ok=False,
                    encoding_status=EncodingStatus.NOT_READ,
                    line_ending=LineEndingStyle.NONE,
                    status=FileStatus.ERROR,
                    exclusion_reason=None,
                )
            )
            continue

        enc, newlines = _inspect_encoding_and_newlines(rec.content)
        file_status = FileStatus.ELIGIBLE if lang == "python" else FileStatus.UNSUPPORTED_LANGUAGE
        entries.append(
            InventoryEntry(
                file_id=fid,
                relative_path=rec.relative_path,
                detected_language=lang,
                size=rec.size,
                sha256=rec.sha256,
                read_ok=True,
                encoding_status=enc,
                line_ending=newlines,
                status=file_status,
                exclusion_reason=None,
            )
        )

    pol_digest = hashlib.sha256(pol.model_dump_json().encode("utf-8")).hexdigest()
    snap_id = compute_snapshot_id(
        [(e.relative_path, f"{e.status}:{e.sha256 or 'none'}") for e in entries],
        pol_digest,
    )
    repo_id = compute_repo_id(ingestion.repo_label, snap_id)

    return SourceInventoryManifest(
        repo_id=repo_id,
        snapshot_id=snap_id,
        repo_label=ingestion.repo_label,
        git_revision=ingestion.git_revision,
        discovery_incomplete=ingestion.incomplete,
        incomplete_reasons=ingestion.incomplete_reasons,
        entries=tuple(entries),
        diagnostics=ingestion.diagnostics,
    )
