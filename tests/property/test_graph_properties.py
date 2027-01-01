"""Property-based invariants for program graphs, bounded traversals, and coverage Tiers 3-4."""

from __future__ import annotations

from hypothesis import given, settings
from hypothesis import strategies as st

from axiomtrace.core.limits import ResourceLimits
from axiomtrace.coverage.graph_symbol_coverage import (
    compute_tier3_symbol_coverage,
    compute_tier4_graph_coverage,
)
from axiomtrace.coverage.models import CoverageStatus
from axiomtrace.graphs.models import GraphNodeKind
from axiomtrace.graphs.rustworkx_provider import RustworkxProgramGraphProvider
from axiomtrace.graphs.serialization import graph_from_json, graph_to_json
from axiomtrace.graphs.validation import validate_program_graph
from axiomtrace.ir.nodes import IRDocument
from axiomtrace.ir.normalization import normalize_parse_result
from axiomtrace.parsing.python_parser import PythonTreeSitterParser
from axiomtrace.symbols.call_resolver import resolve_repository_calls
from axiomtrace.symbols.import_resolver import resolve_repository_imports
from axiomtrace.symbols.scope_builder import build_repository_symbol_table


@given(
    chain_len=st.integers(min_value=2, max_value=6),
    with_cycle=st.booleans(),
    with_dynamic=st.booleans(),
)
@settings(max_examples=20, deadline=None)
def test_program_graph_traversal_validation_and_coverage_invariants(
    chain_len: int,
    with_cycle: bool,
    with_dynamic: bool,
) -> None:
    lines: list[str] = []
    for i in range(chain_len):
        nxt = f"fn_{i + 1}" if i + 1 < chain_len else ("fn_0" if with_cycle else "missing_leaf")
        lines.append(f"def fn_{i}(x):")
        if with_dynamic and i == chain_len - 1:
            lines.append("    return getattr(x, 'run')()")
        else:
            lines.append(f"    return {nxt}(x)")
    src = ("\n".join(lines) + "\n").encode("utf-8")

    pr = PythonTreeSitterParser().parse_bytes("f_gp", "pkg/chain.py", src, ResourceLimits())
    ir_mod = normalize_parse_result(pr, ResourceLimits())
    doc = IRDocument(
        repo_id="repo_p",
        snapshot_id="snap_p",
        manifest_snapshot_id="snap_p",
        modules=(ir_mod,),
        completeness=ir_mod.completeness,
    )
    sym = build_repository_symbol_table(doc, source_by_file_id={ir_mod.file_id: src})
    imp = resolve_repository_imports(doc, sym, source_by_file_id={ir_mod.file_id: src})
    calls = resolve_repository_calls(doc, sym, imp)

    provider = RustworkxProgramGraphProvider()
    graph = provider.build_graph(doc, sym, imp, calls)
    assert validate_program_graph(graph) == []
    assert graph_from_json(graph_to_json(graph)) == graph

    fn0 = next(n for n in graph.nodes if n.kind == GraphNodeKind.FUNCTION and n.name == "fn_0")
    trav = provider.reachable_from(graph, fn0.node_id, max_depth=chain_len * 3, max_nodes=200)
    assert len(trav.visited_node_ids) <= 200
    if not with_cycle or with_dynamic:
        assert trav.encountered_uncertain_edges is True

    t3 = compute_tier3_symbol_coverage(sym, imp)
    assert t3.eligible_references == (
        t3.resolved_references
        + t3.ambiguous_references
        + t3.dynamic_references
        + t3.unresolved_references
        + t3.unsupported_references
    )
    if t3.resolution_ratio is not None:
        assert 0.0 <= t3.resolution_ratio <= 1.0

    t4 = compute_tier4_graph_coverage(calls, graph)
    assert t4.eligible_call_sites == (
        t4.resolved_call_sites
        + t4.candidate_call_sites
        + t4.dynamic_call_sites
        + t4.unresolved_call_sites
    )
    assert t4.status != CoverageStatus.COMPLETE_COVERAGE or (
        t4.candidate_call_sites == 0
        and t4.dynamic_call_sites == 0
        and t4.unresolved_call_sites == 0
    )
