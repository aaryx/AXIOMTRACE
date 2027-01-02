"""Bounded cycle-safe forward and backward slicing over ProgramDependenceGraph."""

from __future__ import annotations

import hashlib
from collections import deque
from enum import StrEnum

from pydantic import BaseModel, ConfigDict

from axiomtrace.ir.source_span import SourceSpan
from axiomtrace.pdg.models import (
    PDGEdge,
    PDGEdgeKind,
    PDGNode,
    PDGNodeKind,
    ProgramDependenceGraph,
)
from axiomtrace.symbols.models import EvidenceProvenance


class SliceDirection(StrEnum):
    """Direction of PDG dependence traversal from matched seed criterion nodes."""

    BACKWARD = "BACKWARD"
    FORWARD = "FORWARD"


class SliceLimits(BaseModel):
    """Explicit traversal bounds preventing runaway slice expansion."""

    model_config = ConfigDict(frozen=True)

    max_nodes: int = 256
    max_depth: int = 16
    max_edges: int = 1024


class SlicingCriterion(BaseModel):
    """Multi-mode criterion selecting slice starting points inside a PDG."""

    model_config = ConfigDict(frozen=True)

    node_id: str | None = None
    relative_path: str | None = None
    line: int | None = None
    symbol_id: str | None = None
    function_symbol_id: str | None = None
    function_qualified_name: str | None = None
    call_ir_node_id: str | None = None
    statement_id: str | None = None
    variable_name: str | None = None


class SliceSourceLocation(BaseModel):
    """Source location summary included inside a deterministic slice."""

    model_config = ConfigDict(frozen=True)

    relative_path: str
    function_qualified_name: str
    node_id: str
    kind: PDGNodeKind
    span: SourceSpan


class ProgramSlice(BaseModel):
    """Bounded deterministic forward or backward slice with explicit uncertainty."""

    model_config = ConfigDict(frozen=True)

    schema_version: str = "axiomtrace.slice.v1"
    slice_id: str
    direction: SliceDirection
    criterion: SlicingCriterion
    seed_node_ids: tuple[str, ...] = ()
    selected_nodes: tuple[PDGNode, ...] = ()
    selected_edges: tuple[PDGEdge, ...] = ()
    included_files: tuple[str, ...] = ()
    source_locations: tuple[SliceSourceLocation, ...] = ()
    evidence_provenance: tuple[EvidenceProvenance, ...] = ()
    limits: SliceLimits
    max_depth_reached: int = 0
    is_truncated: bool = False
    truncation_reasons: tuple[str, ...] = ()
    has_unresolved_boundaries: bool = False
    unresolved_boundaries: tuple[PDGNode, ...] = ()
    excluded_dependency_kinds: tuple[PDGEdgeKind, ...] = ()
    total_pdg_nodes: int = 0
    slice_to_graph_node_ratio: float = 0.0
    completeness: str = "COMPLETE"


def _stable_id(prefix: str, *parts: str) -> str:
    h = hashlib.sha256()
    for p in parts:
        h.update(p.encode("utf-8"))
        h.update(b"\x00")
    return f"{prefix}_{h.hexdigest()[:24]}"


def _matches_criterion_base(node: PDGNode, crit: SlicingCriterion) -> bool:
    if crit.node_id is not None and node.node_id != crit.node_id:
        return False
    if crit.relative_path is not None and node.relative_path != crit.relative_path:
        return False
    if crit.symbol_id is not None and node.symbol_id != crit.symbol_id:
        return False
    if crit.function_symbol_id is not None and node.function_symbol_id != crit.function_symbol_id:
        return False
    if (
        crit.function_qualified_name is not None
        and node.function_qualified_name != crit.function_qualified_name
    ):
        return False
    if crit.call_ir_node_id is not None and crit.call_ir_node_id not in node.call_ir_node_ids:
        return False
    if crit.statement_id is not None and node.statement_id != crit.statement_id:
        return False
    if crit.variable_name is not None and (
        crit.variable_name not in node.defined_names and crit.variable_name not in node.used_names
    ):
        return False
    if crit.line is not None:
        if node.span is None:
            return False
        if not (node.span.start_line <= crit.line <= node.span.end_line):
            return False
    return True


