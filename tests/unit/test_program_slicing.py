"""TDD unit, cycle, boundary, and property tests for M04.6 program slicing."""

from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from axiomtrace.cfg.builder import build_repository_cfgs
from axiomtrace.core.limits import ResourceLimits
from axiomtrace.dfg.builder import build_repository_dfgs
from axiomtrace.dfg.interprocedural import build_interprocedural_dfg
from axiomtrace.ir.nodes import IRDocument, IRModule
from axiomtrace.ir.normalization import normalize_parse_result
from axiomtrace.parsing.python_parser import PythonTreeSitterParser
from axiomtrace.pdg.builder import build_repository_pdg
from axiomtrace.pdg.models import PDGEdgeKind, ProgramDependenceGraph
from axiomtrace.pdg.slicing import (
    SliceDirection,
    SliceLimits,
    SlicingCriterion,
    compute_program_slice,
)
from axiomtrace.symbols.call_resolver import resolve_repository_calls
from axiomtrace.symbols.import_resolver import resolve_repository_imports
from axiomtrace.symbols.scope_builder import build_repository_symbol_table


def _build_pdg(files: dict[str, bytes]) -> ProgramDependenceGraph:
    parser = PythonTreeSitterParser()
    limits = ResourceLimits()
    mods: list[IRModule] = []
    src_map: dict[str, bytes] = {}
    for idx, (rel_path, content) in enumerate(sorted(files.items())):
        fid = f"f_sl_{idx}"
        src_map[fid] = content
        pr = parser.parse_bytes(fid, rel_path, content, limits)
        mods.append(normalize_parse_result(pr, limits))

    doc = IRDocument(
        repo_id="repo_sl",
        snapshot_id="snap_sl",
        manifest_snapshot_id="snap_sl",
        modules=tuple(mods),
        completeness="COMPLETE",
    )
    sym_tbl = build_repository_symbol_table(doc)
    imp_res = resolve_repository_imports(doc, sym_tbl)
    call_res = resolve_repository_calls(doc, sym_tbl, imp_res)
    cfg_set = build_repository_cfgs(doc, sym_tbl, source_by_file_id=src_map)
    dfg_set = build_repository_dfgs(cfg_set, doc, sym_tbl, call_result=call_res)
    ip_dfg = build_interprocedural_dfg(dfg_set, cfg_set, doc, sym_tbl, call_res)
    return build_repository_pdg(cfg_set, dfg_set, interproc_dfg=ip_dfg, call_result=call_res)


@pytest.mark.unit
def test_backward_and_forward_cross_file_slicing_and_ratio() -> None:
    files = {
        "pricing.py": (
            b"def discount_rate(tier):\n    if tier == 'vip':\n        return 20\n    return 5\n"
        ),
        "orders.py": (
            b"from pricing import discount_rate\n"
            b"def final_price(amount, tier):\n"
            b"    rate = discount_rate(tier)\n"
            b"    net = amount - rate\n"
            b"    return net\n"
            b"def unrelated_helper(a, b):\n"
            b"    x = a + b\n"
            b"    y = x * 2\n"
            b"    return y\n"
        ),
    }
    pdg = _build_pdg(files)

    # Backward slice from `return net` in orders.py line 5
    bwd = compute_program_slice(
        pdg,
        SlicingCriterion(relative_path="orders.py", line=5),
        direction=SliceDirection.BACKWARD,
    )
    assert set(bwd.included_files) == {"orders.py", "pricing.py"}
    assert "orders.unrelated_helper" not in {n.function_qualified_name for n in bwd.selected_nodes}
    assert 0.0 < bwd.slice_to_graph_node_ratio < 1.0

    # Forward slice from `tier` parameter in orders.py
    fwd = compute_program_slice(
        pdg,
        SlicingCriterion(function_qualified_name="orders.final_price", variable_name="tier"),
        direction=SliceDirection.FORWARD,
    )
    assert "pricing.py" in fwd.included_files
    assert any(n.span is not None and n.span.start_line == 5 for n in fwd.selected_nodes)


