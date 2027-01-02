"""TDD unit, adversarial, and property tests for M04.2 exceptional control flow."""

from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from axiomtrace.cfg.builder import build_repository_cfgs
from axiomtrace.cfg.models import CFGBlockKind, CFGEdgeKind, FunctionCFG, RepositoryCFGSet
from axiomtrace.cfg.serialization import cfg_to_json
from axiomtrace.cfg.validation import validate_cfg_set
from axiomtrace.core.limits import ResourceLimits
from axiomtrace.ir.nodes import IRDocument
from axiomtrace.ir.normalization import normalize_parse_result
from axiomtrace.parsing.python_parser import PythonTreeSitterParser
from axiomtrace.symbols.scope_builder import build_repository_symbol_table


def _build_cfgs(src: bytes, rel_path: str = "app/exc.py") -> RepositoryCFGSet:
    pr = PythonTreeSitterParser().parse_bytes("f_exc", rel_path, src, ResourceLimits())
    ir_mod = normalize_parse_result(pr, ResourceLimits())
    doc = IRDocument(
        repo_id="repo_exc",
        snapshot_id="snap_exc",
        manifest_snapshot_id="snap_exc",
        modules=(ir_mod,),
        completeness=ir_mod.completeness,
    )
    sym_tbl = build_repository_symbol_table(doc)
    return build_repository_cfgs(doc, sym_tbl, source_by_file_id={"f_exc": src})


def _blocks_containing(cfg: FunctionCFG, name: str) -> list[str]:
    return [
        b.block_id
        for b in cfg.blocks
        if any(name in st.defined_names or name in st.used_names for st in b.statements)
    ]


def _can_reach(cfg: FunctionCFG, start_id: str, target_id: str) -> bool:
    visited: set[str] = {start_id}
    queue = [start_id]
    while queue:
        cur = queue.pop(0)
        if cur == target_id:
            return True
        for e in cfg.edges:
            if e.source_block_id == cur and e.target_block_id not in visited:
                visited.add(e.target_block_id)
                queue.append(e.target_block_id)
    return False


@pytest.mark.unit
def test_try_except_else_finally_paths_and_exception_edges() -> None:
    src = (
        b"def process(flag):\n"
        b"    try:\n"
        b"        risky = do_step()\n"
        b"        if flag:\n"
        b"            raise ValueError('boom')\n"
        b"    except ValueError as err:\n"
        b"        handled = err\n"
        b"    else:\n"
        b"        ok_val = risky\n"
        b"    finally:\n"
        b"        cleanup = 1\n"
        b"    return cleanup\n"
    )
    cfg_set = _build_cfgs(src)
    assert validate_cfg_set(cfg_set) == []
    fn_cfg = next(c for c in cfg_set.function_cfgs if c.function_name == "process")

    # try/except/else/finally is supported: no UNSUPPORTED blocks expected
    assert not any(b.kind == CFGBlockKind.UNSUPPORTED for b in fn_cfg.blocks)
    assert fn_cfg.completeness == "COMPLETE"

    # Must have explicit EXCEPTION edge(s) into the except handler
    except_blocks = _blocks_containing(fn_cfg, "handled")
    cleanup_blocks = [
        b.block_id
        for b in fn_cfg.blocks
        if any("cleanup" in st.defined_names for st in b.statements)
    ]
    else_blocks = _blocks_containing(fn_cfg, "ok_val")
    assert len(except_blocks) == 1
    assert len(cleanup_blocks) >= 1
    assert len(else_blocks) == 1

    assert any(
        e.kind == CFGEdgeKind.EXCEPTION and _can_reach(fn_cfg, e.target_block_id, except_blocks[0])
        for e in fn_cfg.edges
    )
    # Normal try completion reaches else, and both else and except reach finally cleanup
    assert any(_can_reach(fn_cfg, else_blocks[0], cb) for cb in cleanup_blocks)
    assert any(_can_reach(fn_cfg, except_blocks[0], cb) for cb in cleanup_blocks)


