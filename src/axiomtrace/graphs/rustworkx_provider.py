"""Native rustworkx-backed ProgramGraphProvider implementation."""

from __future__ import annotations

import hashlib
import importlib.metadata
from collections import deque
from collections.abc import Iterable

import rustworkx as rx

from axiomtrace.graphs.models import (
    EdgeCertainty,
    GraphEdge,
    GraphEdgeKind,
    GraphMetadata,
    GraphNode,
    GraphNodeKind,
    ProgramGraphDocument,
    TraversalResult,
)
from axiomtrace.graphs.serialization import compute_graph_hash
from axiomtrace.ir.nodes import IRDocument
from axiomtrace.ir.source_span import SourceSpan
from axiomtrace.symbols.call_resolver import CallResolutionResult, CallTargetStatus
from axiomtrace.symbols.import_resolver import ImportResolutionResult, ImportResolutionStatus
from axiomtrace.symbols.models import (
    ReferenceResolutionStatus,
    RepositorySymbolTable,
    SymbolKind,
)

_UNCERTAIN_CERTAINTIES = frozenset(
    {EdgeCertainty.CANDIDATE, EdgeCertainty.DYNAMIC, EdgeCertainty.UNRESOLVED}
)


def _stable_id(prefix: str, *parts: str) -> str:
    h = hashlib.sha256()
    for p in parts:
        h.update(p.encode("utf-8"))
        h.update(b"\x00")
    return f"{prefix}_{h.hexdigest()[:24]}"


def _span_zero() -> SourceSpan:
    return SourceSpan(
        start_byte=0,
        end_byte=0,
        start_line=1,
        start_column=0,
        end_line=1,
        end_column=0,
    )


