"""TDD unit, security, and Tier 5 coverage tests for M04.7 FastAPI workflow discovery."""

from __future__ import annotations

from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from axiomtrace.core.limits import ResourceLimits
from axiomtrace.coverage.graph_symbol_coverage import compute_tier5_workflow_coverage
from axiomtrace.coverage.models import CoverageStatus
from axiomtrace.ir.nodes import IRDocument, IRModule
from axiomtrace.ir.normalization import normalize_parse_result
from axiomtrace.parsing.python_parser import PythonTreeSitterParser
from axiomtrace.pipeline import run_graph_pipeline
from axiomtrace.symbols.call_resolver import resolve_repository_calls
from axiomtrace.symbols.import_resolver import resolve_repository_imports
from axiomtrace.symbols.scope_builder import build_repository_symbol_table
from axiomtrace.workflows.fastapi_extractor import (
    WorkflowUncertaintyKind,
    discover_fastapi_workflows,
)
from axiomtrace.workflows.models import FastAPIWorkflowResult


def _discover(files: dict[str, bytes]) -> FastAPIWorkflowResult:
    parser = PythonTreeSitterParser()
    limits = ResourceLimits()
    mods: list[IRModule] = []
    src_map: dict[str, bytes] = {}
    for idx, (rel_path, content) in enumerate(sorted(files.items())):
        fid = f"f_wf_{idx}"
        src_map[fid] = content
        pr = parser.parse_bytes(fid, rel_path, content, limits)
        mods.append(normalize_parse_result(pr, limits))

    doc = IRDocument(
        repo_id="repo_wf",
        snapshot_id="snap_wf",
        manifest_snapshot_id="snap_wf",
        modules=tuple(mods),
        completeness="COMPLETE",
    )
    sym_tbl = build_repository_symbol_table(doc, source_by_file_id=src_map)
    imp_res = resolve_repository_imports(doc, sym_tbl, source_by_file_id=src_map)
    call_res = resolve_repository_calls(doc, sym_tbl, imp_res, source_by_file_id=src_map)
    return discover_fastapi_workflows(
        doc,
        sym_tbl,
        call_res,
        import_result=imp_res,
        source_by_file_id=src_map,
    )


@pytest.mark.unit
def test_multi_file_fastapi_router_depends_and_cross_file_workflow_graph() -> None:
    files = {
        "app/__init__.py": b"",
        "app/auth.py": (
            b"def get_current_user(token: str):\n    return {'sub': token, 'tenant_id': 't1'}\n"
        ),
        "app/services.py": (
            b"def reserve_inventory(sku: str, qty: int):\n"
            b"    return {'reserved': qty}\n"
            b"def capture_payment(order_id: str):\n"
            b"    return {'captured': order_id}\n"
        ),
        "app/orders_router.py": (
            b"from fastapi import APIRouter, Depends\n"
            b"from app.auth import get_current_user\n"
            b"from app.services import reserve_inventory, capture_payment\n"
            b"router = APIRouter(prefix='/orders', dependencies=[Depends(get_current_user)])\n"
            b"@router.post('/{order_id}/confirm')\n"
            b"async def confirm_order(\n"
            b"    order_id: str,\n"
            b"    user=Depends(get_current_user),\n"
            b"):\n"
            b"    reserve_inventory(order_id, 1)\n"
            b"    return capture_payment(order_id)\n"
        ),
        "app/main.py": (
            b"from fastapi import FastAPI\n"
            b"from app.orders_router import router as orders_router\n"
            b"app = FastAPI()\n"
            b"app.include_router(orders_router, prefix='/api/v1')\n"
            b"@app.get('/health')\n"
            b"def healthcheck():\n"
            b"    return {'ok': True}\n"
        ),
    }
    wf = _discover(files)
    routes = {(e.http_method, e.full_path): e for e in wf.entrypoints}
    assert ("POST", "/api/v1/orders/{order_id}/confirm") in routes
    assert ("GET", "/health") in routes

    confirm_ep = routes[("POST", "/api/v1/orders/{order_id}/confirm")]
    assert confirm_ep.handler_qualified_name == "app.orders_router.confirm_order"
    assert "app.auth.get_current_user" in confirm_ep.resolved_dependency_targets
    assert confirm_ep.invariant_verified is False

    # Cross-file workflow steps must reach reserve_inventory and capture_payment
    assert {
        "app.services.reserve_inventory",
        "app.services.capture_payment",
    }.issubset(set(confirm_ep.reachable_service_qualified_names))

    t5 = compute_tier5_workflow_coverage(wf)
    assert t5.implemented is True
    assert t5.discovered_entrypoints == 2
    assert t5.mapped_workflows == 2
    assert t5.status == CoverageStatus.COMPLETE_COVERAGE


