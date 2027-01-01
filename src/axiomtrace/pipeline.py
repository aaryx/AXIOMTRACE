"""Foundation pipeline coordinator connecting Components 1 through 4 and Tiers 1-2."""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, ConfigDict

from axiomtrace.core.limits import ResourceLimits
from axiomtrace.coverage.models import Tier1SourceCoverage, Tier2ParsingCoverage
from axiomtrace.coverage.parsing_coverage import compute_tier2_parsing_coverage
from axiomtrace.coverage.source_coverage import compute_tier1_source_coverage
from axiomtrace.ingestion.policies import PathSecurityPolicy
from axiomtrace.ingestion.repository import ingest_repository
from axiomtrace.inventory.exclusions import ExclusionPolicy
from axiomtrace.inventory.models import FileStatus, SourceInventoryManifest
from axiomtrace.inventory.scanner import build_source_inventory
from axiomtrace.ir.nodes import IRDocument, IRModule
from axiomtrace.ir.normalization import normalize_parse_result
from axiomtrace.parsing.diagnostics import ParseResult
from axiomtrace.parsing.registry import ParserRegistry


class FoundationRunResult(BaseModel):
    """Deterministic output of running Components 1-4 on a local repository."""

    model_config = ConfigDict(frozen=True)

    manifest: SourceInventoryManifest
    ir_document: IRDocument
    tier1_coverage: Tier1SourceCoverage
    tier2_coverage: Tier2ParsingCoverage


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
