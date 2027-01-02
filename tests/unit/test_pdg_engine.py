"""TDD unit, golden-fixture, and property tests for M04.5 Program Dependence Graphs."""

from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from axiomtrace.cfg.builder import build_repository_cfgs
from axiomtrace.core.errors import IRValidationError
from axiomtrace.core.limits import ResourceLimits
from axiomtrace.dfg.builder import build_repository_dfgs
from axiomtrace.dfg.interprocedural import build_interprocedural_dfg
from axiomtrace.ir.nodes import IRDocument, IRModule
from axiomtrace.ir.normalization import normalize_parse_result
from axiomtrace.parsing.python_parser import PythonTreeSitterParser
from axiomtrace.pdg.builder import build_repository_pdg
from axiomtrace.pdg.models import PDGEdgeKind, PDGNodeKind, ProgramDependenceGraph
from axiomtrace.pdg.serialization import pdg_from_json, pdg_to_json
from axiomtrace.pdg.validation import validate_pdg
from axiomtrace.symbols.call_resolver import resolve_repository_calls
from axiomtrace.symbols.import_resolver import resolve_repository_imports
from axiomtrace.symbols.scope_builder import build_repository_symbol_table


def _build_pdg(files: dict[str, bytes]) -> ProgramDependenceGraph:
    parser = PythonTreeSitterParser()
    limits = ResourceLimits()
    mods: list[IRModule] = []
    src_map: dict[str, bytes] = {}
    for idx, (rel_path, content) in enumerate(sorted(files.items())):
        fid = f"f_pdg_{idx}"
        src_map[fid] = content
        pr = parser.parse_bytes(fid, rel_path, content, limits)
        mods.append(normalize_parse_result(pr, limits))

    doc = IRDocument(
        repo_id="repo_pdg",
        snapshot_id="snap_pdg",
        manifest_snapshot_id="snap_pdg",
        modules=tuple(mods),
        completeness="COMPLETE",
    )
    sym_tbl = build_repository_symbol_table(doc)
    imp_res = resolve_repository_imports(doc, sym_tbl)
    call_res = resolve_repository_calls(doc, sym_tbl, imp_res)
    cfg_set = build_repository_cfgs(doc, sym_tbl, source_by_file_id=src_map)
    dfg_set = build_repository_dfgs(cfg_set, doc, sym_tbl, call_result=call_res)
    ip_dfg = build_interprocedural_dfg(dfg_set, cfg_set, doc, sym_tbl, call_res)
    return build_repository_pdg(
        cfg_set,
        dfg_set,
        interproc_dfg=ip_dfg,
        call_result=call_res,
    )


@pytest.mark.unit
def test_golden_fixture_control_and_data_dependence_structure() -> None:
    files = {
        "m.py": (
            b"def authorize(is_admin, amount):\n"
            b"    fee = 0\n"
            b"    if is_admin:\n"
            b"        fee = 1\n"
            b"    else:\n"
            b"        fee = amount\n"
            b"    return fee\n"
        )
    }
    pdg = _build_pdg(files)
    assert validate_pdg(pdg) == []

    fn_nodes = [n for n in pdg.nodes if n.function_qualified_name == "m.authorize"]
    by_id = {n.node_id: n for n in fn_nodes}
    cond_node = next(n for n in fn_nodes if n.kind == PDGNodeKind.CONTROL_PREDICATE)
    ret_node = next(
        n for n in fn_nodes if n.label == "return" or (n.span and n.span.start_line == 7)
    )
    branch_defs = [
        n
        for n in fn_nodes
        if n.span is not None and n.span.start_line in {4, 6} and "fee" in n.defined_names
    ]
    assert len(branch_defs) == 2

    # Both branch assignments (`fee = 1` and `fee = amount`) are CONTROL_DEPENDENCY children of `if is_admin:`
    for bnode in branch_defs:
        assert any(
            e.kind == PDGEdgeKind.CONTROL_DEPENDENCY
            and e.source_node_id == cond_node.node_id
            and e.target_node_id == bnode.node_id
            for e in pdg.edges
        )

    # `return fee` must NOT be control-dependent on `if is_admin:` (it executes regardless of branch)
    assert not any(
        e.kind == PDGEdgeKind.CONTROL_DEPENDENCY
        and e.source_node_id == cond_node.node_id
        and e.target_node_id == ret_node.node_id
        for e in pdg.edges
    )

    # `return fee` must have POSSIBLE_DEPENDENCY edges from both branch `fee` defs (and NOT `fee = 0`)
    data_to_ret = [
        e
        for e in pdg.edges
        if e.target_node_id == ret_node.node_id
        and e.kind in {PDGEdgeKind.DATA_DEPENDENCY, PDGEdgeKind.POSSIBLE_DEPENDENCY}
    ]
    src_lines: set[int] = set()
    for edge in data_to_ret:
        sp = by_id[edge.source_node_id].span
        if sp is not None:
            src_lines.add(sp.start_line)
    assert src_lines == {4, 6}


