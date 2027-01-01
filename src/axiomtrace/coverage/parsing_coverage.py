"""Tier 2 Parsing Coverage calculation strictly separating full vs partial parses."""

from __future__ import annotations

from collections.abc import Sequence

from axiomtrace.coverage.models import CoverageStatus, Tier2ParsingCoverage
from axiomtrace.inventory.models import FileStatus, InventoryEntry
from axiomtrace.parsing.diagnostics import ParseResult, ParseStatus


def compute_tier2_parsing_coverage(
    entries: Sequence[InventoryEntry],
    parse_results: Sequence[ParseResult],
    *,
    discovery_incomplete: bool,
    incomplete_reasons: tuple[str, ...] = (),
) -> Tier2ParsingCoverage:
    """Compute Tier 2 parsing coverage; partial/failed parses never count as fully parsed."""
    eligible_entries = [
        e
        for e in entries
        if e.detected_language == "python" and e.status != FileStatus.EXCLUDED_BY_POLICY
    ]
    eligible_count = len(eligible_entries)
    by_id = {pr.file_id: pr for pr in parse_results}

    fully = 0
    partial = 0
    failed = 0
    unsupported_enc = 0
    res_blocked = 0
    unattempted = 0
    total_bytes = 0
    parsed_bytes = 0
    error_bytes = 0

    for entry in eligible_entries:
        total_bytes += entry.size
        pr = by_id.get(entry.file_id)
        if pr is None or pr.status == ParseStatus.NOT_ATTEMPTED:
            unattempted += 1
            error_bytes += entry.size
        elif pr.status == ParseStatus.PARSED_FULL:
            fully += 1
            parsed_bytes += pr.parsed_bytes
            error_bytes += pr.error_bytes
        elif pr.status == ParseStatus.PARSED_PARTIAL:
            partial += 1
            parsed_bytes += pr.parsed_bytes
            error_bytes += pr.error_bytes
        elif pr.status == ParseStatus.UNSUPPORTED_ENCODING:
            unsupported_enc += 1
            error_bytes += entry.size
        elif pr.status == ParseStatus.RESOURCE_LIMIT_EXCEEDED:
            res_blocked += 1
            error_bytes += entry.size
        else:
            failed += 1
            error_bytes += entry.size

    reasons = list(incomplete_reasons)
    if partial > 0:
        reasons.append("partial_parses_present")
    if failed + unsupported_enc + res_blocked + unattempted > 0:
        reasons.append("unparsed_or_failed_files_present")

    if eligible_count == 0:
        status = (
            CoverageStatus.DENOMINATOR_UNCERTAIN
            if discovery_incomplete
            else CoverageStatus.EMPTY_DENOMINATOR
        )
        file_ratio = None
        byte_ratio = None
    else:
        file_ratio = fully / eligible_count
        byte_ratio = (parsed_bytes / total_bytes) if total_bytes > 0 else 1.0
        if discovery_incomplete:
            status = CoverageStatus.DENOMINATOR_UNCERTAIN
        elif fully == eligible_count:
            status = CoverageStatus.COMPLETE_COVERAGE
        else:
            status = CoverageStatus.INCOMPLETE_COVERAGE

    return Tier2ParsingCoverage(
        eligible_python_files=eligible_count,
        fully_parsed_files=fully,
        partially_parsed_files=partial,
        failed_parses=failed,
        unsupported_encoding_files=unsupported_enc,
        resource_limit_blocked_files=res_blocked,
        unattempted_files=unattempted,
        total_eligible_bytes=total_bytes,
        parsed_bytes=parsed_bytes,
        error_or_unparsed_bytes=error_bytes,
        discovery_incomplete=discovery_incomplete,
        denominator_uncertain=discovery_incomplete,
        full_parse_ratio=file_ratio,
        full_parse_byte_ratio=byte_ratio,
        status=status,
        incomplete_reasons=tuple(reasons),
    )