@pytest.mark.unit
def test_dynamic_routes_middleware_external_db_and_no_code_execution(tmp_path: Path) -> None:
    sentinel = tmp_path / "EXECUTED.txt"
    app_py = (
        f"import os, json\n"
        f"from fastapi import FastAPI, Depends\n"
        f"from pathlib import Path\n"
        f"Path({str(sentinel)!r}).write_text('pwned')\n"
        f"app = FastAPI()\n"
        f"app.add_middleware(object)\n"
        f"PREFIX = os.getenv('PREFIX', '/v1')\n"
        f"@app.post(f'{{PREFIX}}/pay')\n"
        f"def pay(session=Depends(missing_auth_dep)):\n"
        f"    return json.dumps({{'ok': True}})\n"
    ).encode()

    (tmp_path / "main.py").write_bytes(app_py)
    res = run_graph_pipeline(tmp_path)
    # Static analysis must NEVER execute module top-level code
    assert not sentinel.exists()

    assert res.workflow_result is not None
    ukinds = {u.kind for u in res.workflow_result.uncertainties}
    assert {
        WorkflowUncertaintyKind.MIDDLEWARE_UNMODELED,
        WorkflowUncertaintyKind.DYNAMIC_ROUTE_PATH,
        WorkflowUncertaintyKind.UNRESOLVED_DEPENDENCY,
        WorkflowUncertaintyKind.EXTERNAL_OR_DB_EFFECT,
    }.issubset(ukinds)
    assert res.tier5_coverage.implemented is True
    assert res.tier5_coverage.denominator_uncertain is True
    assert res.tier5_coverage.status == CoverageStatus.DENOMINATOR_UNCERTAIN


@given(n_routes=st.integers(min_value=1, max_value=3))
@settings(max_examples=8, deadline=None)
def test_property_workflow_discovery_determinism(n_routes: int) -> None:
    lines = ["from fastapi import FastAPI", "app = FastAPI()"]
    for i in range(n_routes):
        lines.append(f"@app.get('/items/{i}')")
        lines.append(f"def ep_{i}():")
        lines.append(f"    return {i}")
    src = ("\n".join(lines) + "\n").encode("utf-8")
    r1 = _discover({"api.py": src})
    r2 = _discover({"api.py": src})
    assert r1.model_dump(mode="json") == r2.model_dump(mode="json")
    assert len(r1.entrypoints) == n_routes


