"""Unit tests for Component 4 (Normalized IR) and Semantic Coverage Tiers 1 & 2."""

from __future__ import annotations

import pytest

from axiomtrace.core.errors import IRValidationError
from axiomtrace.core.limits import ResourceLimits
from axiomtrace.coverage.models import CoverageStatus
from axiomtrace.coverage.parsing_coverage import compute_tier2_parsing_coverage
from axiomtrace.coverage.source_coverage import compute_tier1_source_coverage
from axiomtrace.inventory.models import EncodingStatus, FileStatus, InventoryEntry, LineEndingStyle
from axiomtrace.ir.nodes import IRDocument, IRNode, IRNodeKind, NormalizationStatus
from axiomtrace.ir.normalization import normalize_parse_result
from axiomtrace.ir.serialization import ir_from_json, ir_to_json
from axiomtrace.ir.source_span import SourceSpan
from axiomtrace.ir.validation import validate_ir_document
from axiomtrace.parsing.diagnostics import ParseResult, ParserMetadata, ParseStatus
from axiomtrace.parsing.python_parser import PythonTreeSitterParser


@pytest.mark.unit
def test_source_span_validation_and_multibyte_offsets() -> None:
    span = SourceSpan(
        start_byte=0,
        end_byte=12,
        start_line=1,
        start_column=0,
        end_line=1,
        end_column=12,
    )
    span.validate_within_file(20)

    with pytest.raises(ValueError):
        SourceSpan(
            start_byte=10, end_byte=5, start_line=1, start_column=10, end_line=1, end_column=5
        )

    with pytest.raises(ValueError):
        SourceSpan(start_byte=0, end_byte=5, start_line=3, start_column=0, end_line=2, end_column=0)

    with pytest.raises(ValueError):
        span.validate_within_file(8)


@pytest.mark.unit
def test_normalization_covers_python_constructs_and_preserves_unsupported() -> None:
    src = (
        b"import os\n"
        b"from fastapi import APIRouter\n"
        b"@router.post('/pay')\n"
        b"async def pay(order_id: int, amount: int = 10):\n"
        b"    if amount <= 0:\n"
        b"        raise ValueError('bad')\n"
        b"    for i in range(2):\n"
        b"        total = order_id + i\n"
        b"    try:\n"
        b"        with open_tx() as tx:\n"
        b"            res = await tx.commit(total)\n"
        b"    except Exception:\n"
        b"        return False\n"
        b"    finally:\n"
        b"        global _flag\n"
        b"        _flag = True\n"
        b"    return res\n"
    )

    parser = PythonTreeSitterParser()
    pr = parser.parse_bytes("file_pay", "app/pay.py", src, ResourceLimits())
    module_ir = normalize_parse_result(pr, ResourceLimits())

    assert module_ir.completeness == "PARTIAL"
    kinds = {n.kind for n in module_ir.nodes}
    assert {
        IRNodeKind.MODULE,
        IRNodeKind.IMPORT,
        IRNodeKind.DECORATOR,
        IRNodeKind.ASYNC_FUNCTION,
        IRNodeKind.PARAMETER,
        IRNodeKind.CONDITIONAL,
        IRNodeKind.RAISE,
        IRNodeKind.LOOP,
        IRNodeKind.ASSIGNMENT,
        IRNodeKind.TRY_EXCEPT,
        IRNodeKind.WITH_CONTEXT,
        IRNodeKind.AWAIT,
        IRNodeKind.CALL,
        IRNodeKind.ATTRIBUTE,
        IRNodeKind.RETURN,
        IRNodeKind.LITERAL,
        IRNodeKind.NAME_REF,
    }.issubset(kinds)
    # `global _flag` is not modeled as a first-class construct -> preserved explicitly
    assert IRNodeKind.UNSUPPORTED in kinds
    assert len(module_ir.unsupported_constructs) >= 1


