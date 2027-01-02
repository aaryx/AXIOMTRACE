"""Bounded cross-file interprocedural data-flow analysis and callee summaries."""

from __future__ import annotations

import hashlib
from collections import deque
from enum import StrEnum

from pydantic import BaseModel, ConfigDict

from axiomtrace.cfg.models import CFGBlockKind, FunctionCFG, RepositoryCFGSet
from axiomtrace.core.diagnostics import (
    Diagnostic,
    DiagnosticCode,
    DiagnosticSeverity,
)
from axiomtrace.dfg.models import FunctionDFG, RepositoryDFGSet
from axiomtrace.ir.nodes import IRDocument, IRModule, IRNode, IRNodeKind
from axiomtrace.ir.source_span import SourceSpan
from axiomtrace.symbols.call_resolver import (
    CallCandidate,
    CallResolutionRecord,
    CallResolutionResult,
    CallTargetStatus,
)
from axiomtrace.symbols.models import (
    EvidenceProvenance,
    RepositorySymbolTable,
    ScopeRecord,
    SymbolKind,
    SymbolRecord,
)


class InterproceduralFlowKind(StrEnum):
    """Cross-function data-flow relation categories."""

    ARGUMENT_TO_PARAMETER = "ARGUMENT_TO_PARAMETER"
    RETURN_TO_CALLER = "RETURN_TO_CALLER"
    UNRESOLVED_CALL_FLOW = "UNRESOLVED_CALL_FLOW"


class FlowCertainty(StrEnum):
    """Conservative certainty level for every interprocedural flow edge."""

    DEFINITE_RESOLVED = "DEFINITE_RESOLVED"
    CANDIDATE_AMBIGUOUS = "CANDIDATE_AMBIGUOUS"
    CONTEXT_INSENSITIVE_APPROXIMATION = "CONTEXT_INSENSITIVE_APPROXIMATION"
    UNRESOLVED = "UNRESOLVED"
    EXTERNAL = "EXTERNAL"
    UNSUPPORTED = "UNSUPPORTED"


class InterproceduralLimits(BaseModel):
    """Explicit analysis bounds guaranteeing termination and visible INCOMPLETE status."""

    model_config = ConfigDict(frozen=True)

    max_call_depth: int = 8
    max_contexts: int = 512
    max_summaries: int = 512
    max_edges: int = 4096
    max_worklist_iterations: int = 512


class CalleeSummary(BaseModel):
    """Context-insensitive parameter-to-return and effect summary for one callable."""

    model_config = ConfigDict(frozen=True)

    summary_id: str
    function_symbol_id: str | None = None
    qualified_name: str
    file_id: str
    relative_path: str
    parameter_names: tuple[str, ...] = ()
    params_reaching_return: tuple[str, ...] = ()
    returns_constant_only: bool = False
    unknown_effects_count: int = 0
    is_context_insensitive: bool = True
    summary_complete: bool = True


class InterproceduralFlowEdge(BaseModel):
    """Evidence-backed cross-procedure argument or return flow edge."""

    model_config = ConfigDict(frozen=True)

    edge_id: str
    flow_kind: InterproceduralFlowKind
    certainty: FlowCertainty
    call_id: str
    call_ir_node_id: str
    caller_symbol_id: str | None = None
    caller_qualified_name: str
    caller_file_id: str
    callee_symbol_id: str | None = None
    callee_qualified_name: str
    callee_file_id: str | None = None
    summary_id: str | None = None
    source_variable: str | None = None
    target_variable: str | None = None
    call_span: SourceSpan
    arg_binding_provenance: str
    return_flow_provenance: str | None = None
    evidence: EvidenceProvenance | None = None


class UnresolvedFlowBoundary(BaseModel):
    """Explicit boundary record for external, unresolved, or unsupported-arg call sites."""

    model_config = ConfigDict(frozen=True)

    boundary_id: str
    call_id: str
    call_ir_node_id: str
    caller_qualified_name: str
    raw_callee: str
    status: str
    reason: str
    span: SourceSpan
    evidence: EvidenceProvenance | None = None


