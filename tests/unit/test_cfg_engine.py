"""Unit, golden-fixture, and property tests for M04.1 structured Python CFGs."""

from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from axiomtrace.cfg.builder import build_repository_cfgs
from axiomtrace.cfg.models import CFGBlockKind, CFGEdgeKind, RepositoryCFGSet
from axiomtrace.cfg.serialization import cfg_from_json, cfg_to_json
from axiomtrace.cfg.validation import validate_cfg_set, validate_function_cfg
from axiomtrace.core.errors import IRValidationError
from axiomtrace.core.limits import ResourceLimits
from axiomtrace.ir.nodes import IRDocument
from axiomtrace.ir.normalization import normalize_parse_result
from axiomtrace.parsing.python_parser import PythonTreeSitterParser
from axiomtrace.symbols.scope_builder import build_repository_symbol_table


def _build_cfgs(src: bytes, rel_path: str = "app/mod.py") -> RepositoryCFGSet:
    pr = PythonTreeSitterParser().parse_bytes("f_cfg", rel_path, src, ResourceLimits())
    ir_mod = normalize_parse_result(pr, ResourceLimits())
    doc = IRDocument(
        repo_id="repo_cfg",
        snapshot_id="snap_cfg",
        manifest_snapshot_id="snap_cfg",
        modules=(ir_mod,),
        completeness=ir_mod.completeness,
    )
    sym = build_repository_symbol_table(doc, source_by_file_id={ir_mod.file_id: src})
    return build_repository_cfgs(doc, sym, source_by_file_id={ir_mod.file_id: src})


@pytest.mark.unit
def test_if_elif_else_and_no_impossible_fallthrough_after_return() -> None:
    src = (
        b"def check(x):\n"
        b"    if x > 10:\n"
        b"        return 1\n"
        b"    elif x > 5:\n"
        b"        y = 2\n"
        b"    else:\n"
        b"        return 0\n"
        b"    return y\n"
    )
    cfg_set = _build_cfgs(src)
    assert validate_cfg_set(cfg_set) == []

    fn_cfg = next(c for c in cfg_set.function_cfgs if c.function_name == "check")
    edge_kinds = {e.kind for e in fn_cfg.edges}
    assert {CFGEdgeKind.TRUE_BRANCH, CFGEdgeKind.FALSE_BRANCH, CFGEdgeKind.RETURN}.issubset(
        edge_kinds
    )

    # Every return block transitions ONLY to EXIT via RETURN edge — zero normal fallthrough
    ret_blocks = [
        b
        for b in fn_cfg.blocks
        if b.kind == CFGBlockKind.ABRUPT_EXIT
        and any(
            e.kind == CFGEdgeKind.RETURN and e.source_block_id == b.block_id for e in fn_cfg.edges
        )
    ]
    assert len(ret_blocks) == 3
    for rb in ret_blocks:
        outgoing = [e for e in fn_cfg.edges if e.source_block_id == rb.block_id]
        assert len(outgoing) == 1
        assert outgoing[0].kind == CFGEdgeKind.RETURN
        assert outgoing[0].target_block_id == fn_cfg.exit_block_id


@pytest.mark.unit
def test_unreachable_post_return_statement_has_no_incoming_fallthrough() -> None:
    src = b"def early(x):\n    return x + 1\n    dead = 99\n    return dead\n"
    cfg_set = _build_cfgs(src)
    assert validate_cfg_set(cfg_set) == []
    fn_cfg = next(c for c in cfg_set.function_cfgs if c.function_name == "early")
    dead_ids = {b.block_id for b in fn_cfg.blocks if not b.is_reachable_from_entry}
    reach_ids = {b.block_id for b in fn_cfg.blocks if b.is_reachable_from_entry}
    assert len(dead_ids) >= 1
    for e in fn_cfg.edges:
        # Reachable code / first return must never fall through into unreachable blocks
        assert not (e.source_block_id in reach_ids and e.target_block_id in dead_ids)
        assert not (
            e.kind == CFGEdgeKind.NORMAL
            and e.source_block_id in reach_ids
            and any(
                b.block_id == e.source_block_id and b.kind == CFGBlockKind.ABRUPT_EXIT
                for b in fn_cfg.blocks
            )
        )


