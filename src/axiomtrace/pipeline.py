"""Foundation pipeline coordinator connecting Components 1 through 4 and Tiers 1-2."""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, ConfigDict

from axiomtrace.core.limits import ResourceLimits
from axiomtrace.coverage.graph_symbol_coverage import (
    compute_tier3_symbol_coverage,
    compute_tier4_graph_coverage,
    compute_tier5_workflow_coverage,
)
from axiomtrace.coverage.models import (
    Tier1SourceCoverage,
    Tier2ParsingCoverage,
    Tier3SymbolCoverage,
    Tier4GraphCoverage,
    Tier5WorkflowCoverage,
)
from axiomtrace.coverage.parsing_coverage import compute_tier2_parsing_coverage
from axiomtrace.coverage.source_coverage import compute_tier1_source_coverage
from axiomtrace.graphs.models import ProgramGraphDocument
from axiomtrace.graphs.provider import ProgramGraphProvider
from axiomtrace.graphs.rustworkx_provider import RustworkxProgramGraphProvider
from axiomtrace.ingestion.policies import PathSecurityPolicy
from axiomtrace.ingestion.repository import ingest_repository
from axiomtrace.inventory.exclusions import ExclusionPolicy
from axiomtrace.inventory.models import FileStatus, SourceInventoryManifest
from axiomtrace.inventory.scanner import build_source_inventory
from axiomtrace.ir.nodes import IRDocument, IRModule
from axiomtrace.ir.normalization import normalize_parse_result
from axiomtrace.parsing.diagnostics import ParseResult
from axiomtrace.parsing.registry import ParserRegistry
from axiomtrace.symbols.call_resolver import CallResolutionResult, resolve_repository_calls
from axiomtrace.symbols.import_resolver import (
    ImportResolutionResult,
    extract_declared_dependencies,
    resolve_repository_imports,
)
from axiomtrace.symbols.models import RepositorySymbolTable
from axiomtrace.symbols.scope_builder import build_repository_symbol_table
from axiomtrace.workflows.fastapi_extractor import discover_fastapi_workflows
from axiomtrace.workflows.models import FastAPIWorkflowResult


class FoundationRunResult(BaseModel):
    """Deterministic output of running Components 1-4 on a local repository."""

    model_config = ConfigDict(frozen=True)

    manifest: SourceInventoryManifest
    ir_document: IRDocument
    tier1_coverage: Tier1SourceCoverage
    tier2_coverage: Tier2ParsingCoverage


class GraphPipelineRunResult(BaseModel):
    """Deterministic output of Components 1-6 and Semantic Coverage Tiers 1-5."""

    model_config = ConfigDict(frozen=True)

    manifest: SourceInventoryManifest
    ir_document: IRDocument
    symbol_table: RepositorySymbolTable
    import_result: ImportResolutionResult
    call_result: CallResolutionResult
    program_graph: ProgramGraphDocument
    tier1_coverage: Tier1SourceCoverage
    tier2_coverage: Tier2ParsingCoverage
    tier3_coverage: Tier3SymbolCoverage
    tier4_coverage: Tier4GraphCoverage
    tier5_coverage: Tier5WorkflowCoverage
    workflow_result: FastAPIWorkflowResult | None = None


def run_foundation_pipeline(
    repo_root: str | Path,
    *,
    limits: ResourceLimits | None = None,
    path_policy: PathSecurityPolicy | None = None,
    exclusion_policy: ExclusionPolicy | None = None,
) -> FoundationRunResult:
    """Execute read-only ingestion -> inventory -> Python parsing -> IR -> Tier 1-2 coverage."""
    lim = limits or ResourceLimits()
    ing = ingest_repository(repo_root, limits=lim, policy=path_policy)
    manifest = build_source_inventory(ing, policy=exclusion_policy)

    content_by_rel = {
        rec.relative_path: rec.content for rec in ing.discovered_entries if rec.content is not None
    }
    registry = ParserRegistry.default()
    py_parser = registry.get("python")

    parse_results: list[ParseResult] = []
    ir_modules: list[IRModule] = []
    parser_meta_seen: dict[str, object] = {}

    for entry in manifest.entries:
        if entry.detected_language != "python" or entry.status != FileStatus.ELIGIBLE:
            continue
        raw_bytes = content_by_rel.get(entry.relative_path)
        if raw_bytes is None or py_parser is None:
            continue
        pr = py_parser.parse_bytes(entry.file_id, entry.relative_path, raw_bytes, lim)
        parse_results.append(pr)
        parser_meta_seen[pr.metadata.language] = pr.metadata
        ir_modules.append(normalize_parse_result(pr, lim))

    if manifest.discovery_incomplete or any(m.completeness == "INCOMPLETE" for m in ir_modules):
        doc_completeness = "INCOMPLETE"
    elif any(m.completeness == "PARTIAL" for m in ir_modules):
        doc_completeness = "PARTIAL"
    else:
        doc_completeness = "COMPLETE"

    from axiomtrace.parsing.diagnostics import ParserMetadata

    meta_tuple = tuple(m for m in parser_meta_seen.values() if isinstance(m, ParserMetadata))
    ir_doc = IRDocument(
        repo_id=manifest.repo_id,
        snapshot_id=manifest.snapshot_id,
        manifest_snapshot_id=manifest.snapshot_id,
        parser_metadata=meta_tuple,
        modules=tuple(ir_modules),
        completeness=doc_completeness,
    )

    t1 = compute_tier1_source_coverage(
        manifest.entries,
        discovery_incomplete=manifest.discovery_incomplete,
        incomplete_reasons=manifest.incomplete_reasons,
    )
    t2 = compute_tier2_parsing_coverage(
        manifest.entries,
        parse_results,
        discovery_incomplete=manifest.discovery_incomplete,
        incomplete_reasons=manifest.incomplete_reasons,
    )

    return FoundationRunResult(
        manifest=manifest,
        ir_document=ir_doc,
        tier1_coverage=t1,
        tier2_coverage=t2,
    )