@pytest.mark.unit
def test_module_import_middleware_decorator_dynamic_prefix_depth_and_tier5_states() -> None:
    files = {
        "guards.py": b"def check_perm(t: str):\n    return True\n",
        "chain.py": b"def leaf(v):\n    return v\ndef mid(v):\n    return leaf(v)\n",
        "sub.py": (
            b"import fastapi\n"
            b"from chain import mid\n"
            b"from guards import check_perm\n"
            b"dyn_pref = '/dyn'\n"
            b"r = fastapi.APIRouter(prefix=dyn_pref, dependencies=[fastapi.Depends(check_perm)])\n"
            b"@r.api_route(path='/do', dependencies=[fastapi.Depends(check_perm)])\n"
            b"def do_action(dep=fastapi.Depends(unres_dep)):\n"
            b"    return mid(1)\n"
        ),
        "entry.py": (
            b"import fastapi as fa\n"
            b"from sub import r\n"
            b"app = fa.FastAPI()\n"
            b"app.include_router(router=r, prefix='/ok', dependencies=[fa.Depends('dyn_dep')])\n"
            b"app.include_router(unknown_router)\n"
            b"@app.middleware('http')\n"
            b"async def log_req(req, call_next):\n"
            b"    return await call_next(req)\n"
            b"@mystery_router.get('/ghost')\n"
            b"def ghost():\n"
            b"    return 1\n"
        ),
    }
    parser = PythonTreeSitterParser()
    limits = ResourceLimits()
    mods = []
    src_map = {}
    for idx, (rp, content) in enumerate(sorted(files.items())):
        fid = f"f_extra_{idx}"
        src_map[fid] = content
        mods.append(normalize_parse_result(parser.parse_bytes(fid, rp, content, limits), limits))
    doc = IRDocument(
        repo_id="r",
        snapshot_id="s",
        manifest_snapshot_id="s",
        modules=tuple(mods),
        completeness="COMPLETE",
    )
    sym_tbl = build_repository_symbol_table(doc, source_by_file_id=src_map)
    imp_res = resolve_repository_imports(doc, sym_tbl, source_by_file_id=src_map)
    call_res = resolve_repository_calls(doc, sym_tbl, imp_res, source_by_file_id=src_map)
    wf = discover_fastapi_workflows(
        doc, sym_tbl, call_res, import_result=imp_res, source_by_file_id=src_map, max_call_depth=1
    )

    ukinds = {u.kind for u in wf.uncertainties}
    assert WorkflowUncertaintyKind.DYNAMIC_DECORATOR in ukinds
    assert WorkflowUncertaintyKind.DYNAMIC_ROUTER in ukinds
    assert WorkflowUncertaintyKind.MIDDLEWARE_UNMODELED in ukinds
    assert WorkflowUncertaintyKind.INCOMPLETE_CALL_GRAPH in ukinds

    # Check Tier 5 edge states: NOT_IMPLEMENTED (None), INCOMPLETE_COVERAGE (unresolved dep without dynamic route), DENOMINATOR_UNCERTAIN
    assert compute_tier5_workflow_coverage(None).status == CoverageStatus.NOT_IMPLEMENTED
    no_dyn_wf = wf.model_copy(
        update={
            "uncertainties": tuple(
                u
                for u in wf.uncertainties
                if u.kind
                not in {
                    WorkflowUncertaintyKind.DYNAMIC_ROUTE_PATH,
                    WorkflowUncertaintyKind.DYNAMIC_DECORATOR,
                    WorkflowUncertaintyKind.DYNAMIC_ROUTER,
                }
            )
        }
    )
    t5_incomp = compute_tier5_workflow_coverage(no_dyn_wf)
    assert t5_incomp.status == CoverageStatus.INCOMPLETE_COVERAGE
    assert (
        compute_tier5_workflow_coverage(no_dyn_wf, discovery_incomplete=True).status
        == CoverageStatus.DENOMINATOR_UNCERTAIN
    )
    empty_unc = compute_tier5_workflow_coverage(
        wf.model_copy(
            update={"entrypoints": (), "unmapped_route_candidates": 0, "completeness": "INCOMPLETE"}
        )
    )
    assert empty_unc.status == CoverageStatus.DENOMINATOR_UNCERTAIN

    # Exercise star import, dynamic include_router prefix, and source_by_file_id=None
    star_files = {
        "star_r.py": b"from fastapi import *\nr2 = APIRouter(prefix='/p')\n@r2.get('/s')\ndef s_fn():\n    return 1\n",
        "star_main.py": b"from fastapi import *\nfrom star_r import r2\na2 = FastAPI()\npfx = '/x'\na2.include_router(r2, prefix=pfx)\n",
    }
    star_mods = []
    for i, (rp, c) in enumerate(sorted(star_files.items())):
        star_mods.append(
            normalize_parse_result(parser.parse_bytes(f"fs_{i}", rp, c, limits), limits)
        )
    star_doc = IRDocument(
        repo_id="r",
        snapshot_id="s",
        manifest_snapshot_id="s",
        modules=tuple(star_mods),
        completeness="COMPLETE",
    )
    star_sym = build_repository_symbol_table(star_doc)
    star_imp = resolve_repository_imports(star_doc, star_sym)
    star_call = resolve_repository_calls(star_doc, star_sym, star_imp)
    star_wf = discover_fastapi_workflows(
        star_doc, star_sym, star_call, import_result=star_imp, source_by_file_id=None
    )
    assert any(u.kind == WorkflowUncertaintyKind.DYNAMIC_ROUTE_PATH for u in star_wf.uncertainties)
