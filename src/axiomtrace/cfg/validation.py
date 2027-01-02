"""Structural validation invariants for RepositoryCFGSet."""

from __future__ import annotations

from collections import deque

from axiomtrace.cfg.models import CFGBlockKind, CFGEdgeKind, FunctionCFG, RepositoryCFGSet


def validate_function_cfg(cfg: FunctionCFG) -> list[str]:
    """Validate unique block/edge IDs, valid endpoints, reachability, and no return fallthrough."""
    errors: list[str] = []
    block_map = {b.block_id: b for b in cfg.blocks}

    if len(block_map) != len(cfg.blocks):
        errors.append(f"[{cfg.qualified_name}] Duplicate block_id detected")
    if cfg.entry_block_id not in block_map:
        errors.append(f"[{cfg.qualified_name}] Missing entry_block_id={cfg.entry_block_id}")
    if cfg.exit_block_id not in block_map:
        errors.append(f"[{cfg.qualified_name}] Missing exit_block_id={cfg.exit_block_id}")

    seen_edges: set[str] = set()
    outgoing: dict[str, list[CFGEdgeKind]] = {}
    adj: dict[str, list[str]] = {}
    for e in cfg.edges:
        if e.edge_id in seen_edges:
            errors.append(f"[{cfg.qualified_name}] Duplicate edge_id={e.edge_id}")
        seen_edges.add(e.edge_id)
        if e.source_block_id not in block_map:
            errors.append(
                f"[{cfg.qualified_name}] Edge {e.edge_id} missing source={e.source_block_id}"
            )
        if e.target_block_id not in block_map:
            errors.append(
                f"[{cfg.qualified_name}] Edge {e.edge_id} missing target={e.target_block_id}"
            )
        outgoing.setdefault(e.source_block_id, []).append(e.kind)
        adj.setdefault(e.source_block_id, []).append(e.target_block_id)

    for b in cfg.blocks:
        if b.kind == CFGBlockKind.ABRUPT_EXIT:
            outs = outgoing.get(b.block_id, [])
            if CFGEdgeKind.NORMAL in outs:
                errors.append(
                    f"[{cfg.qualified_name}] ABRUPT_EXIT block {b.block_id} has impossible NORMAL fallthrough"
                )

    if cfg.entry_block_id in block_map:
        visited: set[str] = {cfg.entry_block_id}
        q: deque[str] = deque([cfg.entry_block_id])
        while q:
            cur = q.popleft()
            for nxt in adj.get(cur, ()):
                if nxt not in visited:
                    visited.add(nxt)
                    q.append(nxt)
        for b in cfg.blocks:
            actual_reach = b.block_id in visited
            if b.is_reachable_from_entry != actual_reach:
                errors.append(
                    f"[{cfg.qualified_name}] Block {b.block_id} reachability flag mismatch"
                )

    return errors


def validate_cfg_set(cfg_set: RepositoryCFGSet) -> list[str]:
    """Validate all FunctionCFGs and verify cfg_id uniqueness across the repository."""
    errors: list[str] = []
    seen_cfgs: set[str] = set()
    for cfg in cfg_set.function_cfgs:
        if cfg.cfg_id in seen_cfgs:
            errors.append(f"Duplicate cfg_id={cfg.cfg_id}")
        seen_cfgs.add(cfg.cfg_id)
        errors.extend(validate_function_cfg(cfg))
    return errors
