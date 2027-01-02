"""Dominator, synthetic-exit post-dominator, and Ferrante control-dependence solver."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from axiomtrace.cfg.models import FunctionCFG

SYNTHETIC_PDG_EXIT = "__SYNTHETIC_PDG_EXIT__"


@dataclass(frozen=True)
class DominanceAnalysisResult:
    """Computed dominators, augmented post-dominators, and block control dependencies."""

    idom: dict[str, str | None]
    ipdom: dict[str, str | None]
    control_deps: tuple[tuple[str, str, str], ...]  # (controller_block_id, target_block_id, label)
    reachable_block_ids: tuple[str, ...]
    unreachable_block_ids: tuple[str, ...]
    non_terminating_block_ids: tuple[str, ...]
    used_synthetic_exit: bool


def _compute_idom(
    root: str,
    nodes_rpo: list[str],
    preds: dict[str, list[str]],
) -> dict[str, str | None]:
    """Cooper-Harvey-Kennedy iterative dominator tree over reverse postorder."""
    order_idx = {n: i for i, n in enumerate(nodes_rpo)}
    idom: dict[str, str | None] = {root: root}

    def intersect(b1: str, b2: str) -> str:
        f1, f2 = b1, b2
        while f1 != f2:
            while order_idx[f1] > order_idx[f2]:
                nxt = idom.get(f1)
                if nxt is None or nxt == f1:
                    break
                f1 = nxt
            while order_idx[f2] > order_idx[f1]:
                nxt = idom.get(f2)
                if nxt is None or nxt == f2:
                    break
                f2 = nxt
            if f1 != f2 and (idom.get(f1) == f1 or idom.get(f2) == f2):
                break
        return f1

    changed = True
    iters = 0
    max_iters = max(16, len(nodes_rpo) * 10)
    while changed and iters < max_iters:
        changed = False
        iters += 1
        for b in nodes_rpo:
            if b == root:
                continue
            processed = [p for p in preds.get(b, ()) if p in idom]
            if not processed:
                continue
            new_idom = processed[0]
            for p in processed[1:]:
                new_idom = intersect(p, new_idom)
            if idom.get(b) != new_idom:
                idom[b] = new_idom
                changed = True

    idom[root] = None
    return idom


def _reverse_postorder(root: str, succs: dict[str, list[str]], allowed: set[str]) -> list[str]:
    visited: set[str] = set()
    postorder: list[str] = []

    # Iterative DFS preserving deterministic child order
    stack: list[tuple[str, int]] = [(root, 0)]
    visited.add(root)
    while stack:
        node, idx = stack[-1]
        children = [c for c in succs.get(node, ()) if c in allowed]
        if idx < len(children):
            stack[-1] = (node, idx + 1)
            nxt = children[idx]
            if nxt not in visited:
                visited.add(nxt)
                stack.append((nxt, 0))
        else:
            stack.pop()
            postorder.append(node)
    postorder.reverse()
    return postorder


def compute_dominance_and_control_deps(cfg: FunctionCFG) -> DominanceAnalysisResult:
    """Compute forward dominators, synthetic-exit post-dominators, and control dependence."""
    reachable_blocks = [b for b in cfg.blocks if b.is_reachable_from_entry]
    reachable_ids = tuple(b.block_id for b in reachable_blocks)
    unreachable_ids = tuple(b.block_id for b in cfg.blocks if not b.is_reachable_from_entry)
    reach_set = set(reachable_ids)

    succs: dict[str, list[str]] = {bid: [] for bid in reach_set}
    preds: dict[str, list[str]] = {bid: [] for bid in reach_set}
    edge_labels: dict[tuple[str, str], str] = {}
    for e in cfg.edges:
        if e.source_block_id in reach_set and e.target_block_id in reach_set:
            if e.target_block_id not in succs[e.source_block_id]:
                succs[e.source_block_id].append(e.target_block_id)
            if e.source_block_id not in preds[e.target_block_id]:
                preds[e.target_block_id].append(e.source_block_id)
            edge_labels[(e.source_block_id, e.target_block_id)] = e.label or e.kind.value

    fwd_rpo = _reverse_postorder(cfg.entry_block_id, succs, reach_set)
    idom = _compute_idom(cfg.entry_block_id, fwd_rpo, preds)

    # Identify all reachable nodes that can actually reach cfg.exit_block_id
    can_reach_exit: set[str] = set()
    if cfg.exit_block_id in reach_set:
        can_reach_exit.add(cfg.exit_block_id)
        q: deque[str] = deque([cfg.exit_block_id])
        while q:
            cur = q.popleft()
            for p in preds.get(cur, ()):
                if p not in can_reach_exit:
                    can_reach_exit.add(p)
                    q.append(p)

    non_terminating = [bid for bid in reachable_ids if bid not in can_reach_exit]

    # Build augmented CFG with SYNTHETIC_PDG_EXIT + virtual ENTRY -> SYNTHETIC_PDG_EXIT
    aug_nodes = set(reach_set) | {SYNTHETIC_PDG_EXIT}
    rev_succs: dict[str, list[str]] = {nid: list(preds.get(nid, ())) for nid in reach_set}
    rev_preds: dict[str, list[str]] = {nid: list(succs.get(nid, ())) for nid in reach_set}
    rev_succs[SYNTHETIC_PDG_EXIT] = []
    rev_preds[SYNTHETIC_PDG_EXIT] = []

    if cfg.exit_block_id in reach_set:
        rev_succs[SYNTHETIC_PDG_EXIT].append(cfg.exit_block_id)
        rev_preds[cfg.exit_block_id].append(SYNTHETIC_PDG_EXIT)

    # Ferrante et al. virtual START -> STOP edge + link non-terminating blocks to SYNTHETIC_PDG_EXIT
    if cfg.entry_block_id in reach_set:
        if cfg.entry_block_id not in rev_succs[SYNTHETIC_PDG_EXIT]:
            rev_succs[SYNTHETIC_PDG_EXIT].append(cfg.entry_block_id)
        if SYNTHETIC_PDG_EXIT not in rev_preds[cfg.entry_block_id]:
            rev_preds[cfg.entry_block_id].append(SYNTHETIC_PDG_EXIT)

    for nt in non_terminating:
        # Prefer sinks or loop headers in non-terminating SCCs, bounded conservatively
        if not succs.get(nt) or any(target in non_terminating for target in succs.get(nt, ())):
            if nt not in rev_succs[SYNTHETIC_PDG_EXIT]:
                rev_succs[SYNTHETIC_PDG_EXIT].append(nt)
            if SYNTHETIC_PDG_EXIT not in rev_preds[nt]:
                rev_preds[nt].append(SYNTHETIC_PDG_EXIT)

    bwd_rpo = _reverse_postorder(SYNTHETIC_PDG_EXIT, rev_succs, aug_nodes)
    ipdom = _compute_idom(SYNTHETIC_PDG_EXIT, bwd_rpo, rev_preds)

    # Ferrante 1987: for each CFG edge X -> S (and virtual ENTRY -> EXIT if needed), walk S up ipdom
    # until ipdom[X], marking nodes Y control-dependent on X.
    deps: list[tuple[str, str, str]] = []
    seen_deps: set[tuple[str, str]] = set()

    aug_forward_edges: list[tuple[str, str, str]] = [
        (src, dst, edge_labels.get((src, dst), ""))
        for src in reachable_ids
        for dst in succs.get(src, ())
    ]
    # Include virtual ENTRY -> non-exit entry children so top-level sequential blocks depend on ENTRY
    for src, dst, lbl in aug_forward_edges:
        stop_at = ipdom.get(src)
        walk_cur: str | None = dst
        visited_walk: set[str] = set()
        while walk_cur is not None and walk_cur != stop_at and walk_cur != SYNTHETIC_PDG_EXIT:
            if walk_cur in visited_walk:
                break
            visited_walk.add(walk_cur)
            if walk_cur != cfg.exit_block_id and (src, walk_cur) not in seen_deps:
                seen_deps.add((src, walk_cur))
                deps.append((src, walk_cur, lbl))
            walk_cur = ipdom.get(walk_cur)

    # Also ensure every reachable non-entry/non-exit block has an ENTRY control dep if not strictly nested
    # under another block's conditional/loop branch (preserving Ferrante virtual START->ENTRY semantics)
    has_controller = {dst for _, dst, _ in deps}
    for bid in reachable_ids:
        if (
            bid not in {cfg.entry_block_id, cfg.exit_block_id}
            and bid not in has_controller
            and (cfg.entry_block_id, bid) not in seen_deps
        ):
            seen_deps.add((cfg.entry_block_id, bid))
            deps.append((cfg.entry_block_id, bid, "entry_control"))

    return DominanceAnalysisResult(
        idom=idom,
        ipdom=ipdom,
        control_deps=tuple(deps),
        reachable_block_ids=reachable_ids,
        unreachable_block_ids=unreachable_ids,
        non_terminating_block_ids=tuple(non_terminating),
        used_synthetic_exit=True,
    )