@pytest.mark.unit
def test_loops_zero_iteration_break_continue_and_short_circuit_boolean() -> None:
    src = (
        b"def loops(items, a, b):\n"
        b"    flag = a and b\n"
        b"    pick = 1 if flag else 2\n"
        b"    while a > 0:\n"
        b"        if a == 3:\n"
        b"            break\n"
        b"        if a == 2:\n"
        b"            a -= 1\n"
        b"            continue\n"
        b"        a -= 1\n"
        b"    else:\n"
        b"        pick = 9\n"
        b"    for item in items:\n"
        b"        pick += item\n"
        b"    return pick\n"
    )
    cfg_set = _build_cfgs(src)
    assert validate_cfg_set(cfg_set) == []
    fn_cfg = next(c for c in cfg_set.function_cfgs if c.function_name == "loops")

    kinds = {b.kind for b in fn_cfg.blocks}
    assert {
        CFGBlockKind.ENTRY,
        CFGBlockKind.EXIT,
        CFGBlockKind.CONDITIONAL,
        CFGBlockKind.LOOP_HEADER,
        CFGBlockKind.MERGE,
        CFGBlockKind.ABRUPT_EXIT,
    }.issubset(kinds)

    ekinds = {e.kind for e in fn_cfg.edges}
    assert {
        CFGEdgeKind.LOOP_BACK,
        CFGEdgeKind.BREAK,
        CFGEdgeKind.CONTINUE,
        CFGEdgeKind.TRUE_BRANCH,
        CFGEdgeKind.FALSE_BRANCH,
        CFGEdgeKind.RETURN,
    }.issubset(ekinds)

    # Check both LOOP_HEADERs allow zero-iteration FALSE_BRANCH escape without traversing loop body
    headers = [b for b in fn_cfg.blocks if b.kind == CFGBlockKind.LOOP_HEADER]
    assert len(headers) == 2
    for hdr in headers:
        out = {e.kind: e.target_block_id for e in fn_cfg.edges if e.source_block_id == hdr.block_id}
        assert CFGEdgeKind.TRUE_BRANCH in out
        assert CFGEdgeKind.FALSE_BRANCH in out
        assert out[CFGEdgeKind.TRUE_BRANCH] != out[CFGEdgeKind.FALSE_BRANCH]


@pytest.mark.unit
def test_nested_function_separate_cfg_unsupported_and_serialization_roundtrip() -> None:
    src = (
        b"def outer(x):\n"
        b"    def inner(y):\n"
        b"        return y + 1\n"
        b"    match x:\n"
        b"        case 1:\n"
        b"            return 10\n"
        b"    return inner(x)\n"
    )
    cfg_set = _build_cfgs(src)
    assert validate_cfg_set(cfg_set) == []
    names = {c.function_name for c in cfg_set.function_cfgs}
    assert {"<module>", "outer", "inner"}.issubset(names)

    outer_cfg = next(c for c in cfg_set.function_cfgs if c.function_name == "outer")
    assert any(b.kind == CFGBlockKind.UNSUPPORTED for b in outer_cfg.blocks)
    assert outer_cfg.completeness == "PARTIAL"

    payload = cfg_to_json(cfg_set)
    restored = cfg_from_json(payload)
    assert restored == cfg_set
    assert payload == cfg_to_json(_build_cfgs(src))

    with pytest.raises(IRValidationError):
        cfg_from_json("{bad json")


@given(branches=st.integers(min_value=1, max_value=4))
@settings(max_examples=15, deadline=None)
def test_property_cfg_reachability_determinism_and_valid_endpoints(branches: int) -> None:
    lines = ["def prop_fn(k):"]
    for i in range(branches):
        kw = "if" if i == 0 else "elif"
        lines.append(f"    {kw} k == {i}:")
        lines.append(f"        res = {i}")
    lines.append("    else:")
    lines.append("        res = -1")
    lines.append("    return res")
    src = ("\n".join(lines) + "\n").encode("utf-8")

    s1 = _build_cfgs(src)
    s2 = _build_cfgs(src)
    assert validate_cfg_set(s1) == []
    assert cfg_to_json(s1) == cfg_to_json(s2)
    fn_cfg = next(c for c in s1.function_cfgs if c.function_name == "prop_fn")
    assert all(b.is_reachable_from_entry for b in fn_cfg.blocks)
    assert not any(e.is_feasible_assumed for e in fn_cfg.edges)