class InterproceduralDFGResult(BaseModel):
    """Complete bounded interprocedural data-flow analysis output."""

    model_config = ConfigDict(frozen=True)

    schema_version: str = "axiomtrace.ipdfg.v1"
    repo_id: str
    snapshot_id: str
    callee_summaries: tuple[CalleeSummary, ...] = ()
    edges: tuple[InterproceduralFlowEdge, ...] = ()
    unresolved_boundaries: tuple[UnresolvedFlowBoundary, ...] = ()
    detected_cycles: tuple[tuple[str, ...], ...] = ()
    worklist_iterations: int = 0
    converged: bool = True
    bounds_exceeded: bool = False
    bound_violation_reasons: tuple[str, ...] = ()
    completeness: str = "COMPLETE"
    diagnostics: tuple[Diagnostic, ...] = ()


def _stable_id(prefix: str, *parts: str) -> str:
    h = hashlib.sha256()
    for p in parts:
        h.update(p.encode("utf-8"))
        h.update(b"\x00")
    return f"{prefix}_{h.hexdigest()[:24]}"


def _extract_names_in_subtree(node: IRNode, by_id: dict[str, IRNode]) -> list[str]:
    names: list[str] = []
    stack = [node]
    while stack:
        cur = stack.pop()
        if cur.kind == IRNodeKind.NAME_REF and cur.symbol_name and cur.symbol_name not in names:
            names.append(cur.symbol_name)
        for cid in reversed(cur.child_ids):
            ch = by_id.get(cid)
            if ch is not None:
                stack.append(ch)
    return names


def _params_for_function(
    cfg: FunctionCFG,
    sym_by_scope: dict[str, list[SymbolRecord]],
    scope_by_ir: dict[str, ScopeRecord],
) -> tuple[str, ...]:
    sc = scope_by_ir.get(cfg.ir_node_id)
    if sc is None:
        return ()
    params = [s for s in sym_by_scope.get(sc.scope_id, ()) if s.kind == SymbolKind.PARAMETER]
    params.sort(key=lambda s: s.declaration_span.start_byte)
    return tuple(p.name for p in params)


def _compute_initial_params_reaching_return(
    dfg: FunctionDFG,
    cfg: FunctionCFG,
) -> set[str]:
    """Trace intraprocedural DFG backward from return blocks to parameter definitions."""
    ret_block_ids = {
        b.block_id for b in cfg.blocks if b.kind == CFGBlockKind.ABRUPT_EXIT and b.label == "return"
    }
    if not ret_block_ids:
        return set()

    def_by_id = {d.def_id: d for d in dfg.definitions}
    uses_by_stmt: dict[str, list] = {}
    for u in dfg.uses:
        uses_by_stmt.setdefault(u.statement_id, []).append(u)

    queue: deque = deque()
    for u in dfg.uses:
        if u.block_id in ret_block_ids:
            queue.append(u)

    visited_defs: set[str] = set()
    visited_stmts: set[str] = set()
    reaching_params: set[str] = set()

    while queue:
        u = queue.popleft()
        for did in u.reaching_def_ids:
            if did in visited_defs:
                continue
            visited_defs.add(did)
            d = def_by_id.get(did)
            if d is None:
                continue
            if d.def_kind.value == "PARAMETER":
                reaching_params.add(d.variable_name)
            elif d.statement_id and d.statement_id not in visited_stmts:
                visited_stmts.add(d.statement_id)
                for upstream_use in uses_by_stmt.get(d.statement_id, ()):
                    queue.append(upstream_use)
    return reaching_params


