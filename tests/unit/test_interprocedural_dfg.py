"""TDD unit, adversarial, and boundary tests for M04.4 interprocedural data flow."""

from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from axiomtrace.cfg.builder import build_repository_cfgs
from axiomtrace.core.limits import ResourceLimits
from axiomtrace.dfg.builder import build_repository_dfgs
from axiomtrace.dfg.interprocedural import (
    FlowCertainty,
    InterproceduralDFGResult,
    InterproceduralFlowKind,
    InterproceduralLimits,
    build_interprocedural_dfg,
)
from axiomtrace.ir.nodes import IRDocument, IRModule
from axiomtrace.ir.normalization import normalize_parse_result
from axiomtrace.parsing.python_parser import PythonTreeSitterParser
from axiomtrace.symbols.call_resolver import resolve_repository_calls
from axiomtrace.symbols.import_resolver import resolve_repository_imports
from axiomtrace.symbols.scope_builder import build_repository_symbol_table


def _build_interproc(
    files: dict[str, bytes],
    *,
    limits: InterproceduralLimits | None = None,
) -> InterproceduralDFGResult:
    parser = PythonTreeSitterParser()
    res_limits = ResourceLimits()
    mods: list[IRModule] = []
    src_map: dict[str, bytes] = {}
    for idx, (rel_path, content) in enumerate(sorted(files.items())):
        fid = f"f_{idx}"
        src_map[fid] = content
        pr = parser.parse_bytes(fid, rel_path, content, res_limits)
        mods.append(normalize_parse_result(pr, res_limits))

    doc = IRDocument(
        repo_id="repo_ip",
        snapshot_id="snap_ip",
        manifest_snapshot_id="snap_ip",
        modules=tuple(mods),
        completeness="COMPLETE",
    )
    sym_tbl = build_repository_symbol_table(doc)
    imp_res = resolve_repository_imports(doc, sym_tbl)
    call_res = resolve_repository_calls(doc, sym_tbl, imp_res)
    cfg_set = build_repository_cfgs(doc, sym_tbl, source_by_file_id=src_map)
    dfg_set = build_repository_dfgs(cfg_set, doc, sym_tbl, call_result=call_res)
    return build_interprocedural_dfg(
        dfg_set,
        cfg_set,
        doc,
        sym_tbl,
        call_res,
        limits=limits or InterproceduralLimits(),
    )


@pytest.mark.unit
def test_cross_file_arg_to_param_and_return_value_propagation() -> None:
    files = {
        "app/__init__.py": b"",
        "app/pricing.py": (
            b"def compute_total(unit_price, qty):\n"
            b"    subtotal = unit_price * qty\n"
            b"    return subtotal\n"
        ),
        "app/checkout.py": (
            b"from app.pricing import compute_total\n"
            b"def create_order(price_cents, count):\n"
            b"    total = compute_total(price_cents, qty=count)\n"
            b"    return total\n"
        ),
    }
    ip_dfg = _build_interproc(files)
    assert ip_dfg.completeness in {"COMPLETE", "PARTIAL"}
    assert ip_dfg.bounds_exceeded is False

    arg_edges = [
        e for e in ip_dfg.edges if e.flow_kind == InterproceduralFlowKind.ARGUMENT_TO_PARAMETER
    ]
    ret_edges = [e for e in ip_dfg.edges if e.flow_kind == InterproceduralFlowKind.RETURN_TO_CALLER]
    assert len(arg_edges) >= 2
    assert any(
        e.source_variable == "price_cents" and e.target_variable == "unit_price" for e in arg_edges
    )
    assert any(e.source_variable == "count" and e.target_variable == "qty" for e in arg_edges)
    assert any(e.target_variable == "total" for e in ret_edges)

    summary = next(
        s for s in ip_dfg.callee_summaries if s.qualified_name == "app.pricing.compute_total"
    )
    assert summary.is_context_insensitive is True
    assert set(summary.params_reaching_return) == {"unit_price", "qty"}