def _select_seed_nodes(pdg: ProgramDependenceGraph, crit: SlicingCriterion) -> list[PDGNode]:
    if (
        crit.node_id is None
        and crit.relative_path is None
        and crit.line is None
        and crit.symbol_id is None
        and crit.function_symbol_id is None
        and crit.function_qualified_name is None
        and crit.call_ir_node_id is None
        and crit.statement_id is None
        and crit.variable_name is None
    ):
        return []

    candidates = [n for n in pdg.nodes if _matches_criterion_base(n, crit)]
    if crit.line is not None and candidates:
        # Avoid selecting outer ENTRY/EXIT function envelopes when line-specific statements match
        specific = [n for n in candidates if n.kind not in {PDGNodeKind.ENTRY, PDGNodeKind.EXIT}]
        if specific:
            # Prefer smallest span enclosing the requested line
            specific.sort(
                key=lambda n: (
                    (n.span.end_byte - n.span.start_byte) if n.span else 0,
                    n.node_id,
                )
            )
            min_len = (
                specific[0].span.end_byte - specific[0].span.start_byte if specific[0].span else 0
            )
            return [
                n
                for n in specific
                if ((n.span.end_byte - n.span.start_byte) if n.span else 0) == min_len
            ]
    return candidates


def compute_program_slice(
    pdg: ProgramDependenceGraph,
    criterion: SlicingCriterion,
    *,
    direction: SliceDirection = SliceDirection.BACKWARD,
    included_edge_kinds: frozenset[PDGEdgeKind] | None = None,
    limits: SliceLimits | None = None,
) -> ProgramSlice:
    """Compute a bounded deterministic forward or backward slice over a PDG."""
    lim = limits or SliceLimits()
    allowed_kinds = (
        included_edge_kinds if included_edge_kinds is not None else frozenset(PDGEdgeKind)
    )
    excluded_kinds = tuple(
        sorted((k for k in PDGEdgeKind if k not in allowed_kinds), key=lambda k: k.value)
    )

    node_by_id = {n.node_id: n for n in pdg.nodes}
    seeds = _select_seed_nodes(pdg, criterion)
    seed_ids = tuple(sorted(n.node_id for n in seeds))

    slice_id = _stable_id(
        "slice",
        pdg.snapshot_id,
        direction.value,
        ",".join(seed_ids),
        criterion.model_dump_json(),
    )

    if not seeds:
        return ProgramSlice(
            slice_id=slice_id,
            direction=direction,
            criterion=criterion,
            seed_node_ids=(),
            limits=lim,
            excluded_dependency_kinds=excluded_kinds,
            total_pdg_nodes=len(pdg.nodes),
            slice_to_graph_node_ratio=0.0,
            completeness="INCOMPLETE",
        )

    # Build deterministic adjacency respecting allowed dependency kinds
    adj: dict[str, list[PDGEdge]] = {}
    all_out_or_in: dict[str, list[PDGEdge]] = {}
    for e in sorted(
        pdg.edges, key=lambda ed: (ed.kind.value, ed.source_node_id, ed.target_node_id, ed.edge_id)
    ):
        key_node = e.target_node_id if direction == SliceDirection.BACKWARD else e.source_node_id
        all_out_or_in.setdefault(key_node, []).append(e)
        if e.kind in allowed_kinds:
            adj.setdefault(key_node, []).append(e)

    visited_nodes: set[str] = set()
    selected_edges: list[PDGEdge] = []
    seen_edge_ids: set[str] = set()
    truncation_reasons: list[str] = []
    unresolved_boundaries: list[PDGNode] = []
    seen_boundary_ids: set[str] = set()
    has_unknown_edge = False
    max_depth_reached = 0

    queue: deque[tuple[str, int]] = deque()
    for s in sorted(seeds, key=lambda n: n.node_id):
        if len(visited_nodes) >= lim.max_nodes:
            if "max_nodes_exceeded" not in truncation_reasons:
                truncation_reasons.append("max_nodes_exceeded")
            break
        visited_nodes.add(s.node_id)
        queue.append((s.node_id, 0))

    while queue:
        cur_id, depth = queue.popleft()
        if depth > max_depth_reached:
            max_depth_reached = depth
        cur_node = node_by_id.get(cur_id)
        if (
            cur_node is not None
            and cur_node.kind == PDGNodeKind.UNRESOLVED_BOUNDARY
            and cur_id not in seen_boundary_ids
        ):
            seen_boundary_ids.add(cur_id)
            unresolved_boundaries.append(cur_node)

        for raw_e in all_out_or_in.get(cur_id, ()):
            if raw_e.kind == PDGEdgeKind.UNKNOWN_DEPENDENCY:
                has_unknown_edge = True

        if depth >= lim.max_depth:
            if adj.get(cur_id) and "max_depth_exceeded" not in truncation_reasons:
                truncation_reasons.append("max_depth_exceeded")
            continue

        for edge in adj.get(cur_id, ()):
            nxt_id = (
                edge.source_node_id if direction == SliceDirection.BACKWARD else edge.target_node_id
            )
            if nxt_id not in node_by_id:
                continue
            if nxt_id not in visited_nodes:
                if len(visited_nodes) >= lim.max_nodes:
                    if "max_nodes_exceeded" not in truncation_reasons:
                        truncation_reasons.append("max_nodes_exceeded")
                    continue
                visited_nodes.add(nxt_id)
                queue.append((nxt_id, depth + 1))

            if edge.edge_id not in seen_edge_ids and nxt_id in visited_nodes:
                if len(selected_edges) >= lim.max_edges:
                    if "max_edges_exceeded" not in truncation_reasons:
                        truncation_reasons.append("max_edges_exceeded")
                    continue
                seen_edge_ids.add(edge.edge_id)
                selected_edges.append(edge)

    selected_nodes = sorted(
        (node_by_id[nid] for nid in visited_nodes if nid in node_by_id),
        key=lambda n: (
            n.relative_path,
            n.span.start_byte if n.span else 0,
            n.kind.value,
            n.node_id,
        ),
    )
    selected_edges.sort(key=lambda e: (e.kind.value, e.source_node_id, e.target_node_id, e.edge_id))
    included_files = tuple(sorted({n.relative_path for n in selected_nodes if n.relative_path}))

    locs: list[SliceSourceLocation] = []
    evidences: list[EvidenceProvenance] = []
    seen_ev_keys: set[tuple[str, str, int, int]] = set()
    for n in selected_nodes:
        if n.span is not None and n.relative_path:
            locs.append(
                SliceSourceLocation(
                    relative_path=n.relative_path,
                    function_qualified_name=n.function_qualified_name,
                    node_id=n.node_id,
                    kind=n.kind,
                    span=n.span,
                )
            )
        if n.evidence is not None:
            ek = (
                n.evidence.file_id,
                n.evidence.ir_node_id,
                n.evidence.span.start_byte,
                n.evidence.span.end_byte,
            )
            if ek not in seen_ev_keys:
                seen_ev_keys.add(ek)
                evidences.append(n.evidence)

    is_truncated = bool(truncation_reasons)
    has_unresolved = bool(unresolved_boundaries or has_unknown_edge)
    if is_truncated or pdg.completeness == "INCOMPLETE":
        comp = "INCOMPLETE"
    elif has_unresolved or pdg.completeness == "PARTIAL":
        comp = "PARTIAL"
    else:
        comp = "COMPLETE"

    total_nodes = len(pdg.nodes)
    ratio = len(selected_nodes) / max(1, total_nodes)

    return ProgramSlice(
        slice_id=slice_id,
        direction=direction,
        criterion=criterion,
        seed_node_ids=seed_ids,
        selected_nodes=tuple(selected_nodes),
        selected_edges=tuple(selected_edges),
        included_files=included_files,
        source_locations=tuple(locs),
        evidence_provenance=tuple(evidences),
        limits=lim,
        max_depth_reached=max_depth_reached,
        is_truncated=is_truncated,
        truncation_reasons=tuple(truncation_reasons),
        has_unresolved_boundaries=has_unresolved,
        unresolved_boundaries=tuple(sorted(unresolved_boundaries, key=lambda n: n.node_id)),
        excluded_dependency_kinds=excluded_kinds,
        total_pdg_nodes=total_nodes,
        slice_to_graph_node_ratio=ratio,
        completeness=comp,
    )