def build_interprocedural_dfg(
    dfg_set: RepositoryDFGSet,
    cfg_set: RepositoryCFGSet,
    ir_document: IRDocument,
    symbol_table: RepositorySymbolTable,
    call_result: CallResolutionResult,
    *,
    limits: InterproceduralLimits | None = None,
) -> InterproceduralDFGResult:
    """Compute bounded cross-file callee summaries and argument/return data-flow edges."""
    lim = limits or InterproceduralLimits()
    bound_reasons: list[str] = []
    diagnostics: list[Diagnostic] = []

    ir_by_file: dict[str, IRModule] = {m.file_id: m for m in ir_document.modules}
    node_by_file_id: dict[str, dict[str, IRNode]] = {
        fid: {n.node_id: n for n in mod.nodes} for fid, mod in ir_by_file.items()
    }

    scope_by_ir: dict[str, ScopeRecord] = {}
    sym_by_scope: dict[str, list[SymbolRecord]] = {}
    sym_by_id: dict[str, SymbolRecord] = {}
    for ms in symbol_table.modules:
        for sc in ms.scopes:
            scope_by_ir[sc.ir_node_id] = sc
        for sy in ms.symbols:
            sym_by_scope.setdefault(sy.scope_id, []).append(sy)
            sym_by_id[sy.symbol_id] = sy

    cfg_by_id = {c.cfg_id: c for c in cfg_set.function_cfgs}
    dfg_by_sym: dict[str, FunctionDFG] = {}
    dfg_by_qname: dict[str, FunctionDFG] = {}
    dfg_by_ir: dict[str, FunctionDFG] = {}
    for dfg in dfg_set.function_dfgs:
        dfg_by_qname[dfg.qualified_name] = dfg
        cfg = cfg_by_id.get(dfg.cfg_id)
        if cfg is not None:
            dfg_by_ir[cfg.ir_node_id] = dfg
        if dfg.function_symbol_id:
            dfg_by_sym[dfg.function_symbol_id] = dfg

    # Collect LHS target var assigned by call expressions in statements (e.g. `total = fn(...)`)
    assigned_target_by_call_ir: dict[tuple[str, str], str] = {}
    for mod in ir_document.modules:
        by_id = node_by_file_id[mod.file_id]
        for node in mod.nodes:
            if node.kind == IRNodeKind.ASSIGNMENT and len(node.child_ids) >= 2:
                lhs = by_id.get(node.child_ids[0])
                rhs = by_id.get(node.child_ids[-1])
                if (
                    lhs is not None
                    and lhs.kind == IRNodeKind.NAME_REF
                    and lhs.symbol_name
                    and rhs is not None
                    and rhs.kind == IRNodeKind.CALL
                ):
                    assigned_target_by_call_ir[(mod.file_id, rhs.node_id)] = lhs.symbol_name

    # Build call adjacency for depth & cycle detection
    calls_by_caller_sym: dict[str, list[CallResolutionRecord]] = {}
    for crec in call_result.calls:
        if crec.caller_symbol_id:
            calls_by_caller_sym.setdefault(crec.caller_symbol_id, []).append(crec)

    # Detect cycles cleanly via bounded DFS
    detected_cycles: list[tuple[str, ...]] = []
    seen_cycle_keys: set[tuple[str, ...]] = set()
    global_visiting_state: dict[str, int] = {}  # 0=unvisited, 1=active, 2=done

    def _dfs_cycles(sym_id: str, path: list[str], depth: int) -> None:
        if depth > lim.max_call_depth:
            if "max_call_depth_exceeded" not in bound_reasons:
                bound_reasons.append("max_call_depth_exceeded")
            return
        global_visiting_state[sym_id] = 1
        for crec in calls_by_caller_sym.get(sym_id, ()):
            targets: list[CallCandidate] = []
            if crec.target is not None:
                targets.append(crec.target)
            targets.extend(crec.candidates)
            for tgt in targets:
                if tgt.symbol_id is None:
                    continue
                if tgt.symbol_id in path:
                    idx = path.index(tgt.symbol_id)
                    raw_cycle = path[idx:] + [tgt.symbol_id]
                    qcycle = tuple(
                        dfg_by_sym[s].qualified_name if s in dfg_by_sym else s for s in raw_cycle
                    )
                    canon = tuple(sorted(set(qcycle)))
                    if canon not in seen_cycle_keys:
                        seen_cycle_keys.add(canon)
                        detected_cycles.append(qcycle)
                elif global_visiting_state.get(tgt.symbol_id, 0) == 0:
                    _dfs_cycles(tgt.symbol_id, [*path, tgt.symbol_id], depth + 1)
        global_visiting_state[sym_id] = 2

    for sym_id in sorted(dfg_by_sym):
        if global_visiting_state.get(sym_id, 0) == 0:
            _dfs_cycles(sym_id, [sym_id], 0)

    # Initialize summaries with bounded fixed-point iteration for recursive parameter->return propagation
    param_names_by_dfg_id: dict[str, tuple[str, ...]] = {}
    params_to_ret: dict[str, set[str]] = {}
    for dfg in dfg_set.function_dfgs:
        cfg = cfg_by_id[dfg.cfg_id]
        param_names_by_dfg_id[dfg.dfg_id] = _params_for_function(cfg, sym_by_scope, scope_by_ir)
        params_to_ret[dfg.dfg_id] = _compute_initial_params_reaching_return(dfg, cfg)

    # Iterative worklist propagation: if caller return depends on callee result whose summary has params_to_ret
    iterations = 0
    converged = True
    work_q: deque[FunctionDFG] = deque(dfg_set.function_dfgs)
    in_q: set[str] = {d.dfg_id for d in work_q}

    callers_of_callee_sym: dict[str, set[str]] = {}
    for crec in call_result.calls:
        if not crec.caller_symbol_id:
            continue
        if crec.target and crec.target.symbol_id:
            callers_of_callee_sym.setdefault(crec.target.symbol_id, set()).add(
                crec.caller_symbol_id
            )
        for cand in crec.candidates:
            if cand.symbol_id:
                callers_of_callee_sym.setdefault(cand.symbol_id, set()).add(crec.caller_symbol_id)

    while work_q:
        if iterations >= lim.max_worklist_iterations:
            converged = False
            if "max_worklist_iterations_exceeded" not in bound_reasons:
                bound_reasons.append("max_worklist_iterations_exceeded")
            break
        iterations += 1
        dfg = work_q.popleft()
        in_q.discard(dfg.dfg_id)
        if not dfg.function_symbol_id:
            continue

        changed = False
        cfg = cfg_by_id[dfg.cfg_id]
        ret_call_ids = {
            cid
            for blk in cfg.blocks
            if blk.kind == CFGBlockKind.ABRUPT_EXIT and blk.label == "return"
            for st in blk.statements
            for cid in st.call_ir_node_ids
        }
        by_id = node_by_file_id.get(dfg.file_id, {})
        for crec in calls_by_caller_sym.get(dfg.function_symbol_id, ()):
            if crec.call_ir_node_id not in ret_call_ids:
                continue
            call_node = by_id.get(crec.call_ir_node_id)
            if call_node is None:
                continue
            # Check if callee's summary forwards parameters that flow from caller parameters
            targets = ([crec.target] if crec.target else []) + list(crec.candidates)
            for tgt in targets:
                callee_dfg = dfg_by_sym.get(tgt.symbol_id) if tgt.symbol_id else None
                if callee_dfg is None:
                    continue
                if params_to_ret.get(callee_dfg.dfg_id):
                    c_params = param_names_by_dfg_id[dfg.dfg_id]
                    for arg_id in call_node.child_ids[1:]:
                        arg_node = by_id.get(arg_id)
                        if arg_node is None:
                            continue
                        for nm in _extract_names_in_subtree(arg_node, by_id):
                            if nm in c_params and nm not in params_to_ret[dfg.dfg_id]:
                                params_to_ret[dfg.dfg_id].add(nm)
                                changed = True

        if changed:
            for up_sym in callers_of_callee_sym.get(dfg.function_symbol_id, ()):
                up_dfg = dfg_by_sym.get(up_sym)
                if up_dfg is not None and up_dfg.dfg_id not in in_q:
                    work_q.append(up_dfg)
                    in_q.add(up_dfg.dfg_id)

    # Materialize bounded summaries
    summaries: list[CalleeSummary] = []
    summary_id_by_dfg: dict[str, str] = {}
    for dfg in sorted(dfg_set.function_dfgs, key=lambda d: (d.qualified_name, d.dfg_id)):
        if dfg.function_name == "<module>":
            continue
        if len(summaries) >= lim.max_summaries:
            if "max_summaries_exceeded" not in bound_reasons:
                bound_reasons.append("max_summaries_exceeded")
            break
        sid = _stable_id("ipsum", dfg.dfg_id, dfg.qualified_name)
        summary_id_by_dfg[dfg.dfg_id] = sid
        p_ret = tuple(sorted(params_to_ret.get(dfg.dfg_id, set())))
        summaries.append(
            CalleeSummary(
                summary_id=sid,
                function_symbol_id=dfg.function_symbol_id,
                qualified_name=dfg.qualified_name,
                file_id=dfg.file_id,
                relative_path=dfg.relative_path,
                parameter_names=param_names_by_dfg_id[dfg.dfg_id],
                params_reaching_return=p_ret,
                returns_constant_only=not bool(p_ret),
                unknown_effects_count=len(dfg.unknown_effects),
                is_context_insensitive=True,
                summary_complete=converged and dfg.completeness == "COMPLETE",
            )
        )

    # Materialize interprocedural edges and unresolved boundaries deterministically
    edges: list[InterproceduralFlowEdge] = []
    boundaries: list[UnresolvedFlowBoundary] = []
    contexts_processed = 0

    for crec in sorted(
        call_result.calls, key=lambda c: (c.caller_relative_path, c.call_span.start_byte)
    ):
        if contexts_processed >= lim.max_contexts:
            if "max_contexts_exceeded" not in bound_reasons:
                bound_reasons.append("max_contexts_exceeded")
            break
        contexts_processed += 1

        caller_sym = sym_by_id.get(crec.caller_symbol_id) if crec.caller_symbol_id else None
        caller_qname = caller_sym.qualified_name if caller_sym is not None else crec.caller_module
        by_id = node_by_file_id.get(crec.caller_file_id, {})
        call_node = by_id.get(crec.call_ir_node_id)

        if crec.status in {
            CallTargetStatus.EXTERNAL,
            CallTargetStatus.UNRESOLVED,
            CallTargetStatus.UNSUPPORTED,
        }:
            boundaries.append(
                UnresolvedFlowBoundary(
                    boundary_id=_stable_id("ipb", crec.call_id, crec.status.value),
                    call_id=crec.call_id,
                    call_ir_node_id=crec.call_ir_node_id,
                    caller_qualified_name=caller_qname,
                    raw_callee=crec.raw_callee,
                    status=crec.status.value,
                    reason=crec.resolution_reason,
                    span=crec.call_span,
                    evidence=crec.evidence,
                )
            )
            continue

        resolved_targets: list[tuple[CallCandidate, FlowCertainty]] = []
        if crec.status == CallTargetStatus.RESOLVED and crec.target is not None:
            resolved_targets.append((crec.target, FlowCertainty.DEFINITE_RESOLVED))
        elif crec.status == CallTargetStatus.MULTIPLE_CANDIDATES:
            for cand in crec.candidates:
                resolved_targets.append((cand, FlowCertainty.CANDIDATE_AMBIGUOUS))

        lhs_target = assigned_target_by_call_ir.get((crec.caller_file_id, crec.call_ir_node_id))

        for tgt, base_certainty in resolved_targets:
            callee_dfg = dfg_by_sym.get(tgt.symbol_id) if tgt.symbol_id else None
            if callee_dfg is None:
                callee_dfg = dfg_by_qname.get(tgt.qualified_name)
            if callee_dfg is None:
                continue

            callee_params = list(param_names_by_dfg_id.get(callee_dfg.dfg_id, ()))
            callee_sym = sym_by_id.get(tgt.symbol_id) if tgt.symbol_id else None
            is_method_attr_call = (
                call_node is not None
                and bool(call_node.child_ids)
                and (callee_node := by_id.get(call_node.child_ids[0])) is not None
                and callee_node.kind == IRNodeKind.ATTRIBUTE
                and callee_sym is not None
                and callee_sym.kind == SymbolKind.METHOD
                and callee_params
                and callee_params[0] in {"self", "cls"}
            )
            effective_params = callee_params[1:] if is_method_attr_call else callee_params
            sum_id = summary_id_by_dfg.get(callee_dfg.dfg_id)

            # Argument-to-parameter edges
            if call_node is not None:
                pos_idx = 0
                for arg_cid in call_node.child_ids[1:]:
                    arg_node = by_id.get(arg_cid)
                    if arg_node is None:
                        continue
                    if arg_node.cst_type in {"list_splat", "dictionary_splat"}:
                        boundaries.append(
                            UnresolvedFlowBoundary(
                                boundary_id=_stable_id(
                                    "ipb", crec.call_id, arg_node.node_id, arg_node.cst_type
                                ),
                                call_id=crec.call_id,
                                call_ir_node_id=crec.call_ir_node_id,
                                caller_qualified_name=caller_qname,
                                raw_callee=crec.raw_callee,
                                status="UNSUPPORTED_ARG_BINDING",
                                reason=f"star_args_or_kwargs_unsupported:{arg_node.cst_type}",
                                span=arg_node.span,
                                evidence=crec.evidence,
                            )
                        )
                        continue

                    target_param: str | None = None
                    arg_expr_node = arg_node
                    bind_rule = "positional_arg_binding"
                    if arg_node.cst_type == "keyword_argument" and len(arg_node.child_ids) >= 2:
                        kw_name = by_id.get(arg_node.child_ids[0])
                        target_param = kw_name.symbol_name if kw_name else None
                        arg_expr_node = by_id.get(arg_node.child_ids[-1]) or arg_node
                        bind_rule = "keyword_arg_binding"
                    else:
                        if pos_idx < len(effective_params):
                            target_param = effective_params[pos_idx]
                        pos_idx += 1

                    src_names = _extract_names_in_subtree(arg_expr_node, by_id)
                    src_var = src_names[0] if src_names else None
                    if len(edges) >= lim.max_edges:
                        if "max_edges_exceeded" not in bound_reasons:
                            bound_reasons.append("max_edges_exceeded")
                        break
                    edges.append(
                        InterproceduralFlowEdge(
                            edge_id=_stable_id(
                                "ipe",
                                crec.call_id,
                                callee_dfg.dfg_id,
                                arg_node.node_id,
                                target_param or "",
                            ),
                            flow_kind=InterproceduralFlowKind.ARGUMENT_TO_PARAMETER,
                            certainty=base_certainty,
                            call_id=crec.call_id,
                            call_ir_node_id=crec.call_ir_node_id,
                            caller_symbol_id=crec.caller_symbol_id,
                            caller_qualified_name=caller_qname,
                            caller_file_id=crec.caller_file_id,
                            callee_symbol_id=callee_dfg.function_symbol_id,
                            callee_qualified_name=callee_dfg.qualified_name,
                            callee_file_id=callee_dfg.file_id,
                            summary_id=sum_id,
                            source_variable=src_var,
                            target_variable=target_param,
                            call_span=crec.call_span,
                            arg_binding_provenance=f"{bind_rule}:{src_var}->{target_param}",
                            evidence=crec.evidence,
                        )
                    )

            # Return propagation edge (marked context-insensitive approximation when single resolved)
            if params_to_ret.get(callee_dfg.dfg_id) or lhs_target is not None:
                if len(edges) >= lim.max_edges:
                    if "max_edges_exceeded" not in bound_reasons:
                        bound_reasons.append("max_edges_exceeded")
                    break
                ret_cert = (
                    FlowCertainty.CANDIDATE_AMBIGUOUS
                    if base_certainty == FlowCertainty.CANDIDATE_AMBIGUOUS
                    else FlowCertainty.CONTEXT_INSENSITIVE_APPROXIMATION
                )
                edges.append(
                    InterproceduralFlowEdge(
                        edge_id=_stable_id(
                            "ipe", crec.call_id, callee_dfg.dfg_id, "return", lhs_target or ""
                        ),
                        flow_kind=InterproceduralFlowKind.RETURN_TO_CALLER,
                        certainty=ret_cert,
                        call_id=crec.call_id,
                        call_ir_node_id=crec.call_ir_node_id,
                        caller_symbol_id=crec.caller_symbol_id,
                        caller_qualified_name=caller_qname,
                        caller_file_id=crec.caller_file_id,
                        callee_symbol_id=callee_dfg.function_symbol_id,
                        callee_qualified_name=callee_dfg.qualified_name,
                        callee_file_id=callee_dfg.file_id,
                        summary_id=sum_id,
                        source_variable="return",
                        target_variable=lhs_target,
                        call_span=crec.call_span,
                        arg_binding_provenance="callee_return_summary",
                        return_flow_provenance=f"context_insensitive_summary:{callee_dfg.qualified_name}->{lhs_target}",
                        evidence=crec.evidence,
                    )
                )

    bounds_exceeded = bool(bound_reasons)
    if bounds_exceeded:
        for br in bound_reasons:
            diagnostics.append(
                Diagnostic(
                    code=DiagnosticCode.RESOURCE_LIMIT_EXCEEDED,
                    severity=DiagnosticSeverity.WARNING,
                    message=f"Interprocedural DFG bound exceeded: {br}",
                )
            )

    if bounds_exceeded or not converged or dfg_set.completeness == "INCOMPLETE":
        comp = "INCOMPLETE"
    elif boundaries or dfg_set.completeness == "PARTIAL":
        comp = "PARTIAL"
    else:
        comp = "COMPLETE"

    return InterproceduralDFGResult(
        repo_id=dfg_set.repo_id,
        snapshot_id=dfg_set.snapshot_id,
        callee_summaries=tuple(summaries),
        edges=tuple(edges),
        unresolved_boundaries=tuple(boundaries),
        detected_cycles=tuple(detected_cycles),
        worklist_iterations=iterations,
        converged=converged,
        bounds_exceeded=bounds_exceeded,
        bound_violation_reasons=tuple(bound_reasons),
        completeness=comp,
        diagnostics=tuple(diagnostics),
    )
