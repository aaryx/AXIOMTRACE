"""TDD unit, adversarial, and property tests for M04.3 conservative DFG engine."""

from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from axiomtrace.cfg.builder import build_repository_cfgs
from axiomtrace.core.errors import IRValidationError
from axiomtrace.core.limits import ResourceLimits
from axiomtrace.dfg.builder import build_repository_dfgs
from axiomtrace.dfg.models import (
    DataFlowEdgeKind,
    RepositoryDFGSet,
    UnknownEffectKind,
)
from axiomtrace.dfg.serialization import dfg_from_json, dfg_to_json
from axiomtrace.dfg.validation import validate_dfg_set, validate_function_dfg
from axiomtrace.ir.nodes import IRDocument
from axiomtrace.ir.normalization import normalize_parse_result
from axiomtrace.parsing.python_parser import PythonTreeSitterParser
from axiomtrace.symbols.call_resolver import resolve_repository_calls
from axiomtrace.symbols.import_resolver import resolve_repository_imports
from axiomtrace.symbols.scope_builder import build_repository_symbol_table


def _build_dfgs(
    src: bytes,
    *,
    rel_path: str = "app/dfg_mod.py",
    max_worklist_iterations: int | None = None,
) -> RepositoryDFGSet:
    limits = ResourceLimits()
    pr = PythonTreeSitterParser().parse_bytes("f_dfg", rel_path, src, limits)
    ir_mod = normalize_parse_result(pr, limits)
    doc = IRDocument(
        repo_id="repo_dfg",
        snapshot_id="snap_dfg",
        manifest_snapshot_id="snap_dfg",
        modules=(ir_mod,),
        completeness=ir_mod.completeness,
    )
    sym_tbl = build_repository_symbol_table(doc)
    imp_res = resolve_repository_imports(doc, sym_tbl)
    call_res = resolve_repository_calls(doc, sym_tbl, imp_res)
    cfg_set = build_repository_cfgs(doc, sym_tbl, source_by_file_id={"f_dfg": src})
    return build_repository_dfgs(
        cfg_set,
        doc,
        sym_tbl,
        call_result=call_res,
        max_worklist_iterations=max_worklist_iterations,
    )


@pytest.mark.unit
def test_reassignment_kills_prior_scalar_def_and_parameter_flows() -> None:
    src = b"def calc(a):\n    x = a + 1\n    x = 20\n    return x\n"
    dfg_set = _build_dfgs(src)
    assert validate_dfg_set(dfg_set) == []
    fn_dfg = next(d for d in dfg_set.function_dfgs if d.function_name == "calc")
    assert fn_dfg.converged is True

    ret_x_uses = [u for u in fn_dfg.uses if u.variable_name == "x"]
    assert len(ret_x_uses) == 1
    assert not ret_x_uses[0].is_potentially_unbound
    # Only the second definition (line 3: x = 20) must reach return x
    assert len(ret_x_uses[0].reaching_def_ids) == 1
    dmap = {d.def_id: d for d in fn_dfg.definitions}
    reaching_def = dmap[ret_x_uses[0].reaching_def_ids[0]]
    assert reaching_def.span.start_line == 3

    a_uses = [u for u in fn_dfg.uses if u.variable_name == "a"]
    assert len(a_uses) == 1
    assert a_uses[0].dependency_kind == DataFlowEdgeKind.DEFINITE_DEPENDENCY


@pytest.mark.unit
def test_branch_merge_loop_carried_and_potentially_unbound_references() -> None:
    src = (
        b"def flow(flag, items):\n"
        b"    total = 0\n"
        b"    if flag:\n"
        b"        choice = 1\n"
        b"        maybe = 5\n"
        b"    else:\n"
        b"        choice = 2\n"
        b"    for it in items:\n"
        b"        total = total + it\n"
        b"    out = choice + maybe + missing_name\n"
        b"    return total + out\n"
    )
    dfg_set = _build_dfgs(src)
    assert validate_dfg_set(dfg_set) == []
    fn_dfg = next(d for d in dfg_set.function_dfgs if d.function_name == "flow")

    # Branch merge: `choice` has two reaching defs (lines 4 and 7) -> POSSIBLE_DEPENDENCY
    choice_uses = [u for u in fn_dfg.uses if u.variable_name == "choice"]
    assert len(choice_uses) == 1
    assert len(choice_uses[0].reaching_def_ids) == 2
    assert choice_uses[0].dependency_kind == DataFlowEdgeKind.POSSIBLE_DEPENDENCY

    # Conditionally assigned `maybe` must flag potentially unbound
    maybe_uses = [u for u in fn_dfg.uses if u.variable_name == "maybe"]
    assert len(maybe_uses) == 1
    assert maybe_uses[0].is_potentially_unbound is True
    assert "maybe" in fn_dfg.potentially_unbound_variables

    # Completely undefined `missing_name` must produce UNRESOLVED_DEPENDENCY
    miss_uses = [u for u in fn_dfg.uses if u.variable_name == "missing_name"]
    assert len(miss_uses) == 1
    assert miss_uses[0].is_definitely_unbound is True
    assert miss_uses[0].dependency_kind == DataFlowEdgeKind.UNRESOLVED_DEPENDENCY

    # Loop-carried dependency: inside `total = total + it`, `total` sees both initial & loop def
    loop_total_uses = [
        u for u in fn_dfg.uses if u.variable_name == "total" and u.span.start_line == 9
    ]
    assert len(loop_total_uses) == 1
    assert len(loop_total_uses[0].reaching_def_ids) == 2