@pytest.mark.unit
def test_non_terminating_loop_exceptions_and_unreachable_nodes() -> None:
    from axiomtrace.cfg.models import CFGBlock, CFGBlockKind, CFGEdge, CFGEdgeKind, FunctionCFG
    from axiomtrace.pdg.dominators import compute_dominance_and_control_deps

    files = {
        "daemon.py": (
            b"def worker(cond):\n"
            b"    while True:\n"
            b"        if cond:\n"
            b"            tick = 1\n"
            b"    return 0\n"
            b"    unreachable = 99\n"
            b"\n"
            b"def multi_exit(x):\n"
            b"    try:\n"
            b"        if x < 0:\n"
            b"            raise ValueError('bad')\n"
            b"        return x\n"
            b"    except ValueError:\n"
            b"        return -1\n"
        )
    }
    pdg = _build_pdg(files)
    assert validate_pdg(pdg) == []

    # worker loop body depends on while header, and unreachable post-return stmt is excluded
    worker_nodes = [n for n in pdg.nodes if n.function_qualified_name == "daemon.worker"]
    loop_hdr = next(n for n in worker_nodes if n.kind == PDGNodeKind.LOOP_HEADER)
    if_pred = next(n for n in worker_nodes if n.kind == PDGNodeKind.CONTROL_PREDICATE)
    assert any(
        e.kind == PDGEdgeKind.CONTROL_DEPENDENCY
        and e.source_node_id == loop_hdr.node_id
        and e.target_node_id == if_pred.node_id
        for e in pdg.edges
    )
    assert not any("unreachable" in n.defined_names for n in worker_nodes)

    worker_summary = next(s for s in pdg.procedure_dominance if s.qualified_name == "daemon.worker")
    assert worker_summary.used_synthetic_exit is True
    assert worker_summary.unreachable_blocks_count >= 1

    # Explicitly test an exit-less infinite loop CFG where no reachable block has a path to EXIT
    inf_cfg = FunctionCFG(
        cfg_id="cfg_inf",
        function_name="inf_loop",
        qualified_name="daemon.inf_loop",
        file_id="f0",
        relative_path="daemon.py",
        ir_node_id="ir_inf",
        entry_block_id="b_entry",
        exit_block_id="b_exit",
        blocks=(
            CFGBlock(
                block_id="b_entry",
                kind=CFGBlockKind.ENTRY,
                label="entry",
                file_id="f0",
                relative_path="daemon.py",
            ),
            CFGBlock(
                block_id="b_hdr",
                kind=CFGBlockKind.LOOP_HEADER,
                label="hdr",
                file_id="f0",
                relative_path="daemon.py",
            ),
            CFGBlock(
                block_id="b_body",
                kind=CFGBlockKind.BASIC_BLOCK,
                label="body",
                file_id="f0",
                relative_path="daemon.py",
            ),
            CFGBlock(
                block_id="b_exit",
                kind=CFGBlockKind.EXIT,
                label="exit",
                file_id="f0",
                relative_path="daemon.py",
                is_reachable_from_entry=False,
            ),
        ),
        edges=(
            CFGEdge(
                edge_id="e1",
                kind=CFGEdgeKind.NORMAL,
                source_block_id="b_entry",
                target_block_id="b_hdr",
            ),
            CFGEdge(
                edge_id="e2",
                kind=CFGEdgeKind.TRUE_BRANCH,
                source_block_id="b_hdr",
                target_block_id="b_body",
            ),
            CFGEdge(
                edge_id="e3",
                kind=CFGEdgeKind.LOOP_BACK,
                source_block_id="b_body",
                target_block_id="b_hdr",
            ),
        ),
        completeness="COMPLETE",
    )
    inf_dom = compute_dominance_and_control_deps(inf_cfg)
    assert inf_dom.used_synthetic_exit is True
    assert {"b_entry", "b_hdr", "b_body"}.issubset(set(inf_dom.non_terminating_block_ids))
    assert ("b_hdr", "b_body") in {(s, t) for s, t, _ in inf_dom.control_deps}


