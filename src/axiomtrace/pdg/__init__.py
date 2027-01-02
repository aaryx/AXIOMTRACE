"""Evidence-backed Program Dependence Graph package for AXIOMTRACE."""

from axiomtrace.pdg.builder import build_repository_pdg
from axiomtrace.pdg.dominators import DominanceAnalysisResult, compute_dominance_and_control_deps
from axiomtrace.pdg.models import (
    PDGEdge,
    PDGEdgeKind,
    PDGNode,
    PDGNodeKind,
    ProcedureDominanceSummary,
    ProgramDependenceGraph,
)
from axiomtrace.pdg.serialization import compute_pdg_hash, pdg_from_json, pdg_to_json
from axiomtrace.pdg.slicing import (
    ProgramSlice,
    SliceDirection,
    SliceLimits,
    SliceSourceLocation,
    SlicingCriterion,
    compute_program_slice,
)
from axiomtrace.pdg.validation import validate_pdg

__all__ = [
    "DominanceAnalysisResult",
    "PDGEdge",
    "PDGEdgeKind",
    "PDGNode",
    "PDGNodeKind",
    "ProcedureDominanceSummary",
    "ProgramDependenceGraph",
    "ProgramSlice",
    "SliceDirection",
    "SliceLimits",
    "SliceSourceLocation",
    "SlicingCriterion",
    "build_repository_pdg",
    "compute_dominance_and_control_deps",
    "compute_pdg_hash",
    "compute_program_slice",
    "pdg_from_json",
    "pdg_to_json",
    "validate_pdg",
]
