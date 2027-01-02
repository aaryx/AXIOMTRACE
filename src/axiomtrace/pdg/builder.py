"""Evidence-backed Program Dependence Graph construction over CFG + DFG + Interproc."""

from __future__ import annotations

import hashlib

from axiomtrace.cfg.models import CFGBlockKind, RepositoryCFGSet
from axiomtrace.dfg.interprocedural import InterproceduralDFGResult, InterproceduralFlowKind
from axiomtrace.dfg.models import DataFlowEdgeKind, DefKind, FunctionDFG, RepositoryDFGSet
from axiomtrace.pdg.dominators import compute_dominance_and_control_deps
from axiomtrace.pdg.models import (
    PDGEdge,
    PDGEdgeKind,
    PDGNode,
    PDGNodeKind,
    ProcedureDominanceSummary,
    ProgramDependenceGraph,
)
from axiomtrace.pdg.serialization import compute_pdg_hash
from axiomtrace.symbols.call_resolver import CallResolutionResult


def _stable_id(prefix: str, *parts: str) -> str:
    h = hashlib.sha256()
    for p in parts:
        h.update(p.encode("utf-8"))
        h.update(b"\x00")
    return f"{prefix}_{h.hexdigest()[:24]}"


def _node_kind_for_stmt(block_kind: CFGBlockKind, cst_type: str) -> PDGNodeKind:
    if block_kind == CFGBlockKind.CONDITIONAL:
        return PDGNodeKind.CONTROL_PREDICATE
    if block_kind == CFGBlockKind.LOOP_HEADER:
        return PDGNodeKind.LOOP_HEADER
    if cst_type == "except_clause":
        return PDGNodeKind.EXCEPTION_HANDLER
    if block_kind == CFGBlockKind.UNSUPPORTED:
        return PDGNodeKind.UNRESOLVED_BOUNDARY
    return PDGNodeKind.STATEMENT