@pytest.mark.unit
def test_return_break_continue_inside_try_execute_finally_before_abrupt_transfer() -> None:
    src = (
        b"def loop_try(items):\n"
        b"    out = 0\n"
        b"    for x in items:\n"
        b"        try:\n"
        b"            if x == 0:\n"
        b"                break\n"
        b"            if x < 0:\n"
        b"                continue\n"
        b"            if x == 42:\n"
        b"                return out\n"
        b"        finally:\n"
        b"            fin_flag = x\n"
        b"        out += x\n"
        b"    return out\n"
    )
    cfg_set = _build_cfgs(src)
    assert validate_cfg_set(cfg_set) == []
    fn_cfg = next(c for c in cfg_set.function_cfgs if c.function_name == "loop_try")
    assert not any(b.kind == CFGBlockKind.UNSUPPORTED for b in fn_cfg.blocks)

    fin_blocks = _blocks_containing(fn_cfg, "fin_flag")
    assert len(fin_blocks) >= 1
    loop_hdr = next(b for b in fn_cfg.blocks if b.kind == CFGBlockKind.LOOP_HEADER)
    loop_exit = next(
        b for b in fn_cfg.blocks if b.kind == CFGBlockKind.MERGE and "for_exit" in b.label
    )

    # Every abrupt transfer originating inside try must pass through finally before exit/break/continue
    brk_blocks = [
        b for b in fn_cfg.blocks if b.kind == CFGBlockKind.ABRUPT_EXIT and b.label == "break"
    ]
    cont_blocks = [
        b for b in fn_cfg.blocks if b.kind == CFGBlockKind.ABRUPT_EXIT and b.label == "continue"
    ]
    early_rets = [
        b
        for b in fn_cfg.blocks
        if b.kind == CFGBlockKind.ABRUPT_EXIT
        and b.label == "return"
        and any("out" in st.used_names for st in b.statements)
    ]
    assert brk_blocks and cont_blocks and len(early_rets) == 2

    # Break must reach finally and from there (or via finally abrupt copy) reach loop_exit
    assert any(_can_reach(fn_cfg, brk_blocks[0].block_id, fb) for fb in fin_blocks)
    assert any(_can_reach(fn_cfg, fb, loop_exit.block_id) for fb in fin_blocks)
    # Continue must reach finally and then loop_hdr
    assert any(_can_reach(fn_cfg, cont_blocks[0].block_id, fb) for fb in fin_blocks)
    assert any(_can_reach(fn_cfg, fb, loop_hdr.block_id) for fb in fin_blocks)
    # Early return inside try (`return out`) must reach finally before reaching function exit
    first_ret = min(early_rets, key=lambda b: b.span.start_line if b.span else 999)
    assert any(_can_reach(fn_cfg, first_ret.block_id, fb) for fb in fin_blocks)


@pytest.mark.unit
def test_nested_try_handlers_and_conservative_context_manager_async_generator() -> None:
    src = (
        b"def nested_handlers(a):\n"
        b"    try:\n"
        b"        try:\n"
        b"            inner = risky_call(a)\n"
        b"        except KeyError:\n"
        b"            raise RuntimeError('rethrow')\n"
        b"    except Exception:\n"
        b"        outer_caught = True\n"
        b"    finally:\n"
        b"        outer_fin = 1\n"
        b"    return outer_fin\n"
        b"\n"
        b"async def async_and_with(lock, items):\n"
        b"    with lock:\n"
        b"        yield items\n"
    )
    cfg_set = _build_cfgs(src)
    assert validate_cfg_set(cfg_set) == []

    nested_cfg = next(c for c in cfg_set.function_cfgs if c.function_name == "nested_handlers")
    outer_caught = _blocks_containing(nested_cfg, "outer_caught")
    outer_fin = _blocks_containing(nested_cfg, "outer_fin")
    assert outer_caught and outer_fin
    assert any(
        e.kind == CFGEdgeKind.EXCEPTION
        and _can_reach(nested_cfg, e.target_block_id, outer_caught[0])
        for e in nested_cfg.edges
    )
    assert any(_can_reach(nested_cfg, outer_caught[0], fbid) for fbid in outer_fin)

    async_cfg = next(c for c in cfg_set.function_cfgs if c.function_name == "async_and_with")
    assert any(b.kind == CFGBlockKind.UNSUPPORTED for b in async_cfg.blocks)
    assert async_cfg.completeness == "PARTIAL"
    assert any(u for u in async_cfg.unsupported_constructs)


