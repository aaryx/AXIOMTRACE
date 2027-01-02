"""Reproducible seeded performance baseline for Mission 04 CFG/DFG/PDG/Slicing/Workflows."""

from __future__ import annotations

import importlib.metadata
import json
import platform
import random
import sys
import tempfile
import time
import tracemalloc
from pathlib import Path

import pydantic

from axiomtrace.cfg.builder import build_repository_cfgs
from axiomtrace.core.limits import ResourceLimits
from axiomtrace.dfg.builder import build_repository_dfgs
from axiomtrace.dfg.interprocedural import build_interprocedural_dfg
from axiomtrace.ingestion.repository import ingest_repository
from axiomtrace.inventory.models import FileStatus
from axiomtrace.inventory.scanner import build_source_inventory
from axiomtrace.ir.nodes import IRDocument, IRModule
from axiomtrace.ir.normalization import normalize_parse_result
from axiomtrace.parsing.registry import ParserRegistry
from axiomtrace.pdg.builder import build_repository_pdg
from axiomtrace.pdg.slicing import SliceDirection, SlicingCriterion, compute_program_slice
from axiomtrace.symbols.call_resolver import resolve_repository_calls
from axiomtrace.symbols.import_resolver import resolve_repository_imports
from axiomtrace.symbols.scope_builder import build_repository_symbol_table
from axiomtrace.workflows.fastapi_extractor import discover_fastapi_workflows


def _generate_seeded_fastapi_repo(root: Path, module_count: int, seed: int) -> int:
    rng = random.Random(seed + module_count)  # noqa: S311
    total_bytes = 0
    app_dir = root / "svc"
    app_dir.mkdir(parents=True, exist_ok=True)
    init_b = b'"""Seeded M04 benchmark package."""\n'
    (app_dir / "__init__.py").write_bytes(init_b)
    total_bytes += len(init_b)

    for idx in range(module_count):
        const_val = rng.randint(2, 50)
        if idx == 0:
            imp_stmt = "def base_op(x: int) -> int:\n    return x + 1\n"
            call_expr = "base_op(val)"
        else:
            imp_stmt = f"from svc.mod_{idx - 1} import op_{idx - 1}\n"
            call_expr = f"op_{idx - 1}(val)"
        src = (
            f"{imp_stmt}"
            f"from fastapi import APIRouter\n"
            f"router_{idx} = APIRouter(prefix='/m{idx}')\n"
            f"def op_{idx}(val: int) -> int:\n"
            f"    acc = {call_expr}\n"
            f"    if val > {const_val}:\n"
            f"        acc += val\n"
            f"    else:\n"
            f"        acc -= 1\n"
            f"    return acc\n"
            f"@router_{idx}.post('/run')\n"
            f"def ep_{idx}(amount: int) -> int:\n"
            f"    try:\n"
            f"        res = op_{idx}(amount)\n"
            f"    except ValueError:\n"
            f"        res = -1\n"
            f"    finally:\n"
            f"        out = res\n"
            f"    return out\n"
        ).encode()
        (app_dir / f"mod_{idx}.py").write_bytes(src)
        total_bytes += len(src)

    main_lines = ["from fastapi import FastAPI"]
    for idx in range(module_count):
        main_lines.append(f"from svc.mod_{idx} import router_{idx}")
    main_lines.append("app = FastAPI()")
    for idx in range(module_count):
        main_lines.append(f"app.include_router(router_{idx}, prefix='/api')")
    main_b = ("\n".join(main_lines) + "\n").encode("utf-8")
    (app_dir / "main.py").write_bytes(main_b)
    total_bytes += len(main_b)
    return total_bytes


