"""Typed models for deterministic source inventory entries and manifests."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from axiomtrace.core.diagnostics import Diagnostic


class FileStatus(StrEnum):
    """Explicit classification of every discovered repository entry."""

    DISCOVERED = "DISCOVERED"
    ELIGIBLE = "ELIGIBLE"
    EXCLUDED_BY_POLICY = "EXCLUDED_BY_POLICY"
    UNSUPPORTED_LANGUAGE = "UNSUPPORTED_LANGUAGE"
    UNREADABLE = "UNREADABLE"
    OVERSIZED = "OVERSIZED"
    UNSAFE_PATH = "UNSAFE_PATH"
    CHANGED_DURING_ANALYSIS = "CHANGED_DURING_ANALYSIS"
    RESOURCE_LIMIT_BLOCKED = "RESOURCE_LIMIT_BLOCKED"
    ERROR = "ERROR"


class EncodingStatus(StrEnum):
    """Encoding inspection state of a source file."""

    UTF8 = "UTF8"
    UTF8_BOM = "UTF8_BOM"
    UNSUPPORTED_ENCODING = "UNSUPPORTED_ENCODING"
    BINARY_OR_NULL_BYTES = "BINARY_OR_NULL_BYTES"
    NOT_READ = "NOT_READ"


class LineEndingStyle(StrEnum):
    """Detected newline convention."""

    LF = "LF"
    CRLF = "CRLF"
    MIXED = "MIXED"
    NONE = "NONE"


class InventoryEntry(BaseModel):
    """Portable inventory record for a single repository file."""

    model_config = ConfigDict(frozen=True)

    file_id: str
    relative_path: str
    detected_language: str
    size: int = Field(ge=0)
    sha256: str | None = None
    read_ok: bool
    encoding_status: EncodingStatus
    line_ending: LineEndingStyle
    status: FileStatus
    exclusion_reason: str | None = None


class SourceInventoryManifest(BaseModel):
    """Machine-readable deterministic source inventory manifest (no host paths or clocks)."""

    model_config = ConfigDict(frozen=True)

    schema_version: str = "1.0.0"
    repo_id: str
    snapshot_id: str
    repo_label: str
    git_revision: str | None = None
    discovery_incomplete: bool = False
    incomplete_reasons: tuple[str, ...] = ()
    entries: tuple[InventoryEntry, ...] = ()
    diagnostics: tuple[Diagnostic, ...] = ()