@pytest.mark.unit
def test_ir_serialization_roundtrip_and_structural_validation() -> None:
    src = b"class Order:\n    def cancel(self, x):\n        return x\n"
    parser = PythonTreeSitterParser()
    pr = parser.parse_bytes("f1", "orders.py", src, ResourceLimits())
    mod = normalize_parse_result(pr, ResourceLimits())

    doc = IRDocument(
        repo_id="repo_1",
        snapshot_id="snap_1",
        manifest_snapshot_id="snap_1",
        parser_metadata=(pr.metadata,),
        modules=(mod,),
        completeness="COMPLETE",
    )
    assert validate_ir_document(doc) == []

    json_a = ir_to_json(doc, runtime_ms=12.5)
    json_b = ir_to_json(doc, runtime_ms=99.9)
    roundtrip = ir_from_json(json_a)
    assert roundtrip.content_hash == ir_from_json(json_b).content_hash
    assert roundtrip.modules == doc.modules

    # Corrupt validation checks
    bad_span = SourceSpan(
        start_byte=0, end_byte=200, start_line=1, start_column=0, end_line=1, end_column=200
    )
    orphan = IRNode(
        node_id="ir_orphan",
        kind=IRNodeKind.LITERAL,
        parent_id="ir_missing_parent",
        child_ids=(),
        file_id="f_unknown",
        span=bad_span,
        normalization_status=NormalizationStatus.NORMALIZED,
    )
    bad_mod = mod.model_copy(update={"nodes": mod.nodes + (orphan,)})
    bad_doc = doc.model_copy(update={"modules": (bad_mod,)})
    errs = validate_ir_document(bad_doc)
    assert any("missing parent" in e.lower() for e in errs)
    assert any("unknown source file" in e.lower() for e in errs)
    with pytest.raises(IRValidationError):
        ir_from_json('{"schema_version": "999.0"}')


@pytest.mark.unit
def test_tier1_and_tier2_coverage_exact_math_and_zero_denominator() -> None:
    # Empty repo must NEVER report 100%
    empty_t1 = compute_tier1_source_coverage([], discovery_incomplete=False)
    empty_t2 = compute_tier2_parsing_coverage([], [], discovery_incomplete=False)
    assert empty_t1.status == CoverageStatus.EMPTY_DENOMINATOR
    assert empty_t1.read_ratio is None
    assert empty_t2.status == CoverageStatus.EMPTY_DENOMINATOR
    assert empty_t2.full_parse_ratio is None

    # Section 14 example: 100 eligible Python -> 90 full, 5 partial, 3 failed, 2 unattempted
    entries = []
    parses = []
    meta = ParserMetadata("python", "tree-sitter", "0.27.0", "tree-sitter-python", "0.25.0", 15)
    for i in range(100):
        fid = f"f_{i}"
        entries.append(
            InventoryEntry(
                file_id=fid,
                relative_path=f"m_{i}.py",
                detected_language="python",
                size=10,
                sha256="a" * 64,
                read_ok=True,
                encoding_status=EncodingStatus.UTF8,
                line_ending=LineEndingStyle.LF,
                status=FileStatus.ELIGIBLE,
            )
        )
        if i < 90:
            st = ParseStatus.PARSED_FULL
            pb, eb = 10, 0
        elif i < 95:
            st = ParseStatus.PARSED_PARTIAL
            pb, eb = 5, 5
        elif i < 98:
            st = ParseStatus.FAILED
            pb, eb = 0, 10
        else:
            st = ParseStatus.NOT_ATTEMPTED
            pb, eb = 0, 10
        parses.append(
            ParseResult(
                file_id=fid,
                relative_path=f"m_{i}.py",
                status=st,
                metadata=meta,
                total_bytes=10,
                parsed_bytes=pb,
                error_bytes=eb,
                max_cst_depth=3,
                error_node_count=0 if st == ParseStatus.PARSED_FULL else 1,
                missing_node_count=0,
                tree=None,
                diagnostics=(),
            )
        )

    t1 = compute_tier1_source_coverage(entries, discovery_incomplete=False)
    t2 = compute_tier2_parsing_coverage(entries, parses, discovery_incomplete=False)
    assert t1.eligible_python_files == 100
    assert t1.read_ok_files == 100
    assert t2.eligible_python_files == 100
    assert t2.fully_parsed_files == 90
    assert t2.partially_parsed_files == 5
    assert t2.failed_parses == 3
    assert t2.unattempted_files == 2
    assert t2.full_parse_ratio == pytest.approx(0.90)
    assert t2.status == CoverageStatus.INCOMPLETE_COVERAGE
