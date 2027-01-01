"""Coverage models for Tier 1 (Source Inventory) and Tier 2 (Parsing Coverage)."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class CoverageStatus(StrEnum):
    """Explicit coverage evaluation status preventing silent 100% inflation."""

    COMPLETE_COVERAGE = "COMPLETE_COVERAGE"
    INCOMPLETE_COVERAGE = "INCOMPLETE_COVERAGE"
    EMPTY_DENOMINATOR = "EMPTY_DENOMINATOR"
    DENOMINATOR_UNCERTAIN = "DENOMINATOR_UNCERTAIN"


class Tier1SourceCoverage(BaseModel):
    """Tier 1: Source inventory & read coverage with explicit denominators."""

    model_config = ConfigDict(frozen=True)

    discovered_files: int = Field(ge=0)
    eligible_python_files: int = Field(ge=0)
    excluded_by_policy_files: int = Field(ge=0)
    unsupported_language_files: int = Field(ge=0)
    read_ok_files: int = Field(ge=0)
    unreadable_files: int = Field(ge=0)
    unsafe_path_files: int = Field(ge=0)
    oversized_files: int = Field(ge=0)
    changed_during_analysis_files: int = Field(ge=0)
    resource_limit_blocked_files: int = Field(ge=0)
    error_files: int = Field(ge=0)
    discovery_incomplete: bool
    denominator_uncertain: bool
    read_ratio: float | None = Field(default=None, ge=0.0, le=1.0)
    status: CoverageStatus
    incomplete_reasons: tuple[str, ...] = ()


class Tier2ParsingCoverage(BaseModel):
    """Tier 2: Python syntax parsing coverage strictly separating full vs partial parses."""

    model_config = ConfigDict(frozen=True)

    eligible_python_files: int = Field(ge=0)
    fully_parsed_files: int = Field(ge=0)
    partially_parsed_files: int = Field(ge=0)
    failed_parses: int = Field(ge=0)
    unsupported_encoding_files: int = Field(ge=0)
    resource_limit_blocked_files: int = Field(ge=0)
    unattempted_files: int = Field(ge=0)
    total_eligible_bytes: int = Field(ge=0)
    parsed_bytes: int = Field(ge=0)
    error_or_unparsed_bytes: int = Field(ge=0)
    discovery_incomplete: bool
    denominator_uncertain: bool
    full_parse_ratio: float | None = Field(default=None, ge=0.0, le=1.0)
    full_parse_byte_ratio: float | None = Field(default=None, ge=0.0, le=1.0)
    status: CoverageStatus
    incomplete_reasons: tuple[str, ...] = ()