@pytest.mark.unit
def test_unknown_effects_aliasing_container_attr_global_closure_reflection_not_killed() -> None:
    src = (
        b"import json\n"
        b"g_state = 0\n"
        b"def outer(obj, xs):\n"
        b"    c_var = 1\n"
        b"    alias = xs\n"
        b"    xs[0] = 99\n"
        b"    xs.append(1)\n"
        b"    obj.balance = 50\n"
        b"    json.dumps(xs)\n"
        b"    ext_call(xs)\n"
        b"    dyn = getattr(obj, 'method')\n"
        b"    global g_state\n"
        b"    g_state = 2\n"
        b"    match obj:\n"
        b"        case _:\n"
        b"            pass\n"
        b"    def inner():\n"
        b"        nonlocal c_var\n"
        b"        c_var = 9\n"
        b"        return c_var\n"
        b"    return xs, obj, dyn, alias, inner\n"
    )
    dfg_set = _build_dfgs(src)
    assert validate_dfg_set(dfg_set) == []

    outer_dfg = next(d for d in dfg_set.function_dfgs if d.function_name == "outer")
    effect_kinds = {e.kind for e in outer_dfg.unknown_effects}
    assert {
        UnknownEffectKind.ALIASING,
        UnknownEffectKind.MUTABLE_CONTAINER,
        UnknownEffectKind.ATTRIBUTE_MUTATION,
        UnknownEffectKind.DYNAMIC_DISPATCH,
        UnknownEffectKind.EXTERNAL_CALL,
        UnknownEffectKind.REFLECTION,
        UnknownEffectKind.GLOBAL_STATE,
        UnknownEffectKind.UNSUPPORTED_CONSTRUCT,
    }.issubset(effect_kinds)

    # xs[0] = 99 must NOT kill parameter def `xs`
    xs_ret_use = [u for u in outer_dfg.uses if u.variable_name == "xs" and u.span.start_line == 21]
    assert xs_ret_use
    dmap = {d.def_id: d for d in outer_dfg.definitions}
    assert any(dmap[did].def_kind.value == "PARAMETER" for did in xs_ret_use[0].reaching_def_ids)

    inner_dfg = next(d for d in dfg_set.function_dfgs if d.function_name == "inner")
    assert any(e.kind == UnknownEffectKind.CLOSURE_MUTATION for e in inner_dfg.unknown_effects)


@pytest.mark.unit
def test_worklist_bound_exceeded_emits_incomplete_and_json_roundtrip() -> None:
    src = b"def m(x):\n    if x:\n        y = 1\n    else:\n        y = 2\n    return y\n"
    bounded = _build_dfgs(src, max_worklist_iterations=1)
    assert bounded.completeness == "INCOMPLETE"
    fn = next(d for d in bounded.function_dfgs if d.function_name == "m")
    assert fn.converged is False
    assert fn.completeness == "INCOMPLETE"
    assert validate_dfg_set(bounded) == []

    normal = _build_dfgs(src)
    payload = dfg_to_json(normal)
    assert dfg_from_json(payload) == normal
    assert payload == dfg_to_json(_build_dfgs(src))

    with pytest.raises(IRValidationError):
        dfg_from_json("{invalid")

    normal_fn = next(d for d in normal.function_dfgs if d.function_name == "m")
    bad_dup = normal_fn.model_copy(
        update={
            "dfg_id": normal_fn.dfg_id,
            "definitions": (normal_fn.definitions[0], normal_fn.definitions[0]),
        }
    )
    assert validate_function_dfg(bad_dup)

    # Exercise remaining validation & serialization negative checks
    from axiomtrace.dfg.models import UnknownEffectRecord

    bad_more = normal_fn.model_copy(
        update={
            "uses": (normal_fn.uses[0], normal_fn.uses[0]),
            "edges": (normal_fn.edges[0], normal_fn.edges[0]),
            "completeness": "COMPLETE",
            "converged": False,
        }
    )
    assert len(validate_function_dfg(bad_more)) >= 3
    bad_miss = normal_fn.model_copy(
        update={
            "edges": (
                normal_fn.edges[0].model_copy(
                    update={"source_def_id": "missing_d", "target_use_id": "missing_u"}
                ),
            ),
            "uses": (normal_fn.uses[0].model_copy(update={"reaching_def_ids": ("missing_d",)}),),
            "unknown_effects": (
                UnknownEffectRecord(
                    effect_id="ef_dup",
                    kind=UnknownEffectKind.ALIASING,
                    block_id=normal_fn.uses[0].block_id,
                    reason="test",
                ),
                UnknownEffectRecord(
                    effect_id="ef_dup",
                    kind=UnknownEffectKind.ALIASING,
                    block_id=normal_fn.uses[0].block_id,
                    reason="test",
                ),
            ),
        }
    )
    assert len(validate_function_dfg(bad_miss)) >= 4
    assert validate_dfg_set(normal.model_copy(update={"function_dfgs": (normal_fn, normal_fn)}))

    with pytest.raises(IRValidationError):
        dfg_from_json('{"schema_version": "bad.v0"}')
    with pytest.raises(IRValidationError):
        dfg_from_json('{"schema_version": "axiomtrace.dfg.v1", "repo_id": 123}')


@given(steps=st.integers(min_value=1, max_value=4))
@settings(max_examples=12, deadline=None)
def test_property_dfg_determinism_and_monotone_convergence(steps: int) -> None:
    lines = ["def seq_fn(seed):"]
    lines.append("    v = seed")
    for i in range(steps):
        lines.append(f"    v = v + {i}")
    lines.append("    return v")
    src = ("\n".join(lines) + "\n").encode("utf-8")

    s1 = _build_dfgs(src)
    s2 = _build_dfgs(src)
    assert validate_dfg_set(s1) == []
    assert dfg_to_json(s1) == dfg_to_json(s2)
    fn = next(d for d in s1.function_dfgs if d.function_name == "seq_fn")
    assert fn.converged is True
    assert not fn.potentially_unbound_variables