def run_graph_pipeline(
    repo_root: str | Path,
    *,
    limits: ResourceLimits | None = None,
    path_policy: PathSecurityPolicy | None = None,
    exclusion_policy: ExclusionPolicy | None = None,
    graph_provider: ProgramGraphProvider | None = None,
) -> GraphPipelineRunResult:
    """Execute read-only ingestion -> IR -> symbols/imports/calls -> program graph + Tiers 1-5."""
    lim = limits or ResourceLimits()
    ing = ingest_repository(repo_root, limits=lim, policy=path_policy)
    manifest = build_source_inventory(ing, policy=exclusion_policy)

    content_by_rel = {
        rec.relative_path: rec.content for rec in ing.discovered_entries if rec.content is not None
    }
    content_by_file_id: dict[str, bytes] = {}
    registry = ParserRegistry.default()
    py_parser = registry.get("python")

    parse_results: list[ParseResult] = []
    ir_modules: list[IRModule] = []
    parser_meta_seen: dict[str, object] = {}

    for entry in manifest.entries:
        if entry.detected_language != "python" or entry.status != FileStatus.ELIGIBLE:
            continue
        raw_bytes = content_by_rel.get(entry.relative_path)
        if raw_bytes is None or py_parser is None:
            continue
        content_by_file_id[entry.file_id] = raw_bytes
        pr = py_parser.parse_bytes(entry.file_id, entry.relative_path, raw_bytes, lim)
        parse_results.append(pr)
        parser_meta_seen[pr.metadata.language] = pr.metadata
        ir_modules.append(normalize_parse_result(pr, lim))

    if manifest.discovery_incomplete or any(m.completeness == "INCOMPLETE" for m in ir_modules):
        doc_completeness = "INCOMPLETE"
    elif any(m.completeness == "PARTIAL" for m in ir_modules):
        doc_completeness = "PARTIAL"
    else:
        doc_completeness = "COMPLETE"

    from axiomtrace.parsing.diagnostics import ParserMetadata

    meta_tuple = tuple(m for m in parser_meta_seen.values() if isinstance(m, ParserMetadata))
    ir_doc = IRDocument(
        repo_id=manifest.repo_id,
        snapshot_id=manifest.snapshot_id,
        manifest_snapshot_id=manifest.snapshot_id,
        parser_metadata=meta_tuple,
        modules=tuple(ir_modules),
        completeness=doc_completeness,
    )

    sym_table = build_repository_symbol_table(ir_doc, source_by_file_id=content_by_file_id)
    pyproject_candidate = Path(ing.resolved_root) / "pyproject.toml"
    declared = (
        extract_declared_dependencies(pyproject_candidate)
        if any(e.relative_path == "pyproject.toml" for e in manifest.entries)
        else frozenset()
    )
    imp_res = resolve_repository_imports(
        ir_doc,
        sym_table,
        declared_dependencies=declared,
        source_by_file_id=content_by_file_id,
    )
    call_res = resolve_repository_calls(
        ir_doc,
        sym_table,
        imp_res,
        source_by_file_id=content_by_file_id,
    )
    provider = graph_provider or RustworkxProgramGraphProvider()
    graph = provider.build_graph(ir_doc, sym_table, imp_res, call_res)

    t1 = compute_tier1_source_coverage(
        manifest.entries,
        discovery_incomplete=manifest.discovery_incomplete,
        incomplete_reasons=manifest.incomplete_reasons,
    )
    t2 = compute_tier2_parsing_coverage(
        manifest.entries,
        parse_results,
        discovery_incomplete=manifest.discovery_incomplete,
        incomplete_reasons=manifest.incomplete_reasons,
    )
    t3 = compute_tier3_symbol_coverage(
        sym_table,
        imp_res,
        discovery_incomplete=manifest.discovery_incomplete,
        incomplete_reasons=manifest.incomplete_reasons,
    )
    t4 = compute_tier4_graph_coverage(
        call_res,
        graph,
        discovery_incomplete=manifest.discovery_incomplete,
        incomplete_reasons=manifest.incomplete_reasons,
    )
    wf_res = discover_fastapi_workflows(
        ir_doc,
        sym_table,
        call_res,
        import_result=imp_res,
        source_by_file_id=content_by_file_id,
    )
    t5 = compute_tier5_workflow_coverage(
        wf_res,
        discovery_incomplete=manifest.discovery_incomplete,
        incomplete_reasons=manifest.incomplete_reasons,
    )

    return GraphPipelineRunResult(
        manifest=manifest,
        ir_document=ir_doc,
        symbol_table=sym_table,
        import_result=imp_res,
        call_result=call_res,
        program_graph=graph,
        tier1_coverage=t1,
        tier2_coverage=t2,
        tier3_coverage=t3,
        tier4_coverage=t4,
        tier5_coverage=t5,
        workflow_result=wf_res,
    )
