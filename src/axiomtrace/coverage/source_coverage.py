"""Tier 1 Source Inventory Coverage calculation."""

from __future__ import annotations

from collections.abc import Sequence

from axiomtrace.coverage.models import CoverageStatus, Tier1SourceCoverage
from axiomtrace.inventory.models import FileStatus, InventoryEntry


def compute_tier1_source_coverage(
    entries: Sequence[InventoryEntry],
    *,
    discovery_incomplete: bool,
    incomplete_reasons: tuple[str, ...] = (),
) -> Tier1SourceCoverage:
    """Compute Tier 1 source coverage without silently dropping failed/unsafe entries."""
    discovered = len(entries)
    excluded = sum(1 for e in entries if e.status == FileStatus.EXCLUDED_BY_POLICY)
    unsupported_lang = sum(1 for e in entries if e.status == FileStatus.UNSUPPORTED_LANGUAGE)
    unreadable = sum(1 for e in entries if e.status == FileStatus.UNREADABLE)
    unsafe = sum(1 for e in entries if e.status == FileStatus.UNSAFE_PATH)
    oversized = sum(1 for e in entries if e.status == FileStatus.OVERSIZED)
    changed = sum(1 for e in entries if e.status == FileStatus.CHANGED_DURING_ANALYSIS)
    res_blocked = sum(1 for e in entries if e.status == FileStatus.RESOURCE_LIMIT_BLOCKED)
    errors = sum(1 for e in entries if e.status == FileStatus.ERROR)

    eligible_python = sum(
        1
        for e in entries
        if e.detected_language == "python" and e.status != FileStatus.EXCLUDED_BY_POLICY
    )
    read_ok_python = sum(
        1
        for e in entries
        if e.detected_language == "python" and e.status == FileStatus.ELIGIBLE and e.read_ok
    )

    reasons = list(incomplete_reasons)
    if discovery_incomplete and "discovery_incomplete" not in reasons:
        reasons.append("discovery_incomplete")
    if unreadable + unsafe + oversized + changed + res_blocked + errors > 0:
        reasons.append("non_read_files_present")

    if eligible_python == 0:
        status = (
            CoverageStatus.DENOMINATOR_UNCERTAIN
            if discovery_incomplete
            else CoverageStatus.EMPTY_DENOMINATOR
        )
        ratio = None
    else:
        ratio = read_ok_python / eligible_python
        if discovery_incomplete:
            status = CoverageStatus.DENOMINATOR_UNCERTAIN
        elif read_ok_python == eligible_python:
            status = CoverageStatus.COMPLETE_COVERAGE
        else:
            status = CoverageStatus.INCOMPLETE_COVERAGE

    return Tier1SourceCoverage(
        discovered_files=discovered,
        eligible_python_files=eligible_python,
        excluded_by_policy_files=excluded,
        unsupported_language_files=unsupported_lang,
        read_ok_files=read_ok_python,
        unreadable_files=unreadable,
        unsafe_path_files=unsafe,
        oversized_files=oversized,
        changed_during_analysis_files=changed,
        resource_limit_blocked_files=res_blocked,
        error_files=errors,
        discovery_incomplete=discovery_incomplete,
        denominator_uncertain=discovery_incomplete,
        read_ratio=ratio,
        status=status,
        incomplete_reasons=tuple(reasons),
    )
