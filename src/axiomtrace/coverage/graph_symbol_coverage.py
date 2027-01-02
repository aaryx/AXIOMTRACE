"""Semantic Coverage Tiers 3-5 accounting for symbol resolution, graph edges, and workflow stub."""

from __future__ import annotations

from typing import TYPE_CHECKING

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

if TYPE_CHECKING:
    from axiomtrace.workflows.models import FastAPIWorkflowResult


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


def compute_tier5_workflow_coverage(
    workflow_result: FastAPIWorkflowResult | None = None,
    *,
    discovery_incomplete: bool = False,
    incomplete_reasons: tuple[str, ...] = (),
) -> Tier5WorkflowCoverage:
    """Compute honest Tier 5 workflow coverage or explicit NOT_IMPLEMENTED when omitted."""
    if workflow_result is None:
        return Tier5WorkflowCoverage(
            implemented=False,
            status=CoverageStatus.NOT_IMPLEMENTED,
            reason="Workflow discovery result not supplied",
        )

    from axiomtrace.workflows.models import WorkflowUncertaintyKind

    total_eps = len(workflow_result.entrypoints) + workflow_result.unmapped_route_candidates
    mapped = sum(
        1
        for ep in workflow_result.entrypoints
        if ep.path_is_static
        and ep.handler_symbol_id is not None
        and not ep.unresolved_dependency_targets
    )
    unmapped = total_eps - mapped
    dyn_routes = sum(
        1
        for u in workflow_result.uncertainties
        if u.kind
        in {
            WorkflowUncertaintyKind.DYNAMIC_ROUTE_PATH,
            WorkflowUncertaintyKind.DYNAMIC_DECORATOR,
            WorkflowUncertaintyKind.DYNAMIC_ROUTER,
        }
    )
    reasons = list(incomplete_reasons)
    if dyn_routes > 0:
        reasons.append("dynamic_or_uncertain_fastapi_routes")
    if workflow_result.completeness == "INCOMPLETE":
        reasons.append("workflow_extraction_incomplete")

    denom_uncertain = (
        discovery_incomplete or dyn_routes > 0 or workflow_result.completeness == "INCOMPLETE"
    )
    if total_eps == 0:
        ratio = None
        status = (
            CoverageStatus.DENOMINATOR_UNCERTAIN
            if denom_uncertain
            else CoverageStatus.EMPTY_DENOMINATOR
        )
    else:
        ratio = mapped / total_eps
        if denom_uncertain:
            status = CoverageStatus.DENOMINATOR_UNCERTAIN
        elif mapped == total_eps:
            status = CoverageStatus.COMPLETE_COVERAGE
        else:
            status = CoverageStatus.INCOMPLETE_COVERAGE

    return Tier5WorkflowCoverage(
        implemented=True,
        status=status,
        discovered_entrypoints=total_eps,
        mapped_workflows=mapped,
        unmapped_entrypoints=unmapped,
        dynamic_or_uncertain_routes=dyn_routes,
        mapping_ratio=ratio,
        denominator_uncertain=denom_uncertain,
        incomplete_reasons=tuple(reasons),
        reason="Static FastAPI workflow discovery completed (invariants deferred to Mission 05+)",
    )