@pytest.mark.unit
def test_mutual_recursion_across_modules_converges_safely() -> None:
    files = {
        "mod_a.py": (
            b"from mod_b import step_b\n"
            b"def step_a(n):\n"
            b"    if n <= 0:\n"
            b"        return 0\n"
            b"    return step_b(n - 1)\n"
        ),
        "mod_b.py": (
            b"from mod_a import step_a\n"
            b"def step_b(k):\n"
            b"    if k <= 0:\n"
            b"        return 1\n"
            b"    return step_a(k - 1)\n"
        ),
    }
    ip_dfg = _build_interproc(files)
    assert ip_dfg.converged is True
    assert any("mod_a.step_a" in cyc or "mod_b.step_b" in cyc for cyc in ip_dfg.detected_cycles)
    assert any(e.callee_qualified_name == "mod_b.step_b" for e in ip_dfg.edges)
    assert any(e.callee_qualified_name == "mod_a.step_a" for e in ip_dfg.edges)


@pytest.mark.unit
def test_multiple_candidates_external_unresolved_and_star_args_boundaries() -> None:
    files = {
        "svc.py": (
            b"import json\n"
            b"class Alpha:\n"
            b"    def run(self, item):\n"
            b"        return item\n"
            b"class Beta:\n"
            b"    def run(self, item):\n"
            b"        return item\n"
            b"def handler(worker, payload, *extra):\n"
            b"    r1 = worker.run(payload)\n"
            b"    r2 = json.dumps(payload)\n"
            b"    r3 = missing_fn(payload)\n"
            b"    r4 = worker.run(*extra)\n"
            b"    return r1, r2, r3, r4\n"
        )
    }
    ip_dfg = _build_interproc(files)

    # Multi-candidate call edge must record ambiguity
    assert any(e.certainty == FlowCertainty.CANDIDATE_AMBIGUOUS for e in ip_dfg.edges)
    statuses = {b.status for b in ip_dfg.unresolved_boundaries}
    assert {"EXTERNAL", "UNRESOLVED"}.issubset(statuses)
    assert any(
        "star_args" in b.reason or "unsupported_arg" in b.reason
        for b in ip_dfg.unresolved_boundaries
    )


@pytest.mark.unit
def test_exceeding_bounds_emits_incomplete() -> None:
    files = {
        "chain.py": (
            b"def d3(x):\n"
            b"    return x + 1\n"
            b"def d2(y):\n"
            b"    return d3(y)\n"
            b"def d1(z):\n"
            b"    return d2(z)\n"
            b"def entry(v):\n"
            b"    return d1(v)\n"
        )
    }
    bounded_depth = _build_interproc(files, limits=InterproceduralLimits(max_call_depth=1))
    assert bounded_depth.bounds_exceeded is True
    assert bounded_depth.completeness == "INCOMPLETE"

    bounded_iter = _build_interproc(files, limits=InterproceduralLimits(max_worklist_iterations=1))
    assert bounded_iter.bounds_exceeded is True
    assert bounded_iter.completeness == "INCOMPLETE"

    bounded_sum = _build_interproc(files, limits=InterproceduralLimits(max_summaries=1))
    assert "max_summaries_exceeded" in bounded_sum.bound_violation_reasons

    bounded_ctx = _build_interproc(files, limits=InterproceduralLimits(max_contexts=1))
    assert "max_contexts_exceeded" in bounded_ctx.bound_violation_reasons

    bounded_edge = _build_interproc(files, limits=InterproceduralLimits(max_edges=1))
    assert "max_edges_exceeded" in bounded_edge.bound_violation_reasons

    const_ip = _build_interproc(
        {"c.py": b"def const_fn(unused):\n    return 42\ndef caller(a):\n    return const_fn(a)\n"}
    )
    const_sum = next(s for s in const_ip.callee_summaries if s.qualified_name == "c.const_fn")
    assert const_sum.returns_constant_only is True


@given(hops=st.integers(min_value=1, max_value=3))
@settings(max_examples=8, deadline=None)
def test_property_interprocedural_determinism_and_uniqueness(hops: int) -> None:
    lines = ["def f0(x):", "    return x + 1"]
    for i in range(1, hops + 1):
        lines.append(f"def f{i}(v):")
        lines.append(f"    return f{i - 1}(v)")
    src = ("\n".join(lines) + "\n").encode("utf-8")

    r1 = _build_interproc({"p.py": src})
    r2 = _build_interproc({"p.py": src})
    assert r1.model_dump(mode="json") == r2.model_dump(mode="json")
    assert len({e.edge_id for e in r1.edges}) == len(r1.edges)
    assert len({s.summary_id for s in r1.callee_summaries}) == len(r1.callee_summaries)
