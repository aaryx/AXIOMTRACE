"""Static framework workflow discovery package for AXIOMTRACE."""

from axiomtrace.workflows.fastapi_extractor import discover_fastapi_workflows
from axiomtrace.workflows.models import (
    FastAPIAppRecord,
    FastAPIRouterInclude,
    FastAPIRouterRecord,
    FastAPIWorkflowResult,
    WorkflowDependencySpec,
    WorkflowEntrypoint,
    WorkflowGraphEdge,
    WorkflowUncertaintyKind,
    WorkflowUncertaintyRecord,
)

__all__ = [
    "FastAPIAppRecord",
    "FastAPIRouterInclude",
    "FastAPIRouterRecord",
    "FastAPIWorkflowResult",
    "WorkflowDependencySpec",
    "WorkflowEntrypoint",
    "WorkflowGraphEdge",
    "WorkflowUncertaintyKind",
    "WorkflowUncertaintyRecord",
    "discover_fastapi_workflows",
]
