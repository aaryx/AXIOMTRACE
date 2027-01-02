"""Hypothesis property tests verifying M04 CFG, DFG, PDG, and Slicing invariants."""

from __future__ import annotations

from hypothesis import given, settings
from hypothesis import strategies as st

from axiomtrace.cfg.builder import build_repository_cfgs
from axiomtrace.cfg.validation import validate_cfg_set
from axiomtrace.core.limits import ResourceLimits
from axiomtrace.dfg.builder import build_repository_dfgs
from axiomtrace.dfg.interprocedural import build_interprocedural_dfg
from axiomtrace.dfg.validation import validate_dfg_set
from axiomtrace.ir.nodes import IRDocument
from axiomtrace.ir.normalization import normalize_parse_result
from axiomtrace.parsing.python_parser import PythonTreeSitterParser
from axiomtrace.pdg.builder import build_repository_pdg
from axiomtrace.pdg.slicing import SliceDirection, SlicingCriterion, compute_program_slice
from axiomtrace.pdg.validation import validate_pdg
from axiomtrace.symbols.call_resolver import resolve_repository_calls
from axiomtrace.symbols.import_resolver import resolve_repository_imports
from axiomtrace.symbols.scope_builder import build_repository_symbol_table


@given(
    branches=st.integers(min_value=1, max_value=3),
    has_try=st.booleans(),
    direction=st.sampled_from([SliceDirection.BACKWARD, SliceDirection.FORWARD]),
)
@settings(max_examples=10, deadline=None)
def test_property_end_to_end_m04_invariants(
    branches: int,
    has_try: bool,
    direction: SliceDirection,
) -> None:
    lines = ["def helper(v):", "    return v + 1", "def target(seed):"]
    indent = "    "
    if has_try:
        lines.append("    try:")
        indent = "        "
    lines.append(f"{indent}acc = helper(seed)")
    for i in range(branches):
        kw = "if" if i == 0 else "elif"
        lines.append(f"{indent}{kw} seed == {i}:")
        lines.append(f"{indent}    acc = acc + {i + 1}")
    lines.append(f"{indent}else:")
    lines.append(f"{indent}    acc = seed")
    if has_try:
        lines.append("    except Exception:")
        lines.append("        acc = -1")
        lines.append("    finally:")
        lines.append("        fin = acc")
        lines.append("    return fin")
    else:
        lines.append("    return acc")
    src = ("\n".join(lines) + "\n").encode("utf-8")

    limits = ResourceLimits()
    pr = PythonTreeSitterParser().parse_bytes("f_p", "prop_m04.py", src, limits)
    ir_mod = normalize_parse_result(pr, limits)
    doc = IRDocument(
        repo_id="repo_p",
        snapshot_id="snap_p",
        manifest_snapshot_id="snap_p",
        modules=(ir_mod,),
        completeness=ir_mod.completeness,
    )
    sym = build_repository_symbol_table(doc, source_by_file_id={"f_p": src})
    imp = resolve_repository_imports(doc, sym, source_by_file_id={"f_p": src})
    calls = resolve_repository_calls(doc, sym, imp, source_by_file_id={"f_p": src})
    cfg_set = build_repository_cfgs(doc, sym, source_by_file_id={"f_p": src})
    dfg_set = build_repository_dfgs(cfg_set, doc, sym, call_result=calls)
    ip_dfg = build_interprocedural_dfg(dfg_set, cfg_set, doc, sym, calls)
    pdg = build_repository_pdg(cfg_set, dfg_set, interproc_dfg=ip_dfg, call_result=calls)

    assert validate_cfg_set(cfg_set) == []
    assert validate_dfg_set(dfg_set) == []
    assert validate_pdg(pdg) == []

    crit = SlicingCriterion(function_qualified_name="prop_m04.target")
    s1 = compute_program_slice(pdg, crit, direction=direction)
    s2 = compute_program_slice(pdg, crit, direction=direction)
    assert s1.model_dump(mode="json") == s2.model_dump(mode="json")
    assert 0.0 < s1.slice_to_graph_node_ratio <= 1.0
    sel_ids = {n.node_id for n in s1.selected_nodes}
    assert all(
        e.source_node_id in sel_ids and e.target_node_id in sel_ids for e in s1.selected_edges
    )