class RustworkxProgramGraphProvider:
    """Deterministic native ProgramGraphProvider backed by rustworkx.PyDiGraph."""

    @property
    def provider_name(self) -> str:
        """Return canonical provider identifier."""
        return "rustworkx-native"

    def build_graph(
        self,
        ir_document: IRDocument,
        symbol_table: RepositorySymbolTable,
        import_result: ImportResolutionResult,
        call_result: CallResolutionResult,
    ) -> ProgramGraphDocument:
        """Build a canonical ProgramGraphDocument from symbols, imports, and call sites."""
        nodes_by_id: dict[str, GraphNode] = {}
        edges_by_id: dict[str, GraphEdge] = {}

        def _add_node(node: GraphNode) -> None:
            if node.node_id not in nodes_by_id:
                nodes_by_id[node.node_id] = node

        def _add_edge(edge: GraphEdge) -> None:
            if edge.edge_id not in edges_by_id:
                edges_by_id[edge.edge_id] = edge

        mod_node_by_file: dict[str, str] = {}
        scope_node_by_id: dict[str, str] = {}
        sym_node_by_id: dict[str, str] = {}

        # 1. Materialize MODULE, SCOPE, FUNCTION/CLASS/SYMBOL nodes + CONTAINS/DECLARES edges
        for mod_sym in symbol_table.modules:
            root_scope = next(
                (s for s in mod_sym.scopes if s.scope_id == mod_sym.root_scope_id), None
            )
            mod_span = root_scope.span if root_scope is not None else _span_zero()
            mod_nid = f"gn_mod_{mod_sym.file_id}"
            mod_node_by_file[mod_sym.file_id] = mod_nid
            _add_node(
                GraphNode(
                    node_id=mod_nid,
                    kind=GraphNodeKind.MODULE,
                    name=mod_sym.module_name,
                    qualified_name=mod_sym.module_name,
                    file_id=mod_sym.file_id,
                    relative_path=mod_sym.relative_path,
                    span=mod_span,
                    ir_node_id=root_scope.ir_node_id if root_scope is not None else None,
                )
            )

            for sc in mod_sym.scopes:
                sc_nid = f"gn_sc_{sc.scope_id}"
                scope_node_by_id[sc.scope_id] = sc_nid
                _add_node(
                    GraphNode(
                        node_id=sc_nid,
                        kind=GraphNodeKind.SCOPE,
                        name=sc.name,
                        qualified_name=sc.qualified_name,
                        file_id=sc.file_id,
                        relative_path=sc.relative_path,
                        span=sc.span,
                        ir_node_id=sc.ir_node_id,
                        attributes={"scope_kind": sc.kind.value},
                    )
                )
                parent_nid = (
                    mod_nid
                    if sc.parent_scope_id is None
                    else scope_node_by_id.get(sc.parent_scope_id, mod_nid)
                )
                _add_edge(
                    GraphEdge(
                        edge_id=_stable_id("ge", GraphEdgeKind.CONTAINS.value, parent_nid, sc_nid),
                        kind=GraphEdgeKind.CONTAINS,
                        source_id=parent_nid,
                        target_id=sc_nid,
                        certainty=EdgeCertainty.RESOLVED,
                        rule="lexical_scope_containment",
                    )
                )

            for sym in mod_sym.symbols:
                if sym.kind in {
                    SymbolKind.FUNCTION,
                    SymbolKind.ASYNC_FUNCTION,
                    SymbolKind.METHOD,
                }:
                    gkind = GraphNodeKind.FUNCTION
                elif sym.kind == SymbolKind.CLASS:
                    gkind = GraphNodeKind.CLASS
                else:
                    gkind = GraphNodeKind.SYMBOL

                sym_nid = f"gn_sym_{sym.symbol_id}"
                sym_node_by_id[sym.symbol_id] = sym_nid
                _add_node(
                    GraphNode(
                        node_id=sym_nid,
                        kind=gkind,
                        name=sym.name,
                        qualified_name=sym.qualified_name,
                        file_id=sym.file_id,
                        relative_path=sym.relative_path,
                        span=sym.declaration_span,
                        ir_node_id=sym.ir_node_id,
                        symbol_id=sym.symbol_id,
                        is_uncertain=sym.resolution_status.value
                        in {"AMBIGUOUS", "DYNAMIC", "UNRESOLVED"},
                        attributes={"symbol_kind": sym.kind.value},
                    )
                )
                decl_parent = scope_node_by_id.get(sym.scope_id, mod_nid)
                _add_edge(
                    GraphEdge(
                        edge_id=_stable_id(
                            "ge", GraphEdgeKind.DECLARES.value, decl_parent, sym_nid
                        ),
                        kind=GraphEdgeKind.DECLARES,
                        source_id=decl_parent,
                        target_id=sym_nid,
                        certainty=EdgeCertainty.RESOLVED,
                        rule="symbol_declaration",
                        evidence=sym.evidence,
                    )
                )

            # 2. References + explicit unresolved/dynamic reference proxy nodes
            for ref in mod_sym.references:
                src_nid = scope_node_by_id.get(ref.scope_id, mod_nid)
                if (
                    ref.resolution_status == ReferenceResolutionStatus.RESOLVED
                    and ref.target_symbol_id in sym_node_by_id
                ):
                    tgt_nid = sym_node_by_id[ref.target_symbol_id]
                    _add_edge(
                        GraphEdge(
                            edge_id=_stable_id(
                                "ge",
                                GraphEdgeKind.REFERENCES.value,
                                src_nid,
                                tgt_nid,
                                ref.reference_id,
                            ),
                            kind=GraphEdgeKind.REFERENCES,
                            source_id=src_nid,
                            target_id=tgt_nid,
                            certainty=EdgeCertainty.RESOLVED,
                            rule=ref.resolution_reason,
                            evidence=ref.evidence,
                        )
                    )
                elif ref.resolution_status in {
                    ReferenceResolutionStatus.UNRESOLVED,
                    ReferenceResolutionStatus.DYNAMIC,
                }:
                    proxy_nid = _stable_id("gn_uref", ref.file_id, ref.reference_id)
                    certainty = (
                        EdgeCertainty.DYNAMIC
                        if ref.resolution_status == ReferenceResolutionStatus.DYNAMIC
                        else EdgeCertainty.UNRESOLVED
                    )
                    _add_node(
                        GraphNode(
                            node_id=proxy_nid,
                            kind=GraphNodeKind.UNRESOLVED_REFERENCE,
                            name=ref.name,
                            qualified_name=f"unresolved:{ref.name}",
                            file_id=ref.file_id,
                            relative_path=ref.relative_path,
                            span=ref.span,
                            ir_node_id=ref.ir_node_id,
                            is_uncertain=True,
                            attributes={"reason": ref.resolution_reason},
                        )
                    )
                    _add_edge(
                        GraphEdge(
                            edge_id=_stable_id(
                                "ge", GraphEdgeKind.UNRESOLVED_REFERENCE.value, src_nid, proxy_nid
                            ),
                            kind=GraphEdgeKind.UNRESOLVED_REFERENCE,
                            source_id=src_nid,
                            target_id=proxy_nid,
                            certainty=certainty,
                            rule=ref.resolution_reason,
                            evidence=ref.evidence,
                        )
                    )

        # 3. Imports (IMPORTS edges + proxy nodes for external/ambiguous/unresolved imports)
        for b in import_result.bindings:
            src_mod_nid = mod_node_by_file.get(b.source_file_id)
            if src_mod_nid is None:
                continue
            if (
                b.status == ImportResolutionStatus.RESOLVED_INTERNAL
                and b.target_symbol_id in sym_node_by_id
            ):
                tgt_nid = sym_node_by_id[b.target_symbol_id]
                _add_edge(
                    GraphEdge(
                        edge_id=_stable_id(
                            "ge", GraphEdgeKind.IMPORTS.value, src_mod_nid, tgt_nid, b.binding_id
                        ),
                        kind=GraphEdgeKind.IMPORTS,
                        source_id=src_mod_nid,
                        target_id=tgt_nid,
                        certainty=EdgeCertainty.RESOLVED,
                        rule=b.resolution_reason,
                        evidence=b.evidence,
                    )
                )
            elif (
                b.status == ImportResolutionStatus.RESOLVED_INTERNAL
                and b.target_file_id in mod_node_by_file
            ):
                tgt_nid = mod_node_by_file[b.target_file_id]
                _add_edge(
                    GraphEdge(
                        edge_id=_stable_id(
                            "ge", GraphEdgeKind.IMPORTS.value, src_mod_nid, tgt_nid, b.binding_id
                        ),
                        kind=GraphEdgeKind.IMPORTS,
                        source_id=src_mod_nid,
                        target_id=tgt_nid,
                        certainty=EdgeCertainty.RESOLVED,
                        rule=b.resolution_reason,
                        evidence=b.evidence,
                    )
                )
            else:
                cert_map = {
                    ImportResolutionStatus.RESOLVED_EXTERNAL: EdgeCertainty.EXTERNAL_DEPENDENCY,
                    ImportResolutionStatus.AMBIGUOUS: EdgeCertainty.CANDIDATE,
                    ImportResolutionStatus.DYNAMIC: EdgeCertainty.DYNAMIC,
                    ImportResolutionStatus.UNSUPPORTED: EdgeCertainty.DYNAMIC,
                    ImportResolutionStatus.UNRESOLVED: EdgeCertainty.UNRESOLVED,
                }
                certainty = cert_map.get(b.status, EdgeCertainty.UNRESOLVED)
                proxy_nid = _stable_id("gn_imp", b.source_file_id, b.binding_id)
                _add_node(
                    GraphNode(
                        node_id=proxy_nid,
                        kind=GraphNodeKind.UNRESOLVED_REFERENCE,
                        name=b.raw_module_spec,
                        qualified_name=f"import:{b.raw_module_spec}",
                        file_id=b.source_file_id,
                        relative_path=b.source_relative_path,
                        span=b.evidence.span,
                        ir_node_id=b.evidence.ir_node_id,
                        is_external=(certainty == EdgeCertainty.EXTERNAL_DEPENDENCY),
                        is_uncertain=(certainty != EdgeCertainty.EXTERNAL_DEPENDENCY),
                        attributes={"reason": b.resolution_reason},
                    )
                )
                edge_kind = (
                    GraphEdgeKind.IMPORTS
                    if certainty == EdgeCertainty.EXTERNAL_DEPENDENCY
                    else GraphEdgeKind.UNRESOLVED_REFERENCE
                )
                _add_edge(
                    GraphEdge(
                        edge_id=_stable_id("ge", edge_kind.value, src_mod_nid, proxy_nid),
                        kind=edge_kind,
                        source_id=src_mod_nid,
                        target_id=proxy_nid,
                        certainty=certainty,
                        rule=b.resolution_reason,
                        evidence=b.evidence,
                    )
                )

        # 4. Call sites (`CALL_SITE` nodes + `CALLS` / `POSSIBLE_CALL` / `UNRESOLVED_REFERENCE`)
        for c in call_result.calls:
            call_nid = f"gn_call_{c.call_id}"
            _add_node(
                GraphNode(
                    node_id=call_nid,
                    kind=GraphNodeKind.CALL_SITE,
                    name=c.raw_callee,
                    qualified_name=f"{c.caller_module}::<call>:{c.raw_callee}",
                    file_id=c.caller_file_id,
                    relative_path=c.caller_relative_path,
                    span=c.call_span,
                    ir_node_id=c.call_ir_node_id,
                    is_uncertain=c.status != CallTargetStatus.RESOLVED,
                    attributes={"status": c.status.value},
                )
            )
            caller_parent_nid = (
                sym_node_by_id[c.caller_symbol_id]
                if c.caller_symbol_id and c.caller_symbol_id in sym_node_by_id
                else scope_node_by_id.get(
                    c.caller_scope_id, mod_node_by_file.get(c.caller_file_id, "")
                )
            )
            if caller_parent_nid in nodes_by_id:
                _add_edge(
                    GraphEdge(
                        edge_id=_stable_id(
                            "ge", GraphEdgeKind.CONTAINS.value, caller_parent_nid, call_nid
                        ),
                        kind=GraphEdgeKind.CONTAINS,
                        source_id=caller_parent_nid,
                        target_id=call_nid,
                        certainty=EdgeCertainty.RESOLVED,
                        rule="call_site_containment",
                        evidence=c.evidence,
                    )
                )

            if (
                c.status == CallTargetStatus.RESOLVED
                and c.target is not None
                and c.target.symbol_id in sym_node_by_id
            ):
                tgt_nid = sym_node_by_id[c.target.symbol_id]
                _add_edge(
                    GraphEdge(
                        edge_id=_stable_id("ge", GraphEdgeKind.CALLS.value, call_nid, tgt_nid),
                        kind=GraphEdgeKind.CALLS,
                        source_id=call_nid,
                        target_id=tgt_nid,
                        certainty=EdgeCertainty.RESOLVED,
                        rule=c.resolution_reason,
                        evidence=c.evidence,
                    )
                )
            elif c.status == CallTargetStatus.MULTIPLE_CANDIDATES and c.candidates:
                for cand in c.candidates:
                    if cand.symbol_id and cand.symbol_id in sym_node_by_id:
                        tgt_nid = sym_node_by_id[cand.symbol_id]
                        _add_edge(
                            GraphEdge(
                                edge_id=_stable_id(
                                    "ge", GraphEdgeKind.POSSIBLE_CALL.value, call_nid, tgt_nid
                                ),
                                kind=GraphEdgeKind.POSSIBLE_CALL,
                                source_id=call_nid,
                                target_id=tgt_nid,
                                certainty=EdgeCertainty.CANDIDATE,
                                rule=f"{c.resolution_reason}:{cand.confidence}",
                                evidence=c.evidence,
                            )
                        )
            elif c.status == CallTargetStatus.EXTERNAL:
                ext_nid = _stable_id(
                    "gn_ext", c.caller_file_id, c.call_id, c.external_target or c.raw_callee
                )
                _add_node(
                    GraphNode(
                        node_id=ext_nid,
                        kind=GraphNodeKind.UNRESOLVED_REFERENCE,
                        name=c.external_target or c.raw_callee,
                        qualified_name=f"external:{c.external_target or c.raw_callee}",
                        file_id=c.caller_file_id,
                        relative_path=c.caller_relative_path,
                        span=c.callee_span,
                        ir_node_id=c.call_ir_node_id,
                        is_external=True,
                        is_uncertain=False,
                        attributes={"reason": c.resolution_reason},
                    )
                )
                _add_edge(
                    GraphEdge(
                        edge_id=_stable_id("ge", GraphEdgeKind.CALLS.value, call_nid, ext_nid),
                        kind=GraphEdgeKind.CALLS,
                        source_id=call_nid,
                        target_id=ext_nid,
                        certainty=EdgeCertainty.EXTERNAL_DEPENDENCY,
                        rule=c.resolution_reason,
                        evidence=c.evidence,
                    )
                )
            else:
                certainty = EdgeCertainty.DYNAMIC if c.is_dynamic else EdgeCertainty.UNRESOLVED
                proxy_nid = _stable_id("gn_ucall", c.caller_file_id, c.call_id)
                _add_node(
                    GraphNode(
                        node_id=proxy_nid,
                        kind=GraphNodeKind.UNRESOLVED_REFERENCE,
                        name=c.raw_callee,
                        qualified_name=f"unresolved_call:{c.raw_callee}",
                        file_id=c.caller_file_id,
                        relative_path=c.caller_relative_path,
                        span=c.callee_span,
                        ir_node_id=c.call_ir_node_id,
                        is_uncertain=True,
                        attributes={"reason": c.resolution_reason},
                    )
                )
                _add_edge(
                    GraphEdge(
                        edge_id=_stable_id(
                            "ge", GraphEdgeKind.UNRESOLVED_REFERENCE.value, call_nid, proxy_nid
                        ),
                        kind=GraphEdgeKind.UNRESOLVED_REFERENCE,
                        source_id=call_nid,
                        target_id=proxy_nid,
                        certainty=certainty,
                        rule=c.resolution_reason,
                        evidence=c.evidence,
                    )
                )

        sorted_nodes = tuple(sorted(nodes_by_id.values(), key=lambda n: n.node_id))
        sorted_edges = tuple(sorted(edges_by_id.values(), key=lambda e: e.edge_id))

        cert_counts: dict[str, int] = {}
        for cert in EdgeCertainty:
            cert_counts[cert.value] = sum(1 for e in sorted_edges if e.certainty == cert)

        meta = GraphMetadata(
            provider_name=self.provider_name,
            provider_version=importlib.metadata.version("rustworkx"),
            completeness=symbol_table.completeness
            if ir_document.completeness == symbol_table.completeness
            else "PARTIAL",
            edge_certainty_counts=cert_counts,
        )
        doc = ProgramGraphDocument(
            repo_id=ir_document.repo_id,
            snapshot_id=ir_document.snapshot_id,
            metadata=meta,
            nodes=sorted_nodes,
            edges=sorted_edges,
        )
        return doc.model_copy(update={"content_hash": compute_graph_hash(doc)})

    def _build_rx(
        self,
        graph: ProgramGraphDocument,
        edge_kinds: Iterable[GraphEdgeKind] | None,
    ) -> tuple[rx.PyDiGraph[GraphNode, GraphEdge], dict[str, int]]:
        allowed = set(edge_kinds) if edge_kinds is not None else None
        pg: rx.PyDiGraph[GraphNode, GraphEdge] = rx.PyDiGraph()
        idx_map: dict[str, int] = {}
        for n in graph.nodes:
            idx_map[n.node_id] = pg.add_node(n)
        for e in graph.edges:
            if allowed is not None and e.kind not in allowed:
                continue
            if e.source_id in idx_map and e.target_id in idx_map:
                pg.add_edge(idx_map[e.source_id], idx_map[e.target_id], e)
        return pg, idx_map

    def callers_of(
        self,
        graph: ProgramGraphDocument,
        node_id: str,
        *,
        edge_kinds: Iterable[GraphEdgeKind] | None = None,
    ) -> tuple[GraphNode, ...]:
        """Return immediate incoming neighbor nodes."""
        pg, idx_map = self._build_rx(graph, edge_kinds)
        if node_id not in idx_map:
            return ()
        src_indices = pg.predecessor_indices(idx_map[node_id])
        return tuple(sorted((pg[i] for i in src_indices), key=lambda n: n.node_id))

    def callees_of(
        self,
        graph: ProgramGraphDocument,
        node_id: str,
        *,
        edge_kinds: Iterable[GraphEdgeKind] | None = None,
    ) -> tuple[GraphNode, ...]:
        """Return immediate outgoing neighbor nodes."""
        pg, idx_map = self._build_rx(graph, edge_kinds)
        if node_id not in idx_map:
            return ()
        dst_indices = pg.successor_indices(idx_map[node_id])
        return tuple(sorted((pg[i] for i in dst_indices), key=lambda n: n.node_id))

    def _bounded_bfs(
        self,
        graph: ProgramGraphDocument,
        start_node_id: str,
        *,
        reverse: bool,
        max_depth: int,
        max_nodes: int,
        edge_kinds: Iterable[GraphEdgeKind] | None,
    ) -> TraversalResult:
        pg, idx_map = self._build_rx(graph, edge_kinds)
        if start_node_id not in idx_map:
            return TraversalResult(
                start_node_id=start_node_id,
                visited_node_ids=(),
                traversed_edge_ids=(),
                truncated=False,
                max_depth=max_depth,
                max_nodes=max_nodes,
                encountered_uncertain_edges=False,
            )

        start_idx = idx_map[start_node_id]
        visited_idx: set[int] = {start_idx}
        visited_nodes: list[str] = [start_node_id]
        traversed_edges: list[str] = []
        uncertain = False
        truncated = False

        queue: deque[tuple[int, int]] = deque([(start_idx, 0)])
        while queue:
            cur_idx, depth = queue.popleft()
            if depth >= max_depth:
                neighbors = pg.in_edges(cur_idx) if reverse else pg.out_edges(cur_idx)
                if neighbors:
                    truncated = True
                continue

            raw_edges = pg.in_edges(cur_idx) if reverse else pg.out_edges(cur_idx)
            # Each tuple from rustworkx is (src_idx, dst_idx, edge_data)
            sorted_edges = sorted(raw_edges, key=lambda item: item[2].edge_id)
            for src_i, dst_i, edge_data in sorted_edges:
                if edge_data.certainty in _UNCERTAIN_CERTAINTIES:
                    uncertain = True
                nxt_idx = src_i if reverse else dst_i
                traversed_edges.append(edge_data.edge_id)
                if nxt_idx in visited_idx:
                    continue
                if len(visited_nodes) >= max_nodes:
                    truncated = True
                    continue
                visited_idx.add(nxt_idx)
                visited_nodes.append(pg[nxt_idx].node_id)
                queue.append((nxt_idx, depth + 1))

        return TraversalResult(
            start_node_id=start_node_id,
            visited_node_ids=tuple(visited_nodes),
            traversed_edge_ids=tuple(dict.fromkeys(traversed_edges)),
            truncated=truncated,
            max_depth=max_depth,
            max_nodes=max_nodes,
            encountered_uncertain_edges=uncertain,
        )

    def reachable_from(
        self,
        graph: ProgramGraphDocument,
        start_node_id: str,
        *,
        max_depth: int = 8,
        max_nodes: int = 500,
        edge_kinds: Iterable[GraphEdgeKind] | None = None,
    ) -> TraversalResult:
        """Perform bounded forward BFS reachability handling cycles safely."""
        return self._bounded_bfs(
            graph,
            start_node_id,
            reverse=False,
            max_depth=max_depth,
            max_nodes=max_nodes,
            edge_kinds=edge_kinds,
        )

    def reverse_reachable_from(
        self,
        graph: ProgramGraphDocument,
        target_node_id: str,
        *,
        max_depth: int = 8,
        max_nodes: int = 500,
        edge_kinds: Iterable[GraphEdgeKind] | None = None,
    ) -> TraversalResult:
        """Perform bounded backward BFS reachability handling cycles safely."""
        return self._bounded_bfs(
            graph,
            target_node_id,
            reverse=True,
            max_depth=max_depth,
            max_nodes=max_nodes,
            edge_kinds=edge_kinds,
        )

    def paths_between(
        self,
        graph: ProgramGraphDocument,
        source_id: str,
        target_id: str,
        *,
        max_depth: int = 6,
        max_paths: int = 32,
    ) -> tuple[tuple[str, ...], ...]:
        """Compute bounded simple paths between two node IDs via rustworkx."""
        pg, idx_map = self._build_rx(graph, None)
        if source_id not in idx_map or target_id not in idx_map:
            return ()
        raw_paths = rx.all_simple_paths(
            pg,
            idx_map[source_id],
            idx_map[target_id],
            min_depth=1,
            cutoff=max_depth,
        )
        out: list[tuple[str, ...]] = []
        for p in raw_paths[:max_paths]:
            out.append(tuple(pg[i].node_id for i in p))
        return tuple(sorted(out))