def measure_scale(module_count: int, repeats: int = 3, seed: int = 20270102) -> dict[str, object]:
    """Run repeated seeded Mission 04 measurements and return averaged stage latencies & counts."""
    limits = ResourceLimits()
    py_parser = ParserRegistry.default().get("python")
    assert py_parser is not None  # noqa: S101

    timings: dict[str, list[float]] = {
        k: [] for k in ("cfg", "dfg", "interproc", "pdg", "slice_bwd", "slice_fwd", "workflows")
    }
    peaks: list[int] = []
    counts: dict[str, object] = {}

    with tempfile.TemporaryDirectory() as td:
        repo = Path(td) / f"repo_{module_count}"
        total_bytes = _generate_seeded_fastapi_repo(repo, module_count, seed)

        for _ in range(repeats):
            ing = ingest_repository(repo, limits=limits)
            manifest = build_source_inventory(ing)
            content_by_rel = {
                r.relative_path: r.content for r in ing.discovered_entries if r.content is not None
            }
            src_map: dict[str, bytes] = {}
            ir_modules: list[IRModule] = []
            for entry in manifest.entries:
                if entry.detected_language == "python" and entry.status == FileStatus.ELIGIBLE:
                    raw = content_by_rel[entry.relative_path]
                    src_map[entry.file_id] = raw
                    pr = py_parser.parse_bytes(entry.file_id, entry.relative_path, raw, limits)
                    ir_modules.append(normalize_parse_result(pr, limits))

            ir_doc = IRDocument(
                repo_id=manifest.repo_id,
                snapshot_id=manifest.snapshot_id,
                manifest_snapshot_id=manifest.snapshot_id,
                modules=tuple(ir_modules),
                completeness="COMPLETE",
            )
            sym_tbl = build_repository_symbol_table(ir_doc, source_by_file_id=src_map)
            imp_res = resolve_repository_imports(ir_doc, sym_tbl, source_by_file_id=src_map)
            call_res = resolve_repository_calls(ir_doc, sym_tbl, imp_res, source_by_file_id=src_map)

            tracemalloc.start()

            t0 = time.perf_counter()
            cfg_set = build_repository_cfgs(ir_doc, sym_tbl, source_by_file_id=src_map)
            t1 = time.perf_counter()
            dfg_set = build_repository_dfgs(cfg_set, ir_doc, sym_tbl, call_result=call_res)
            t2 = time.perf_counter()
            ip_dfg = build_interprocedural_dfg(dfg_set, cfg_set, ir_doc, sym_tbl, call_res)
            t3 = time.perf_counter()
            pdg = build_repository_pdg(cfg_set, dfg_set, interproc_dfg=ip_dfg, call_result=call_res)
            t4 = time.perf_counter()

            crit = SlicingCriterion(
                function_qualified_name=f"svc.mod_{module_count - 1}.ep_{module_count - 1}"
            )
            bwd = compute_program_slice(pdg, crit, direction=SliceDirection.BACKWARD)
            t5 = time.perf_counter()
            fwd = compute_program_slice(
                pdg,
                SlicingCriterion(function_qualified_name="svc.mod_0.ep_0"),
                direction=SliceDirection.FORWARD,
            )
            t6 = time.perf_counter()
            wf_res = discover_fastapi_workflows(
                ir_doc, sym_tbl, call_res, import_result=imp_res, source_by_file_id=src_map
            )
            t7 = time.perf_counter()

            _, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()

            timings["cfg"].append(t1 - t0)
            timings["dfg"].append(t2 - t1)
            timings["interproc"].append(t3 - t2)
            timings["pdg"].append(t4 - t3)
            timings["slice_bwd"].append(t5 - t4)
            timings["slice_fwd"].append(t6 - t5)
            timings["workflows"].append(t7 - t6)
            peaks.append(peak)
            counts = {
                "python_files": len(ir_modules),
                "source_bytes": total_bytes,
                "cfgs": len(cfg_set.function_cfgs),
                "cfg_blocks": sum(len(c.blocks) for c in cfg_set.function_cfgs),
                "dfg_edges": sum(len(d.edges) for d in dfg_set.function_dfgs),
                "interproc_edges": len(ip_dfg.edges),
                "pdg_nodes": len(pdg.nodes),
                "pdg_edges": len(pdg.edges),
                "bwd_slice_nodes": len(bwd.selected_nodes),
                "bwd_slice_ratio": round(bwd.slice_to_graph_node_ratio, 4),
                "fwd_slice_nodes": len(fwd.selected_nodes),
                "fwd_slice_ratio": round(fwd.slice_to_graph_node_ratio, 4),
                "fastapi_entrypoints": len(wf_res.entrypoints),
            }

    return {
        "scale_modules": module_count,
        "repeats": repeats,
        **counts,
        **{f"{k}_ms_avg": round((sum(v) / len(v)) * 1000, 3) for k, v in timings.items()},
        "peak_memory_kib": round(max(peaks) / 1024, 2),
    }


def main() -> None:
    report = {
        "environment": {
            "python_version": sys.version.split()[0],
            "os": platform.platform(),
            "machine": platform.machine(),
            "processor": platform.processor(),
            "pydantic_version": pydantic.__version__,
            "tree_sitter_version": importlib.metadata.version("tree-sitter"),
        },
        "benchmarks": [measure_scale(n, repeats=3) for n in (10, 25, 50)],
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