@pytest.mark.unit
def test_cross_file_call_return_unknown_dependencies_and_serialization() -> None:
    files = {
        "repo_a.py": b"def helper(p):\n    return p + 1\n",
        "repo_b.py": (
            b"from repo_a import helper\n"
            b"def caller(val):\n"
            b"    res = helper(val)\n"
            b"    ext = unknown_fn(res)\n"
            b"    return ext\n"
        ),
    }
    pdg = _build_pdg(files)
    assert validate_pdg(pdg) == []

    edge_kinds = {e.kind for e in pdg.edges}
    assert {
        PDGEdgeKind.CONTROL_DEPENDENCY,
        PDGEdgeKind.CALL_DEPENDENCY,
        PDGEdgeKind.RETURN_DEPENDENCY,
        PDGEdgeKind.UNKNOWN_DEPENDENCY,
    }.issubset(edge_kinds)

    payload = pdg_to_json(pdg)
    assert pdg_from_json(payload) == pdg
    assert payload == pdg_to_json(_build_pdg(files))

    with pytest.raises(IRValidationError):
        pdg_from_json("{bad")
    with pytest.raises(IRValidationError):
        pdg_from_json('{"schema_version": "bad"}')
    with pytest.raises(IRValidationError):
        pdg_from_json('{"schema_version": "axiomtrace.pdg.v1", "repo_id": 123}')

    # Validation negative checks
    bad_dup = pdg.model_copy(update={"nodes": (pdg.nodes[0], pdg.nodes[0])})
    assert any("Duplicate node_id" in err for err in validate_pdg(bad_dup))
    bad_edge = pdg.edges[0].model_copy(
        update={"source_node_id": "ghost_s", "target_node_id": "ghost_t"}
    )
    bad_pdg = pdg.model_copy(update={"edges": (pdg.edges[0], pdg.edges[0], bad_edge)})
    errs = validate_pdg(bad_pdg)
    assert any("Duplicate edge_id" in err for err in errs)
    assert any("missing source" in err for err in errs)
    assert any("missing target" in err for err in errs)


@given(n_branches=st.integers(min_value=1, max_value=3))
@settings(max_examples=8, deadline=None)
def test_property_pdg_determinism_and_valid_invariants(n_branches: int) -> None:
    lines = ["def pf(x):"]
    for i in range(n_branches):
        kw = "if" if i == 0 else "elif"
        lines.append(f"    {kw} x == {i}:")
        lines.append(f"        out = x + {i}")
    lines.append("    else:")
    lines.append("        out = 0")
    lines.append("    return out")
    src = ("\n".join(lines) + "\n").encode("utf-8")

    p1 = _build_pdg({"prop.py": src})
    p2 = _build_pdg({"prop.py": src})
    assert validate_pdg(p1) == []
    assert pdg_to_json(p1) == pdg_to_json(p2)
    assert not any(e.is_fabricated for e in p1.edges)
