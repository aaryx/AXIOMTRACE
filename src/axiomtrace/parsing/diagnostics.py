"""Parse status enums and parse-result models."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from tree_sitter import Tree

from axiomtrace.core.diagnostics import Diagnostic


class ParseStatus(StrEnum):
    """Explicit parser outcome states distinguishing full, partial, and failed parses."""

    PARSED_FULL = "PARSED_FULL"
    PARSED_PARTIAL = "PARSED_PARTIAL"
    FAILED = "FAILED"
    UNSUPPORTED_ENCODING = "UNSUPPORTED_ENCODING"
    RESOURCE_LIMIT_EXCEEDED = "RESOURCE_LIMIT_EXCEEDED"
    NOT_ATTEMPTED = "NOT_ATTEMPTED"


@dataclass(frozen=True)
class ParserMetadata:
    """Version provenance of the parser runtime and grammar."""

    language: str
    parser_backend: str
    parser_version: str
    grammar_package: str
    grammar_version: str
    grammar_abi_version: int


@dataclass(frozen=True)
class ParseResult:
    """Immutable parse result pairing Tree-sitter CST with explicit error accounting."""

    file_id: str
    relative_path: str
    status: ParseStatus
    metadata: ParserMetadata
    total_bytes: int
    parsed_bytes: int
    error_bytes: int
    max_cst_depth: int
    error_node_count: int
    missing_node_count: int
    tree: Tree | None
    diagnostics: tuple[Diagnostic, ...]
