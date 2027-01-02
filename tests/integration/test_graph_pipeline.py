"""End-to-end Mission 03 integration tests against commerce_fastapi_repo."""

from __future__ import annotations

from pathlib import Path

import pytest

from axiomtrace.coverage.models import CoverageStatus
from axiomtrace.graphs.models import EdgeCertainty, GraphEdgeKind, GraphNodeKind
from axiomtrace.graphs.rustworkx_provider import RustworkxProgramGraphProvider
from axiomtrace.graphs.serialization import graph_from_json, graph_to_json
from axiomtrace.graphs.validation import validate_program_graph
from axiomtrace.pipeline import run_graph_pipeline
from axiomtrace.symbols.call_resolver import CallTargetStatus
from axiomtrace.symbols.import_resolver import ImportResolutionStatus
from axiomtrace.symbols.serialization import symbol_table_from_json, symbol_table_to_json
from axiomtrace.symbols.validation import validate_symbol_table

COMMERCE_FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "commerce_fastapi_repo"


@pytest.mark.integration
def test_commerce_fastapi_cross_file_paths_determinism_and_ground_truth() -> None:
    before_bytes = sorted(
        (p.relative_to(COMMERCE_FIXTURE).as_posix(), p.read_bytes())
        for p in COMMERCE_FIXTURE.rglob("*")
        if p.is_file()
    )

    r1 = run_graph_pipeline(COMMERCE_FIXTURE)
    r2 = run_graph_pipeline(COMMERCE_FIXTURE)

    # Strict reproducibility across repeated pipeline runs
    assert r1.manifest.snapshot_id == r2.manifest.snapshot_id
    assert symbol_table_to_json(r1.symbol_table) == symbol_table_to_json(r2.symbol_table)
    assert graph_to_json(r1.program_graph) == graph_to_json(r2.program_graph)

    # Roundtrip & schema validation
    assert validate_symbol_table(r1.symbol_table) == []
    assert validate_program_graph(r1.program_graph) == []
    assert symbol_table_from_json(symbol_table_to_json(r1.symbol_table)) == r1.symbol_table
    assert graph_from_json(graph_to_json(r1.program_graph)) == r1.program_graph

    # Ground-truth import expectations: internal services RESOLVED_INTERNAL; fastapi RESOLVED_EXTERNAL via pyproject.toml
    imp_by_name = {(b.source_module, b.local_name): b for b in r1.import_result.bindings}
    assert (
        imp_by_name[("app.routes", "APIRouter")].status == ImportResolutionStatus.RESOLVED_EXTERNAL
    )
    assert (
        imp_by_name[("app.routes", "verify_session_and_tenant")].status
        == ImportResolutionStatus.RESOLVED_INTERNAL
    )
    assert (
        imp_by_name[("app.auth", "assert_tenant_owner")].status
        == ImportResolutionStatus.RESOLVED_INTERNAL
    )

    # Ground-truth cross-file call expectations
    calls_by_pair = {(c.caller_module, c.raw_callee): c for c in r1.call_result.calls}
    assert (
        calls_by_pair[("app.routes", "verify_session_and_tenant")].status
        == CallTargetStatus.RESOLVED
    )
    assert (
        calls_by_pair[("app.routes", "inv_svc.reserve_stock")].status == CallTargetStatus.RESOLVED
    )
    assert (
        calls_by_pair[("app.routes", "pay_svc.capture_payment")].status == CallTargetStatus.RESOLVED
    )
    assert calls_by_pair[("app.routes", "issue_refund")].status == CallTargetStatus.RESOLVED
    assert (
        calls_by_pair[("app.refunds", "payment_svc.capture_payment")].status
        == CallTargetStatus.RESOLVED
    )
    assert calls_by_pair[("app.auth", "assert_tenant_owner")].status == CallTargetStatus.RESOLVED
    assert calls_by_pair[("app.routes", "APIRouter")].status == CallTargetStatus.EXTERNAL

    # Independent cross-file path verification in ProgramGraphDocument
    provider = RustworkxProgramGraphProvider()
    nodes_by_qname = {
        n.qualified_name: n for n in r1.program_graph.nodes if n.kind == GraphNodeKind.FUNCTION
    }
    confirm_node = nodes_by_qname["app.routes.confirm_order"]
    refund_node = nodes_by_qname["app.routes.refund_order"]
    tenant_node = nodes_by_qname["app.tenant.assert_tenant_owner"]
    capture_node = nodes_by_qname["app.payments.PaymentService.capture_payment"]
    reserve_node = nodes_by_qname["app.inventory.InventoryService.reserve_stock"]

    confirm_reach = provider.reachable_from(r1.program_graph, confirm_node.node_id, max_depth=8)
    assert tenant_node.node_id in confirm_reach.visited_node_ids
    assert reserve_node.node_id in confirm_reach.visited_node_ids
    assert capture_node.node_id in confirm_reach.visited_node_ids

    refund_reach = provider.reachable_from(r1.program_graph, refund_node.node_id, max_depth=8)
    assert tenant_node.node_id in refund_reach.visited_node_ids
    assert capture_node.node_id in refund_reach.visited_node_ids

    assert provider.paths_between(
        r1.program_graph, refund_node.node_id, capture_node.node_id, max_depth=8
    )

    # Coverage tiers accurate and live Tier 5 FastAPI workflows mapped on commerce_fastapi
    assert r1.tier1_coverage.status == CoverageStatus.COMPLETE_COVERAGE
    assert r1.tier2_coverage.status == CoverageStatus.COMPLETE_COVERAGE
    assert r1.tier3_coverage.status == CoverageStatus.COMPLETE_COVERAGE
    assert r1.tier4_coverage.status == CoverageStatus.COMPLETE_COVERAGE
    assert r1.tier5_coverage.implemented is True
    assert r1.tier5_coverage.status == CoverageStatus.COMPLETE_COVERAGE
    assert r1.tier5_coverage.discovered_entrypoints >= 2
    assert r1.workflow_result is not None
    assert (
        r1.program_graph.metadata.edge_certainty_counts.get(
            EdgeCertainty.EXTERNAL_DEPENDENCY.value, 0
        )
        >= 1
    )
    assert GraphEdgeKind.CALLS in {e.kind for e in r1.program_graph.edges}

    after_bytes = sorted(
        (p.relative_to(COMMERCE_FIXTURE).as_posix(), p.read_bytes())
        for p in COMMERCE_FIXTURE.rglob("*")
        if p.is_file()
    )
    assert before_bytes == after_bytes