@pytest.mark.unit
def test_criterion_modes_dependency_filtering_unresolved_and_bounds() -> None:
    files = {
        "svc.py": (
            b"def ping(n):\n"
            b"    if n <= 0:\n"
            b"        return 0\n"
            b"    return pong(n - 1)\n"
            b"def pong(k):\n"
            b"    return ping(k - 1)\n"
            b"def with_unknown(val):\n"
            b"    res = ext_api(val)\n"
            b"    return res\n"
        )
    }
    pdg = _build_pdg(files)

    # Cycle safety on mutual recursion ping <-> pong
    cyc_slice = compute_program_slice(
        pdg,
        SlicingCriterion(function_qualified_name="svc.ping"),
        direction=SliceDirection.FORWARD,
    )
    assert cyc_slice.selected_nodes

    # Unresolved boundary exposure in with_unknown
    unk_slice = compute_program_slice(
        pdg,
        SlicingCriterion(relative_path="svc.py", line=8),
        direction=SliceDirection.FORWARD,
    )
    assert unk_slice.has_unresolved_boundaries is True
    assert unk_slice.completeness in {"PARTIAL", "INCOMPLETE"}

    # Dependency filtering excludes CONTROL_DEPENDENCY edges cleanly
    stmt_node = next(n for n in pdg.nodes if n.statement_id is not None)
    call_node = next(n for n in pdg.nodes if n.call_ir_node_ids)
    sym_node = next(n for n in pdg.nodes if n.symbol_id is not None)
    filtered = compute_program_slice(
        pdg,
        SlicingCriterion(statement_id=stmt_node.statement_id),
        direction=SliceDirection.BACKWARD,
        included_edge_kinds=frozenset(
            {PDGEdgeKind.DATA_DEPENDENCY, PDGEdgeKind.POSSIBLE_DEPENDENCY}
        ),
    )
    assert PDGEdgeKind.CONTROL_DEPENDENCY in filtered.excluded_dependency_kinds
    assert not any(e.kind == PDGEdgeKind.CONTROL_DEPENDENCY for e in filtered.selected_edges)

    # Verify call_ir_node_id and symbol_id and node_id criteria match
    by_call = compute_program_slice(
        pdg, SlicingCriterion(call_ir_node_id=call_node.call_ir_node_ids[0])
    )
    by_sym = compute_program_slice(pdg, SlicingCriterion(symbol_id=sym_node.symbol_id))
    by_nid = compute_program_slice(pdg, SlicingCriterion(node_id=stmt_node.node_id))
    assert by_call.seed_node_ids and by_sym.seed_node_ids and by_nid.seed_node_ids

    # Bounds enforcement (max_nodes=1 / max_depth=1) emits truncated INCOMPLETE slice
    bounded = compute_program_slice(
        pdg,
        SlicingCriterion(relative_path="svc.py", line=9),
        direction=SliceDirection.BACKWARD,
        limits=SliceLimits(max_nodes=1, max_depth=1, max_edges=1),
    )
    assert bounded.is_truncated is True
    assert bounded.completeness == "INCOMPLETE"
    assert bounded.truncation_reasons

    # Unmatched and empty criteria return explicit INCOMPLETE
    empty_slice = compute_program_slice(pdg, SlicingCriterion(node_id="nonexistent_pdg_node"))
    assert empty_slice.completeness == "INCOMPLETE"
    assert empty_slice.selected_nodes == ()
    assert compute_program_slice(pdg, SlicingCriterion()).selected_nodes == ()

    # function_symbol_id criterion and max_nodes / max_edges bounds
    fn_sym = next(n.function_symbol_id for n in pdg.nodes if n.function_symbol_id is not None)
    by_fn_sym = compute_program_slice(
        pdg,
        SlicingCriterion(function_symbol_id=fn_sym),
        direction=SliceDirection.FORWARD,
        limits=SliceLimits(max_nodes=2, max_depth=8, max_edges=1),
    )
    assert by_fn_sym.is_truncated is True
    assert by_fn_sym.completeness == "INCOMPLETE"

    # Non-existent line returns INCOMPLETE
    assert (
        compute_program_slice(pdg, SlicingCriterion(relative_path="svc.py", line=999)).completeness
        == "INCOMPLETE"
    )


@given(depth=st.integers(min_value=1, max_value=3))
@settings(max_examples=8, deadline=None)
def test_property_slicing_determinism_and_subgraph_closure(depth: int) -> None:
    lines = ["def f(seed):"]
    lines.append("    x = seed")
    for i in range(depth):
        lines.append(f"    x = x + {i}")
    lines.append("    return x")
    pdg = _build_pdg({"s.py": ("\n".join(lines) + "\n").encode("utf-8")})
    crit = SlicingCriterion(relative_path="s.py", line=depth + 3)

    s1 = compute_program_slice(pdg, crit, direction=SliceDirection.BACKWARD)
    s2 = compute_program_slice(pdg, crit, direction=SliceDirection.BACKWARD)
    assert s1.model_dump(mode="json") == s2.model_dump(mode="json")
    selected_ids = {n.node_id for n in s1.selected_nodes}
    for e in s1.selected_edges:
        assert e.source_node_id in selected_ids and e.target_node_id in selected_ids