@given(depth=st.integers(min_value=1, max_value=3))
@settings(max_examples=12, deadline=None)
def test_property_nested_try_finally_valid_and_deterministic(depth: int) -> None:
    lines = ["def prop_try(x):"]
    for d in range(depth):
        pad = "    " * (d + 1)
        lines.append(f"{pad}try:")
        lines.append(f"{pad}    step_{d} = x + {d}")
    deep_pad = "    " * (depth + 1)
    lines.append(f"{deep_pad}if x < 0:")
    lines.append(f"{deep_pad}    raise ValueError('neg')")
    for d in reversed(range(depth)):
        pad = "    " * (d + 1)
        lines.append(f"{pad}except Exception:")
        lines.append(f"{pad}    err_{d} = -1")
        lines.append(f"{pad}finally:")
        lines.append(f"{pad}    fin_{d} = 1")
    lines.append("    return x")
    src = ("\n".join(lines) + "\n").encode("utf-8")

    s1 = _build_cfgs(src)
    s2 = _build_cfgs(src)
    assert validate_cfg_set(s1) == []
    assert cfg_to_json(s1) == cfg_to_json(s2)
    fn_cfg = next(c for c in s1.function_cfgs if c.function_name == "prop_try")
    assert not any(b.kind == CFGBlockKind.UNSUPPORTED for b in fn_cfg.blocks)
    assert any(e.kind == CFGEdgeKind.EXCEPTION for e in fn_cfg.edges)


@pytest.mark.unit
def test_bare_except_tuple_except_no_source_bytes_and_finally_depth_bound() -> None:
    src = (
        b"def bare_and_no_src(flag):\n"
        b"    try:\n"
        b"        x = 1\n"
        b"    except (ValueError, KeyError) as err:\n"
        b"        x = err\n"
        b"    except:\n"
        b"        x = 0\n"
        b"    finally:\n"
        b"        done = True\n"
        b"    return x if done else 0\n"
    )
    pr = PythonTreeSitterParser().parse_bytes("f_bare", "app/bare.py", src, ResourceLimits())
    ir_mod = normalize_parse_result(pr, ResourceLimits())
    doc = IRDocument(
        repo_id="repo_exc",
        snapshot_id="snap_exc",
        manifest_snapshot_id="snap_exc",
        modules=(ir_mod,),
        completeness=ir_mod.completeness,
    )
    sym_tbl = build_repository_symbol_table(doc)
    cfg_set = build_repository_cfgs(doc, sym_tbl, source_by_file_id=None)
    assert validate_cfg_set(cfg_set) == []
    fn = next(c for c in cfg_set.function_cfgs if c.function_name == "bare_and_no_src")
    # Bare except catches all, so no unmatched_exception escape edge needed
    assert not any(e.label == "unmatched_exception" for e in fn.edges)

    # Exceed _MAX_FINALLY_UNWIND_DEPTH (7 nested try/finally blocks with return)
    lines = ["def deep_finally():"]
    for d in range(7):
        pad = "    " * (d + 1)
        lines.append(f"{pad}try:")
        lines.append(f"{pad}    a_{d} = {d}")
    lines.append("    " * 8 + "return 1")
    for d in reversed(range(7)):
        pad = "    " * (d + 1)
        lines.append(f"{pad}finally:")
        lines.append(f"{pad}    c_{d} = {d}")
    deep_src = ("\n".join(lines) + "\n").encode("utf-8")
    deep_set = _build_cfgs(deep_src, rel_path="app/deep.py")
    assert validate_cfg_set(deep_set) == []
    deep_fn = next(c for c in deep_set.function_cfgs if c.function_name == "deep_finally")
    assert any("finally_unwind_depth_exceeded" in u for u in deep_fn.unsupported_constructs)
    assert deep_fn.completeness == "PARTIAL"
