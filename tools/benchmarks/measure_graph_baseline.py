"""Reproducible seeded performance baseline for Mission 03 symbol, import, call, and graph pipeline."""

from __future__ import annotations

import importlib.metadata
import platform
import random
import sys
import tempfile
import time
import tracemalloc
from pathlib import Path

import pydantic

from axiomtrace.core.limits import ResourceLimits
from axiomtrace.graphs.models import EdgeCertainty
from axiomtrace.graphs.rustworkx_provider import RustworkxProgramGraphProvider
from axiomtrace.ingestion.repository import ingest_repository
from axiomtrace.inventory.models import FileStatus
from axiomtrace.inventory.scanner import build_source_inventory
from axiomtrace.ir.nodes import IRDocument, IRModule
from axiomtrace.ir.normalization import normalize_parse_result
from axiomtrace.parsing.registry import ParserRegistry
from axiomtrace.symbols.call_resolver import resolve_repository_calls
from axiomtrace.symbols.import_resolver import resolve_repository_imports
from axiomtrace.symbols.scope_builder import build_repository_symbol_table


def _generate_seeded_repo(root: Path, file_count: int, seed: int) -> int:
    rng = random.Random(seed + file_count)  # noqa: S311
    total_bytes = 0
    pkg_dir = root / "app"
    pkg_dir.mkdir(parents=True, exist_ok=True)
    init_bytes = b'"""Generated package."""\n'
    (pkg_dir / "__init__.py").write_bytes(init_bytes)
    total_bytes += len(init_bytes)

    for idx in range(file_count):
        prev_idx = max(0, idx - 1)
        const_val = rng.randint(10, 999)
        if idx == 0:
            imp_line = "def shared_0(x: int) -> int:\n    return x + 1\n"
            call_line = "        return shared_0(val)\n"
        else:
            imp_line = f"from app.mod_{prev_idx} import Svc{prev_idx}, fn_{prev_idx}\n"
            call_line = f"        return fn_{prev_idx}(val) + self.helper(val)\n"
        src = (
            f"{imp_line}"
            f"class Svc{idx}:\n"
            f"    def helper(self, v: int) -> int:\n"
            f"        return v + {const_val}\n"
            f"    def handle(self, val: int) -> int:\n"
            f"{call_line}"
            f"def fn_{idx}(x: int) -> int:\n"
            f"    svc = Svc{idx}()\n"
            f"    return svc.handle(x)\n"
        ).encode()
        (pkg_dir / f"mod_{idx}.py").write_bytes(src)
        total_bytes += len(src)
    return total_bytes


def measure_scale(file_count: int, repeats: int = 3, seed: int = 20270101) -> dict[str, object]:
    """Run repeated seeded Mission 03 measurements and report averaged timings and peak memory."""
    limits = ResourceLimits()
    registry = ParserRegistry.default()
    py_parser = registry.get("python")
    assert py_parser is not None  # noqa: S101
    provider = RustworkxProgramGraphProvider()

    sym_times: list[float] = []
    imp_times: list[float] = []
    call_times: list[float] = []
    graph_times: list[float] = []
    peaks: list[int] = []
    counts: dict[str, int] = {}

    with tempfile.TemporaryDirectory() as td:
        repo = Path(td) / f"repo_{file_count}"
        total_bytes = _generate_seeded_repo(repo, file_count, seed)

        for _ in range(repeats):
            ing = ingest_repository(repo, limits=limits)
            manifest = build_source_inventory(ing)
            content_by_rel = {
                r.relative_path: r.content for r in ing.discovered_entries if r.content is not None
            }
            content_by_id: dict[str, bytes] = {}
            ir_modules: list[IRModule] = []
            for entry in manifest.entries:
                if entry.detected_language == "python" and entry.status == FileStatus.ELIGIBLE:
                    raw = content_by_rel[entry.relative_path]
                    content_by_id[entry.file_id] = raw
                    pr = py_parser.parse_bytes(entry.file_id, entry.relative_path, raw, limits)
                    ir_modules.append(normalize_parse_result(pr, limits))

            ir_doc = IRDocument(
                repo_id=manifest.repo_id,
                snapshot_id=manifest.snapshot_id,
                manifest_snapshot_id=manifest.snapshot_id,
                modules=tuple(ir_modules),
                completeness="COMPLETE",
            )

            tracemalloc.start()
            t0 = time.perf_counter()
            sym_table = build_repository_symbol_table(ir_doc, source_by_file_id=content_by_id)
            t1 = time.perf_counter()
            imp_res = resolve_repository_imports(ir_doc, sym_table, source_by_file_id=content_by_id)
            t2 = time.perf_counter()
            call_res = resolve_repository_calls(
                ir_doc, sym_table, imp_res, source_by_file_id=content_by_id
            )
            t3 = time.perf_counter()
            graph = provider.build_graph(ir_doc, sym_table, imp_res, call_res)
            t4 = time.perf_counter()
            _, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()

            sym_times.append((t1 - t0) * 1000.0)
            imp_times.append((t2 - t1) * 1000.0)
            call_times.append((t3 - t2) * 1000.0)
            graph_times.append((t4 - t3) * 1000.0)
            peaks.append(peak)
            counts = {
                "files": len(ir_modules),
                "symbols": sum(len(m.symbols) for m in sym_table.modules),
                "references": sum(len(m.references) for m in sym_table.modules),
                "nodes": len(graph.nodes),
                "edges": len(graph.edges),
                "unresolved_refs": graph.metadata.edge_certainty_counts.get(
                    EdgeCertainty.UNRESOLVED.value, 0
                ),
            }

    return {
        "target_modules": file_count,
        "repo_bytes": total_bytes,
        "sym_ms": sum(sym_times) / repeats,
        "imp_ms": sum(imp_times) / repeats,
        "call_ms": sum(call_times) / repeats,
        "graph_ms": sum(graph_times) / repeats,
        "peak_kib": max(peaks) / 1024.0,
        **counts,
    }


def main() -> int:
    print(f"OS: {platform.platform()}")
    print(f"Processor: {platform.processor()} | Machine: {platform.machine()}")
    print(f"Python: {sys.version.splitlines()[0]}")
    print(
        f"Versions: tree-sitter={importlib.metadata.version('tree-sitter')}, "
        f"tree-sitter-python={importlib.metadata.version('tree-sitter-python')}, "
        f"pydantic={pydantic.__version__}, rustworkx={importlib.metadata.version('rustworkx')}"
    )
    for n in (25, 100, 250):
        row = measure_scale(n)
        print(
            f"N={row['target_modules']:>3} files={row['files']:>3} bytes={row['repo_bytes']:>6} | "
            f"syms={row['symbols']:>4} refs={row['references']:>4} | "
            f"sym={row['sym_ms']:6.2f}ms imp={row['imp_ms']:6.2f}ms "
            f"call={row['call_ms']:6.2f}ms graph={row['graph_ms']:6.2f}ms | "
            f"nodes={row['nodes']:>5} edges={row['edges']:>5} unres={row['unresolved_refs']:>3} | "
            f"peak_traced={row['peak_kib']:.1f} KiB"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
