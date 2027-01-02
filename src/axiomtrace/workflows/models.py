"""Typed schemas for static FastAPI workflow entry points and uncertainty tracking."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict

from axiomtrace.core.diagnostics import Diagnostic
from axiomtrace.ir.source_span import SourceSpan
from axiomtrace.symbols.models import EvidenceProvenance


class WorkflowUncertaintyKind(StrEnum):
    """Explicit categories for workflow discovery gaps and external boundaries."""

    DYNAMIC_ROUTE_PATH = "DYNAMIC_ROUTE_PATH"
    DYNAMIC_DECORATOR = "DYNAMIC_DECORATOR"
    DYNAMIC_ROUTER = "DYNAMIC_ROUTER"
    UNRESOLVED_DEPENDENCY = "UNRESOLVED_DEPENDENCY"
    MIDDLEWARE_UNMODELED = "MIDDLEWARE_UNMODELED"
    EXTERNAL_OR_DB_EFFECT = "EXTERNAL_OR_DB_EFFECT"
    INCOMPLETE_CALL_GRAPH = "INCOMPLETE_CALL_GRAPH"


class FastAPIAppRecord(BaseModel):
    """Statically identified FastAPI application declaration."""

    model_config = ConfigDict(frozen=True)

    app_id: str
    variable_name: str
    qualified_name: str
    file_id: str
    relative_path: str
    span: SourceSpan


class FastAPIRouterRecord(BaseModel):
    """Statically identified FastAPI APIRouter declaration."""

    model_config = ConfigDict(frozen=True)

    router_id: str
    variable_name: str
    qualified_name: str
    symbol_id: str | None = None
    file_id: str
    relative_path: str
    prefix: str = ""
    prefix_is_static: bool = True
    dependency_targets: tuple[str, ...] = ()
    span: SourceSpan


class FastAPIRouterInclude(BaseModel):
    """Statically identified app.include_router or router.include_router wiring."""

    model_config = ConfigDict(frozen=True)

    include_id: str
    parent_var_name: str
    router_raw_expr: str
    router_symbol_id: str | None = None
    prefix: str = ""
    prefix_is_static: bool = True
    file_id: str
    relative_path: str
    span: SourceSpan


class WorkflowDependencySpec(BaseModel):
    """Statically identified FastAPI Depends(...) dependency binding."""

    model_config = ConfigDict(frozen=True)

    dep_id: str
    source_kind: str  # ROUTER | INCLUDE_ROUTER | DECORATOR | PARAMETER
    raw_target: str
    resolved_symbol_id: str | None = None
    resolved_qualified_name: str | None = None
    is_resolved: bool
    span: SourceSpan
    evidence: EvidenceProvenance | None = None


class WorkflowGraphEdge(BaseModel):
    """Directed edge in discovered static FastAPI workflow call graph."""

    model_config = ConfigDict(frozen=True)

    edge_id: str
    kind: str  # ENTRYPOINT_CALLS | DEPENDS_ON | SERVICE_CALLS
    source_qualified_name: str
    target_qualified_name: str
    certainty: str
    call_ir_node_id: str | None = None
    span: SourceSpan | None = None


class WorkflowUncertaintyRecord(BaseModel):
    """Preserved uncertainty boundary encountered during static workflow extraction."""

    model_config = ConfigDict(frozen=True)

    uncertainty_id: str
    kind: WorkflowUncertaintyKind
    file_id: str
    relative_path: str
    qualified_name: str | None = None
    detail: str
    span: SourceSpan | None = None
    evidence: EvidenceProvenance | None = None


class WorkflowEntrypoint(BaseModel):
    """Discovered FastAPI route handler with router prefix, dependencies, and call reachability."""

    model_config = ConfigDict(frozen=True)

    entrypoint_id: str
    framework: str = "fastapi"
    http_method: str
    route_path: str
    router_prefix: str = ""
    full_path: str
    path_is_static: bool = True
    router_var_name: str
    handler_name: str
    handler_qualified_name: str
    handler_symbol_id: str | None = None
    file_id: str
    relative_path: str
    span: SourceSpan
    dependencies: tuple[WorkflowDependencySpec, ...] = ()
    resolved_dependency_targets: tuple[str, ...] = ()
    unresolved_dependency_targets: tuple[str, ...] = ()
    reachable_service_qualified_names: tuple[str, ...] = ()
    workflow_edge_ids: tuple[str, ...] = ()
    invariant_verified: bool = False
    verification_disclaimer: str = (
        "Static workflow discovery only; business invariants not yet verified"
    )
    evidence: EvidenceProvenance | None = None


class FastAPIWorkflowResult(BaseModel):
    """Complete deterministic FastAPI static workflow discovery result."""

    model_config = ConfigDict(frozen=True)

    schema_version: str = "axiomtrace.workflows.v1"
    repo_id: str
    snapshot_id: str
    apps: tuple[FastAPIAppRecord, ...] = ()
    routers: tuple[FastAPIRouterRecord, ...] = ()
    router_includes: tuple[FastAPIRouterInclude, ...] = ()
    entrypoints: tuple[WorkflowEntrypoint, ...] = ()
    workflow_edges: tuple[WorkflowGraphEdge, ...] = ()
    uncertainties: tuple[WorkflowUncertaintyRecord, ...] = ()
    unmapped_route_candidates: int = 0
    completeness: str = "COMPLETE"
    diagnostics: tuple[Diagnostic, ...] = ()