@pytest.mark.unit
def test_cfg_additional_constructs_and_validation_errors() -> None:
    src = (
        b"def extra(a: str = 'x:y\\\\', b: tuple[int, ...] = (1, 2)):\n"
        b"    global g_var\n"
        b"    v = a or b\n"
        b"    while False:\n"
        b"        class LocalCls:\n"
        b"            pass\n"
        b"    else:\n"
        b"        g_var = 1\n"
        b"    for i in b:\n"
        b"        i += 1\n"
        b"    else:\n"
        b"        done = True\n"
        b"    if v:\n"
        b"        raise ValueError('bad')\n"
        b"    else:\n"
        b"        return done\n"
    )
    pr = PythonTreeSitterParser().parse_bytes("f_ext", "ext.py", src, ResourceLimits())
    ir_mod = normalize_parse_result(pr, ResourceLimits())
    doc = IRDocument(
        repo_id="repo_cfg",
        snapshot_id="snap_cfg",
        manifest_snapshot_id="snap_cfg",
        modules=(ir_mod,),
        completeness=ir_mod.completeness,
    )
    sym_tbl = build_repository_symbol_table(doc)

    # Without source_bytes exercises AST parameter fallback & string/paren header colon skip
    cfg_set = build_repository_cfgs(doc, sym_tbl, source_by_file_id=None)
    assert validate_cfg_set(cfg_set) == []

    # With source_bytes exercises string literal & escape skipping inside header signature
    cfg_set_with_src = _build_cfgs(src, rel_path="ext.py")
    assert validate_cfg_set(cfg_set_with_src) == []

    fn_cfg = next(c for c in cfg_set.function_cfgs if c.function_name == "extra")
    assert any(e.kind == CFGEdgeKind.EXCEPTION for e in fn_cfg.edges)
    assert any(e.kind == CFGEdgeKind.RETURN for e in fn_cfg.edges)

    # Validation negative checks
    bad_dup_block = fn_cfg.model_copy(update={"blocks": (fn_cfg.blocks[0], fn_cfg.blocks[0])})
    assert any("Duplicate block_id" in err for err in validate_function_cfg(bad_dup_block))

    bad_missing = fn_cfg.model_copy(
        update={"entry_block_id": "missing_e", "exit_block_id": "missing_x"}
    )
    errs = validate_function_cfg(bad_missing)
    assert any("Missing entry_block_id" in err for err in errs)
    assert any("Missing exit_block_id" in err for err in errs)

    abrupt = next(b for b in fn_cfg.blocks if b.kind == CFGBlockKind.ABRUPT_EXIT)
    bad_edge = fn_cfg.edges[0].model_copy(
        update={
            "edge_id": "bad_e",
            "kind": CFGEdgeKind.NORMAL,
            "source_block_id": abrupt.block_id,
            "target_block_id": "ghost_tgt",
        }
    )
    bad_src_edge = fn_cfg.edges[0].model_copy(update={"source_block_id": "ghost_src"})
    bad_reach = fn_cfg.blocks[0].model_copy(update={"is_reachable_from_entry": False})
    bad_cfg = fn_cfg.model_copy(
        update={
            "blocks": (bad_reach, *fn_cfg.blocks[1:]),
            "edges": (fn_cfg.edges[0], fn_cfg.edges[0], bad_edge, bad_src_edge),
        }
    )
    errs2 = validate_function_cfg(bad_cfg)
    assert any("Duplicate edge_id" in err for err in errs2)
    assert any("missing target" in err for err in errs2)
    assert any("missing source" in err for err in errs2)
    assert any("impossible NORMAL fallthrough" in err for err in errs2)
    assert any("reachability flag mismatch" in err for err in errs2)

    dup_set = cfg_set.model_copy(update={"function_cfgs": (fn_cfg, fn_cfg)})
    assert any("Duplicate cfg_id" in err for err in validate_cfg_set(dup_set))