def build_repository_pdg(
    cfg_set: RepositoryCFGSet,
    dfg_set: RepositoryDFGSet,
    *,
    interproc_dfg: InterproceduralDFGResult | None = None,
    call_result: CallResolutionResult | None = None,
) -> ProgramDependenceGraph:
    """Build a unified repository PDG combining control, data, call, return, and unknown deps."""
    dfg_by_cfg: dict[str, FunctionDFG] = {d.cfg_id: d for d in dfg_set.function_dfgs}

    nodes: list[PDGNode] = []
    edges: list[PDGEdge] = []
    seen_edges: set[str] = set()
    dom_summaries: list[ProcedureDominanceSummary] = []

    def _add_edge(edge: PDGEdge) -> None:
        if edge.edge_id not in seen_edges:
            seen_edges.add(edge.edge_id)
            edges.append(edge)

    entry_node_by_qname: dict[str, str] = {}
    return_nodes_by_qname: dict[str, list[str]] = {}
    param_node_by_qname_and_name: dict[tuple[str, str], str] = {}
    stmt_pdg_by_call_ir: dict[tuple[str, str], str] = {}
    stmt_pdg_by_block_id: dict[str, list[str]] = {}

    for cfg in cfg_set.function_cfgs:
        dfg = dfg_by_cfg.get(cfg.cfg_id)
        dom = compute_dominance_and_control_deps(cfg)
        dom_summaries.append(
            ProcedureDominanceSummary(
                cfg_id=cfg.cfg_id,
                qualified_name=cfg.qualified_name,
                reachable_blocks_count=len(dom.reachable_block_ids),
                unreachable_blocks_count=len(dom.unreachable_block_ids),
                used_synthetic_exit=dom.used_synthetic_exit,
                had_non_terminating_nodes=bool(dom.non_terminating_block_ids),
                non_terminating_block_ids=dom.non_terminating_block_ids,
                immediate_dominators=dom.idom,
                immediate_post_dominators=dom.ipdom,
            )
        )

        block_to_primary_pdg: dict[str, str] = {}
        block_to_all_pdgs: dict[str, list[str]] = {}
        stmt_id_to_pdg: dict[str, str] = {}
        def_id_to_pdg: dict[str, str] = {}

        entry_id = _stable_id("pdgn", cfg.cfg_id, "entry")
        exit_id = _stable_id("pdgn", cfg.cfg_id, "exit")
        entry_node_by_qname[cfg.qualified_name] = entry_id

        reachable_blocks = [b for b in cfg.blocks if b.is_reachable_from_entry]
        entry_blk = next((b for b in cfg.blocks if b.block_id == cfg.entry_block_id), None)
        exit_blk = next((b for b in cfg.blocks if b.block_id == cfg.exit_block_id), None)

        nodes.append(
            PDGNode(
                node_id=entry_id,
                kind=PDGNodeKind.ENTRY,
                label=f"entry:{cfg.function_name}",
                file_id=cfg.file_id,
                relative_path=cfg.relative_path,
                function_symbol_id=cfg.function_symbol_id,
                function_qualified_name=cfg.qualified_name,
                cfg_id=cfg.cfg_id,
                cfg_block_id=cfg.entry_block_id,
                ir_node_id=cfg.ir_node_id,
                span=entry_blk.span if entry_blk is not None else None,
                evidence=entry_blk.evidence if entry_blk is not None else None,
            )
        )
        block_to_primary_pdg[cfg.entry_block_id] = entry_id
        block_to_all_pdgs[cfg.entry_block_id] = [entry_id]

        nodes.append(
            PDGNode(
                node_id=exit_id,
                kind=PDGNodeKind.EXIT,
                label=f"exit:{cfg.function_name}",
                file_id=cfg.file_id,
                relative_path=cfg.relative_path,
                function_symbol_id=cfg.function_symbol_id,
                function_qualified_name=cfg.qualified_name,
                cfg_id=cfg.cfg_id,
                cfg_block_id=cfg.exit_block_id,
                ir_node_id=cfg.ir_node_id,
                span=exit_blk.span if exit_blk is not None else None,
                evidence=exit_blk.evidence if exit_blk is not None else None,
            )
        )
        block_to_primary_pdg[cfg.exit_block_id] = exit_id
        block_to_all_pdgs[cfg.exit_block_id] = [exit_id]

        # Parameter PDG nodes (from DFG definitions)
        if dfg is not None:
            for d in dfg.definitions:
                if d.def_kind == DefKind.PARAMETER:
                    pnid = _stable_id("pdgn", cfg.cfg_id, "param", d.def_id)
                    nodes.append(
                        PDGNode(
                            node_id=pnid,
                            kind=PDGNodeKind.PARAMETER,
                            label=f"param:{d.variable_name}",
                            file_id=cfg.file_id,
                            relative_path=cfg.relative_path,
                            function_symbol_id=cfg.function_symbol_id,
                            function_qualified_name=cfg.qualified_name,
                            cfg_id=cfg.cfg_id,
                            cfg_block_id=cfg.entry_block_id,
                            ir_node_id=d.ir_node_id,
                            symbol_id=d.symbol_id,
                            span=d.span,
                            defined_names=(d.variable_name,),
                            evidence=d.evidence,
                        )
                    )
                    def_id_to_pdg[d.def_id] = pnid
                    param_node_by_qname_and_name[(cfg.qualified_name, d.variable_name)] = pnid
                    _add_edge(
                        PDGEdge(
                            edge_id=_stable_id("pdge", cfg.cfg_id, "ctrl", entry_id, pnid),
                            kind=PDGEdgeKind.CONTROL_DEPENDENCY,
                            source_node_id=entry_id,
                            target_node_id=pnid,
                            variable_name=d.variable_name,
                            reason="entry_parameter",
                            evidence=d.evidence,
                        )
                    )
                elif d.def_kind == DefKind.UNBOUND_SENTINEL:
                    def_id_to_pdg[d.def_id] = entry_id

        # Statement-level PDG nodes inside reachable blocks
        for blk in reachable_blocks:
            if blk.block_id in {cfg.entry_block_id, cfg.exit_block_id}:
                continue
            created_in_blk: list[str] = []
            for st in blk.statements:
                snid = _stable_id("pdgn", cfg.cfg_id, st.statement_id)
                nkind = _node_kind_for_stmt(blk.kind, st.cst_type)
                lbl = blk.label if len(blk.statements) == 1 else f"{blk.label}:{st.cst_type}"
                nodes.append(
                    PDGNode(
                        node_id=snid,
                        kind=nkind,
                        label=lbl,
                        file_id=cfg.file_id,
                        relative_path=cfg.relative_path,
                        function_symbol_id=cfg.function_symbol_id,
                        function_qualified_name=cfg.qualified_name,
                        cfg_id=cfg.cfg_id,
                        cfg_block_id=blk.block_id,
                        statement_id=st.statement_id,
                        ir_node_id=st.ir_node_id,
                        span=st.span,
                        defined_names=st.defined_names,
                        used_names=st.used_names,
                        call_ir_node_ids=st.call_ir_node_ids,
                        evidence=blk.evidence,
                    )
                )
                created_in_blk.append(snid)
                stmt_id_to_pdg[st.statement_id] = snid
                stmt_pdg_by_block_id.setdefault(blk.block_id, []).append(snid)
                for cid in st.call_ir_node_ids:
                    stmt_pdg_by_call_ir[(cfg.file_id, cid)] = snid
                if blk.kind == CFGBlockKind.ABRUPT_EXIT and blk.label == "return":
                    return_nodes_by_qname.setdefault(cfg.qualified_name, []).append(snid)

            if created_in_blk:
                block_to_primary_pdg[blk.block_id] = created_in_blk[-1]
                block_to_all_pdgs[blk.block_id] = created_in_blk

        # Map statement definitions to statement PDG nodes
        if dfg is not None:
            for d in dfg.definitions:
                if d.statement_id and d.statement_id in stmt_id_to_pdg:
                    def_id_to_pdg[d.def_id] = stmt_id_to_pdg[d.statement_id]

        # Control dependencies from Ferrante post-dominance frontier
        for ctrl_bid, tgt_bid, lbl in dom.control_deps:
            src_pdg = block_to_primary_pdg.get(ctrl_bid)
            if src_pdg is None:
                continue
            for tgt_pdg in block_to_all_pdgs.get(tgt_bid, ()):
                if src_pdg == tgt_pdg:
                    continue
                _add_edge(
                    PDGEdge(
                        edge_id=_stable_id("pdge", cfg.cfg_id, "ctrl", src_pdg, tgt_pdg, lbl),
                        kind=PDGEdgeKind.CONTROL_DEPENDENCY,
                        source_node_id=src_pdg,
                        target_node_id=tgt_pdg,
                        certainty="DEFINITE",
                        reason=lbl or "control_dependence",
                    )
                )

        # Intraprocedural Data + Unknown dependencies from DFG
        if dfg is not None:
            for de in dfg.edges:
                d_src = def_id_to_pdg.get(de.source_def_id)
                d_tgt = stmt_id_to_pdg.get(de.target_statement_id)
                if d_src is None or d_tgt is None:
                    continue
                if de.kind == DataFlowEdgeKind.DEFINITE_DEPENDENCY:
                    pkind = PDGEdgeKind.DATA_DEPENDENCY
                    cert = "DEFINITE"
                elif de.kind == DataFlowEdgeKind.POSSIBLE_DEPENDENCY:
                    pkind = PDGEdgeKind.POSSIBLE_DEPENDENCY
                    cert = "POSSIBLE"
                else:
                    pkind = PDGEdgeKind.UNKNOWN_DEPENDENCY
                    cert = "UNKNOWN"
                _add_edge(
                    PDGEdge(
                        edge_id=_stable_id(
                            "pdge", cfg.cfg_id, pkind.value, d_src, d_tgt, de.edge_id
                        ),
                        kind=pkind,
                        source_node_id=d_src,
                        target_node_id=d_tgt,
                        variable_name=de.variable_name,
                        certainty=cert,
                        reason=de.reason,
                        evidence=de.evidence,
                    )
                )

            for ef in dfg.unknown_effects:
                ef_tgt: str | None = (
                    stmt_id_to_pdg.get(ef.statement_id)
                    if ef.statement_id
                    else block_to_primary_pdg.get(ef.block_id)
                )
                if ef_tgt is None:
                    ef_tgt = entry_id
                _add_edge(
                    PDGEdge(
                        edge_id=_stable_id("pdge", cfg.cfg_id, "effect", ef.effect_id, ef_tgt),
                        kind=PDGEdgeKind.UNKNOWN_DEPENDENCY,
                        source_node_id=entry_id,
                        target_node_id=ef_tgt,
                        variable_name=ef.variable_name,
                        certainty="UNKNOWN",
                        reason=f"{ef.kind.value}:{ef.reason}",
                        evidence=ef.evidence,
                    )
                )

    # Interprocedural CALL / RETURN / UNRESOLVED boundary dependencies
    if interproc_dfg is not None:
        for ip_edge in interproc_dfg.edges:
            call_stmt_pdg = stmt_pdg_by_call_ir.get(
                (ip_edge.caller_file_id, ip_edge.call_ir_node_id)
            )
            if call_stmt_pdg is None:
                continue

            if ip_edge.flow_kind == InterproceduralFlowKind.ARGUMENT_TO_PARAMETER:
                call_tgt: str | None = (
                    param_node_by_qname_and_name.get(
                        (ip_edge.callee_qualified_name, ip_edge.target_variable)
                    )
                    if ip_edge.target_variable
                    else None
                ) or entry_node_by_qname.get(ip_edge.callee_qualified_name)
                if call_tgt is not None:
                    _add_edge(
                        PDGEdge(
                            edge_id=_stable_id(
                                "pdge", "call", ip_edge.edge_id, call_stmt_pdg, call_tgt
                            ),
                            kind=PDGEdgeKind.CALL_DEPENDENCY,
                            source_node_id=call_stmt_pdg,
                            target_node_id=call_tgt,
                            variable_name=ip_edge.target_variable or ip_edge.source_variable,
                            certainty=ip_edge.certainty.value,
                            reason=ip_edge.arg_binding_provenance,
                            evidence=ip_edge.evidence,
                        )
                    )
            elif ip_edge.flow_kind == InterproceduralFlowKind.RETURN_TO_CALLER:
                ret_srcs = return_nodes_by_qname.get(ip_edge.callee_qualified_name) or (
                    [entry_node_by_qname[ip_edge.callee_qualified_name]]
                    if ip_edge.callee_qualified_name in entry_node_by_qname
                    else []
                )
                for rsrc in ret_srcs:
                    _add_edge(
                        PDGEdge(
                            edge_id=_stable_id("pdge", "ret", ip_edge.edge_id, rsrc, call_stmt_pdg),
                            kind=PDGEdgeKind.RETURN_DEPENDENCY,
                            source_node_id=rsrc,
                            target_node_id=call_stmt_pdg,
                            variable_name=ip_edge.target_variable,
                            certainty=ip_edge.certainty.value,
                            reason=ip_edge.return_flow_provenance or "return_propagation",
                            evidence=ip_edge.evidence,
                        )
                    )

        for ub in interproc_dfg.unresolved_boundaries:
            caller_entry = entry_node_by_qname.get(ub.caller_qualified_name)
            matching_stmt: str | None = None
            for (_fid, cid), pid in stmt_pdg_by_call_ir.items():
                if cid == ub.call_ir_node_id:
                    matching_stmt = pid
                    break
            src_pdg = matching_stmt or caller_entry
            if src_pdg is None:
                continue
            b_node_id = _stable_id("pdgn", "boundary", ub.boundary_id)
            nodes.append(
                PDGNode(
                    node_id=b_node_id,
                    kind=PDGNodeKind.UNRESOLVED_BOUNDARY,
                    label=f"{ub.status}:{ub.raw_callee}",
                    file_id=ub.evidence.file_id if ub.evidence else "",
                    relative_path=ub.evidence.relative_path if ub.evidence else "",
                    function_qualified_name=ub.caller_qualified_name,
                    ir_node_id=ub.call_ir_node_id,
                    span=ub.span,
                    evidence=ub.evidence,
                )
            )
            _add_edge(
                PDGEdge(
                    edge_id=_stable_id(
                        "pdge", "unknown_boundary", ub.boundary_id, src_pdg, b_node_id
                    ),
                    kind=PDGEdgeKind.UNKNOWN_DEPENDENCY,
                    source_node_id=src_pdg,
                    target_node_id=b_node_id,
                    certainty=ub.status,
                    reason=ub.reason,
                    evidence=ub.evidence,
                )
            )

    if "INCOMPLETE" in {
        cfg_set.completeness,
        dfg_set.completeness,
        interproc_dfg.completeness if interproc_dfg is not None else "COMPLETE",
    }:
        comp = "INCOMPLETE"
    elif "PARTIAL" in {
        cfg_set.completeness,
        dfg_set.completeness,
        interproc_dfg.completeness if interproc_dfg is not None else "COMPLETE",
    }:
        comp = "PARTIAL"
    else:
        comp = "COMPLETE"

    pdg = ProgramDependenceGraph(
        repo_id=cfg_set.repo_id,
        snapshot_id=cfg_set.snapshot_id,
        nodes=tuple(nodes),
        edges=tuple(edges),
        procedure_dominance=tuple(dom_summaries),
        completeness=comp,
        diagnostics=interproc_dfg.diagnostics if interproc_dfg is not None else (),
    )
    return pdg.model_copy(update={"content_hash": compute_pdg_hash(pdg)})
