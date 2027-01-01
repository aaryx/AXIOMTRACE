"""Security and adversarial tests for parser limits, prompt injection, and IR validation."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from axiomtrace.core.errors import IRValidationError
from axiomtrace.core.limits import ResourceLimits
from axiomtrace.ir.nodes import IRDocument, IRNode, IRNodeKind, NormalizationStatus
from axiomtrace.ir.normalization import normalize_parse_result
from axiomtrace.ir.serialization import ir_from_json, ir_to_json
from axiomtrace.ir.source_span import SourceSpan
from axiomtrace.ir.validation import validate_ir_document
from axiomtrace.parsing.diagnostics import ParseStatus
from axiomtrace.parsing.python_parser import PythonTreeSitterParser
from axiomtrace.pipeline import run_foundation_pipeline


@pytest.mark.security
def test_excessive_ast_nesting_blocked_cleanly() -> None:
    deep_expr = b"(" * 1500 + b"1" + b")" * 1500 + b"\n"
    parser = PythonTreeSitterParser()
    lim = ResourceLimits(max_ast_depth=256)
    pr = parser.parse_bytes("f_nest", "nest.py", deep_expr, lim)
    assert pr.status == ParseStatus.RESOURCE_LIMIT_EXCEEDED
    mod = normalize_parse_result(pr, lim)
    assert mod.completeness == "INCOMPLETE"


@pytest.mark.security
def test_ir_validation_rejects_cycles_duplicates_and_tampered_hashes() -> None:
    parser = PythonTreeSitterParser()
    pr = parser.parse_bytes("f1", "a.py", b"x = 1\n", ResourceLimits())
    mod = normalize_parse_result(pr, ResourceLimits())
    doc = IRDocument(
        repo_id="r",
        snapshot_id="s",
        manifest_snapshot_id="s",
        parser_metadata=(pr.metadata,),
        modules=(mod,),
        completeness="COMPLETE",
    )

    # Tamper content_hash in serialized JSON
    raw = json.loads(ir_to_json(doc))
    raw["content_hash"] = "0" * 64
    with pytest.raises(IRValidationError):
        ir_from_json(json.dumps(raw))

    # Cyclic parent + duplicate ID detection
    sp = SourceSpan(
        start_byte=0, end_byte=5, start_line=1, start_column=0, end_line=1, end_column=5
    )
    n1 = IRNode(
        node_id="dup",
        kind=IRNodeKind.MODULE,
        parent_id="dup",
        child_ids=("dup",),
        file_id="f1",
        span=sp,
        normalization_status=NormalizationStatus.NORMALIZED,
    )
    bad_mod = mod.model_copy(update={"nodes": (n1, n1)})
    errs = validate_ir_document(doc.model_copy(update={"modules": (bad_mod,)}))
    assert any("Duplicate IR node_id" in e for e in errs)
    assert any("Cyclic parent reference" in e for e in errs)


@pytest.mark.security
def test_prompt_injection_comments_remain_inert_data() -> None:
    fixture = Path(__file__).resolve().parents[1] / "fixtures" / "mixed_quality_repo"
    res = run_foundation_pipeline(fixture)
    good_mod = next(m for m in res.ir_document.modules if m.relative_path == "good_module.py")
    assert good_mod.completeness == "COMPLETE"
    # Comments are inert and never alter broken_syntax.py's partial status
    assert res.tier2_coverage.partially_parsed_files >= 1
