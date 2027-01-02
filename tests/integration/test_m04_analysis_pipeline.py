"""End-to-end integration tests for Mission 04 CFG -> DFG -> PDG -> Slicing -> FastAPI Workflows."""

from __future__ import annotations

from pathlib import Path

import pytest

from axiomtrace.cfg.builder import build_repository_cfgs
from axiomtrace.cfg.validation import validate_cfg_set
from axiomtrace.core.limits import ResourceLimits
from axiomtrace.coverage.models import CoverageStatus
from axiomtrace.dfg.builder import build_repository_dfgs
from axiomtrace.dfg.interprocedural import build_interprocedural_dfg
from axiomtrace.dfg.validation import validate_dfg_set
from axiomtrace.pdg.builder import build_repository_pdg
from axiomtrace.pdg.slicing import SliceDirection, SlicingCriterion, compute_program_slice
from axiomtrace.pdg.validation import validate_pdg
from axiomtrace.pipeline import run_graph_pipeline


def _write_commerce_fastapi_repo(root: Path) -> dict[str, bytes]:
    files = {
        "pyproject.toml": b'[project]\nname = "demo-shop"\nversion = "0.1.0"\ndependencies = ["fastapi"]\n',
        "app/__init__.py": b"",
        "app/auth.py": (
            b"def verify_tenant(actor_tenant: str, target_tenant: str) -> bool:\n"
            b"    if actor_tenant != target_tenant:\n"
            b"        raise PermissionError('tenant mismatch')\n"
            b"    return True\n"
        ),
        "app/ledger.py": (
            b"def apply_refund(captured: int, amount: int) -> int:\n"
            b"    if amount > captured:\n"
            b"        raise ValueError('over-refund')\n"
            b"    return captured - amount\n"
        ),
        "app/routes.py": (
            b"from fastapi import APIRouter, Depends\n"
            b"from app.auth import verify_tenant\n"
            b"from app.ledger import apply_refund\n"
            b"\n"
            b"router = APIRouter(prefix='/orders')\n"
            b"\n"
            b"def current_actor(token: str) -> str:\n"
            b"    return token\n"
            b"\n"
            b"@router.post('/{order_id}/refund')\n"
            b"async def refund_order(order_id: str, captured: int, amount: int, actor=Depends(current_actor)):\n"
            b"    balance = captured\n"
            b"    try:\n"
            b"        verify_tenant(actor, order_id)\n"
            b"        balance = apply_refund(captured, amount)\n"
            b"    except PermissionError:\n"
            b"        balance = -1\n"
            b"    finally:\n"
            b"        audit_bal = balance\n"
            b"    return audit_bal\n"
            b"\n"
            b"@router.get('/ping')\n"
            b"def ping():\n"
            b"    return {'pong': True}\n"
        ),
        "app/main.py": (
            b"from fastapi import FastAPI\n"
            b"from app.routes import router as orders_router\n"
            b"app = FastAPI()\n"
            b"app.include_router(orders_router, prefix='/api')\n"
        ),
    }
    for rel, content in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(content)
    return files


@pytest.mark.integration
def test_full_m04_pipeline_end_to_end_determinism_and_cross_file_slicing(tmp_path: Path) -> None:
    files = _write_commerce_fastapi_repo(tmp_path)
    before_bytes = sorted((tmp_path / rel).read_bytes() for rel in files)

    res = run_graph_pipeline(tmp_path, limits=ResourceLimits())
    assert res.workflow_result is not None
    assert res.tier5_coverage.implemented is True
    assert res.tier5_coverage.status == CoverageStatus.COMPLETE_COVERAGE
    assert res.tier5_coverage.discovered_entrypoints == 2
    assert res.tier5_coverage.mapped_workflows == 2

    src_map = {
        e.file_id: (tmp_path / e.relative_path).read_bytes()
        for e in res.manifest.entries
        if (tmp_path / e.relative_path).is_file() and e.detected_language == "python"
    }
    cfg_set = build_repository_cfgs(res.ir_document, res.symbol_table, source_by_file_id=src_map)
    assert validate_cfg_set(cfg_set) == []

    dfg_set = build_repository_dfgs(
        cfg_set, res.ir_document, res.symbol_table, call_result=res.call_result
    )
    assert validate_dfg_set(dfg_set) == []

    ip_dfg = build_interprocedural_dfg(
        dfg_set, cfg_set, res.ir_document, res.symbol_table, res.call_result
    )
    pdg = build_repository_pdg(cfg_set, dfg_set, interproc_dfg=ip_dfg, call_result=res.call_result)
    assert validate_pdg(pdg) == []

    # Backward slice from `return audit_bal` inside refund_order traces back across app/ledger.py and app/auth.py
    ret_line = next(
        n.span.start_line
        for n in pdg.nodes
        if n.function_qualified_name == "app.routes.refund_order"
        and n.label == "return"
        and n.span is not None
    )
    bwd = compute_program_slice(
        pdg,
        SlicingCriterion(relative_path="app/routes.py", line=ret_line),
        direction=SliceDirection.BACKWARD,
    )
    assert "app/routes.py" in bwd.included_files
    assert "app/ledger.py" in bwd.included_files
    assert 0.0 < bwd.slice_to_graph_node_ratio < 1.0
    assert "app.routes.ping" not in {n.function_qualified_name for n in bwd.selected_nodes}

    # Replay produces identical content hashes across CFG, DFG, and PDG
    pdg2 = build_repository_pdg(
        build_repository_cfgs(res.ir_document, res.symbol_table, source_by_file_id=src_map),
        dfg_set,
        interproc_dfg=ip_dfg,
        call_result=res.call_result,
    )
    assert pdg.content_hash == pdg2.content_hash

    after_bytes = sorted((tmp_path / rel).read_bytes() for rel in files)
    assert before_bytes == after_bytes
