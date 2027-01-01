"""Semantic Coverage Tiers 3-5 accounting for symbol resolution, graph edges, and workflow stub."""

from __future__ import annotations

from axiomtrace.coverage.models import (
    CoverageStatus,
    Tier3SymbolCoverage,
    Tier4GraphCoverage,
    Tier5WorkflowCoverage,
)
from axiomtrace.graphs.models import EdgeCertainty, ProgramGraphDocument
from axiomtrace.symbols.call_resolver import CallResolutionResult, CallTargetStatus
from axiomtrace.symbols.import_resolver import ImportResolutionResult, ImportResolutionStatus
from axiomtrace.symbols.models import ReferenceResolutionStatus, RepositorySymbolTable


def compute_tier3_symbol_coverage(
    symbol_table: RepositorySymbolTable,
    import_result: ImportResolutionResult,
    *,
    discovery_incomplete: bool = False,
    incomplete_reasons: tuple[str, ...] = (),
) -> Tier3SymbolCoverage:
    """Compute Tier 3 symbol resolution coverage without excluding ambiguous/unresolved refs."""
    indexed_decls = sum(len(mod.symbols) for mod in symbol_table.modules)
    discovered_decls = indexed_decls

    resolved = 0
    ambiguous = 0
    dynamic = 0
    unresolved = 0
    unsupported = 0
    external = 0

    for mod in symbol_table.modules:
        for ref in mod.references:
            if ref.resolution_status == ReferenceResolutionStatus.RESOLVED:
                resolved += 1
            elif ref.resolution_status == ReferenceResolutionStatus.CANDIDATE:
                ambiguous += 1
            elif ref.resolution_status == ReferenceResolutionStatus.DYNAMIC:
                dynamic += 1
            elif ref.resolution_status == ReferenceResolutionStatus.EXTERNAL:
                external += 1
            elif ref.resolution_status == ReferenceResolutionStatus.UNSUPPORTED:
                unsupported += 1
            else:
                unresolved += 1

    for b in import_result.bindings:
        if b.status == ImportResolutionStatus.RESOLVED_INTERNAL:
            resolved += 1
        elif b.status == ImportResolutionStatus.RESOLVED_EXTERNAL:
            external += 1
        elif b.status == ImportResolutionStatus.AMBIGUOUS:
            ambiguous += 1
        elif b.status == ImportResolutionStatus.DYNAMIC:
            dynamic += 1
        elif b.status == ImportResolutionStatus.UNSUPPORTED:
            unsupported += 1
        else:
            unresolved += 1

    eligible = resolved + ambiguous + dynamic + unresolved + unsupported
    uncertain_upstream = discovery_incomplete or symbol_table.completeness == "INCOMPLETE"

    reasons = list(incomplete_reasons)
    if uncertain_upstream and "upstream_incomplete" not in reasons:
        reasons.append("upstream_incomplete")
    if ambiguous + dynamic + unresolved + unsupported > 0:
        reasons.append("unresolved_or_uncertain_references_present")

    if eligible == 0:
        status = (
            CoverageStatus.DENOMINATOR_UNCERTAIN
            if uncertain_upstream
            else CoverageStatus.EMPTY_DENOMINATOR
        )
        ratio = None
    else:
        ratio = resolved / eligible
        if uncertain_upstream:
            status = CoverageStatus.DENOMINATOR_UNCERTAIN
        elif resolved == eligible:
            status = CoverageStatus.COMPLETE_COVERAGE
        else:
            status = CoverageStatus.INCOMPLETE_COVERAGE

    return Tier3SymbolCoverage(
        discovered_declarations=discovered_decls,
        indexed_declarations=indexed_decls,
        eligible_references=eligible,
        resolved_references=resolved,
        ambiguous_references=ambiguous,
        dynamic_references=dynamic,
        unresolved_references=unresolved,
        unsupported_references=unsupported,
        external_references=external,
        resolution_ratio=ratio,
        denominator_uncertain=uncertain_upstream,
        status=status,
        incomplete_reasons=tuple(reasons),
    )


def compute_tier4_graph_coverage(
    call_result: CallResolutionResult,
    program_graph: ProgramGraphDocument,
    *,
    discovery_incomplete: bool = False,
    incomplete_reasons: tuple[str, ...] = (),
) -> Tier4GraphCoverage:
    """Compute Tier 4 call-edge certainty coverage (external deps separated, uncertain kept)."""
    resolved = 0
    candidate = 0
    dynamic = 0
    unresolved = 0
    external = 0
    candidate_rels = 0

    for c in call_result.calls:
        if c.status == CallTargetStatus.RESOLVED:
            resolved += 1
        elif c.status == CallTargetStatus.MULTIPLE_CANDIDATES:
            candidate += 1
            candidate_rels += len(c.candidates)
        elif c.status == CallTargetStatus.EXTERNAL:
            external += 1
        elif c.status == CallTargetStatus.UNSUPPORTED and c.is_dynamic:
            dynamic += 1
        else:
            unresolved += 1

    eligible = resolved + candidate + dynamic + unresolved
    uncertain_edges_in_graph = sum(
        program_graph.metadata.edge_certainty_counts.get(cert.value, 0)
        for cert in (EdgeCertainty.CANDIDATE, EdgeCertainty.DYNAMIC, EdgeCertainty.UNRESOLVED)
    )
    unresolved_obligations = max(candidate + dynamic + unresolved, uncertain_edges_in_graph)
    uncertain_upstream = discovery_incomplete or program_graph.metadata.completeness == "INCOMPLETE"

    reasons = list(incomplete_reasons)
    if uncertain_upstream and "upstream_incomplete" not in reasons:
        reasons.append("upstream_incomplete")
    if candidate + dynamic + unresolved > 0:
        reasons.append("uncertain_or_unresolved_call_sites_present")

    if eligible == 0:
        status = (
            CoverageStatus.DENOMINATOR_UNCERTAIN
            if uncertain_upstream
            else CoverageStatus.EMPTY_DENOMINATOR
        )
        ratio = None
    else:
        ratio = resolved / eligible
        if uncertain_upstream:
            status = CoverageStatus.DENOMINATOR_UNCERTAIN
        elif resolved == eligible:
            status = CoverageStatus.COMPLETE_COVERAGE
        else:
            status = CoverageStatus.INCOMPLETE_COVERAGE

    return Tier4GraphCoverage(
        eligible_call_sites=eligible,
        resolved_call_sites=resolved,
        candidate_call_sites=candidate,
        dynamic_call_sites=dynamic,
        unresolved_call_sites=unresolved,
        external_call_sites=external,
        candidate_relationships=candidate_rels,
        unresolved_graph_obligations=unresolved_obligations,
        resolved_edge_ratio=ratio,
        denominator_uncertain=uncertain_upstream,
        status=status,
        incomplete_reasons=tuple(reasons),
    )


def compute_tier5_workflow_coverage() -> Tier5WorkflowCoverage:
    """Return explicit NOT_IMPLEMENTED status for deferred Tier 5 workflow discovery."""
    return Tier5WorkflowCoverage()
