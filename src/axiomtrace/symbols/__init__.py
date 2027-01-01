"""Lexical scopes, deterministic symbol tables, validation, and serialization."""

from axiomtrace.symbols.call_resolver import (
    CallCandidate,
    CallResolutionRecord,
    CallResolutionResult,
    CallTargetStatus,
    resolve_repository_calls,
)
from axiomtrace.symbols.import_resolver import (
    ImportBindingRecord,
    ImportCycleRecord,
    ImportResolutionResult,
    ImportResolutionStatus,
    extract_declared_dependencies,
    resolve_repository_imports,
)
from axiomtrace.symbols.models import (
    ClosureCaptureRecord,
    EvidenceProvenance,
    ModuleSymbolTable,
    ReferenceKind,
    ReferenceRecord,
    ReferenceResolutionStatus,
    RepositorySymbolTable,
    ScopeKind,
    ScopeRecord,
    SymbolKind,
    SymbolRecord,
    SymbolResolutionStatus,
    UnsupportedSymbolConstruct,
)
from axiomtrace.symbols.scope_builder import (
    build_module_symbol_table,
    build_repository_symbol_table,
)
from axiomtrace.symbols.serialization import (
    compute_symbol_table_hash,
    symbol_table_from_json,
    symbol_table_to_json,
)
from axiomtrace.symbols.validation import validate_symbol_table

__all__ = [
    "CallCandidate",
    "CallResolutionRecord",
    "CallResolutionResult",
    "CallTargetStatus",
    "ClosureCaptureRecord",
    "EvidenceProvenance",
    "ImportBindingRecord",
    "ImportCycleRecord",
    "ImportResolutionResult",
    "ImportResolutionStatus",
    "ModuleSymbolTable",
    "ReferenceKind",
    "ReferenceRecord",
    "ReferenceResolutionStatus",
    "RepositorySymbolTable",
    "ScopeKind",
    "ScopeRecord",
    "SymbolKind",
    "SymbolRecord",
    "SymbolResolutionStatus",
    "UnsupportedSymbolConstruct",
    "build_module_symbol_table",
    "build_repository_symbol_table",
    "compute_symbol_table_hash",
    "extract_declared_dependencies",
    "resolve_repository_calls",
    "resolve_repository_imports",
    "symbol_table_from_json",
    "symbol_table_to_json",
    "validate_symbol_table",
]
