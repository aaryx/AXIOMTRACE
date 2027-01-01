"""Reproducible seeded performance baseline for AXIOMTRACE Components 1-4."""

from __future__ import annotations

import platform
import random
import sys
import tempfile
import time
import tracemalloc
from importlib.metadata import version
from pathlib import Path

from axiomtrace.core.limits import ResourceLimits
from axiomtrace.ingestion.repository import ingest_repository
from axiomtrace.inventory.scanner import build_source_inventory
from axiomtrace.ir.normalization import normalize_parse_result
from axiomtrace.parsing.registry import ParserRegistry


def _generate_synthetic_repo(root: Path, num_files: int, seed: int) -> int:
    rng = random.Random(seed)  # noqa: S311
    total_bytes = 0
    for idx in range(num_files):
        sub = root / f"pkg_{idx % 5}"
        sub.mkdir(parents=True, exist_ok=True)
        lines = [
            f"def handler_{idx}(order_id: int, amount: int) -> int:",
            "    total = 0",
            f"    limit = {rng.randint(10, 500)}",
            "    if amount <= 0:",
            "        raise ValueError('invalid')",
            "    for step in range(3):",
            "        total += amount + step + limit",
            "    return total",
        ]
        payload = ("\n".join(lines) + "\n").encode("utf-8")
        (sub / f"mod_{idx:04d}.py").write_bytes(payload)
        total_bytes += len(payload)
    return total_bytes


def run_benchmark() -> None:
    print(f"OS: {platform.platform()}")
    print(f"Processor: {platform.processor()} | Machine: {platform.machine()}")
    print(f"Python: {sys.version.splitlines()[0]}")
    print(
        f"Versions: tree-sitter={version('tree-sitter')}, "
        f"tree-sitter-python={version('tree-sitter-python')}, pydantic={version('pydantic')}"
    )

    lim = ResourceLimits()
    registry = ParserRegistry.default()
    py_parser = registry.get("python")
    if py_parser is None:
        raise RuntimeError("Python parser missing from ParserRegistry")

    for num_files in (25, 100, 250):
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td) / f"bench_{num_files}"
            repo.mkdir()
            total_bytes = _generate_synthetic_repo(repo, num_files=num_files, seed=20270101)

            ingest_times = []
            inv_times = []
            parse_times = []
            ir_times = []
            peak_kb_runs = []
            node_counts = 0

            for _ in range(3):
                tracemalloc.start()
                t0 = time.perf_counter()
                ing = ingest_repository(repo, limits=lim)
                t1 = time.perf_counter()
                inv = build_source_inventory(ing)
                t2 = time.perf_counter()

                content_map = {
                    r.relative_path: r.content
                    for r in ing.discovered_entries
                    if r.content is not None
                }
                parses = []
                for e in inv.entries:
                    if e.detected_language == "python":
                        raw = content_map[e.relative_path]
                        parses.append(py_parser.parse_bytes(e.file_id, e.relative_path, raw, lim))
                t3 = time.perf_counter()

                node_counts = 0
                for pr in parses:
                    mod = normalize_parse_result(pr, lim)
                    node_counts += len(mod.nodes)
                t4 = time.perf_counter()
                _, peak = tracemalloc.get_traced_memory()
                tracemalloc.stop()

                ingest_times.append((t1 - t0) * 1000.0)
                inv_times.append((t2 - t1) * 1000.0)
                parse_times.append((t3 - t2) * 1000.0)
                ir_times.append((t4 - t3) * 1000.0)
                peak_kb_runs.append(peak / 1024.0)

            mean_total_s = (
                sum(ingest_times) + sum(inv_times) + sum(parse_times) + sum(ir_times)
            ) / 3000.0
            files_per_sec = num_files / mean_total_s
            bytes_per_sec = total_bytes / mean_total_s
            print(
                f"N={num_files:3d} bytes={total_bytes:7d} nodes={node_counts:6d} | "
                f"ingest={sum(ingest_times) / 3:6.2f}ms inv={sum(inv_times) / 3:5.2f}ms "
                f"parse={sum(parse_times) / 3:6.2f}ms ir={sum(ir_times) / 3:6.2f}ms | "
                f"rate={files_per_sec:7.1f} files/s ({bytes_per_sec / 1024:.1f} KiB/s) | "
                f"peak_traced={max(peak_kb_runs):.1f} KiB"
            )


if __name__ == "__main__":
    run_benchmark()
