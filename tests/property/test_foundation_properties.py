"""Hypothesis property-based tests for AXIOMTRACE Components 1-4 and coverage."""

from __future__ import annotations

import tempfile
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from axiomtrace.core.errors import UnsafePathError
from axiomtrace.core.identifiers import compute_file_id, compute_snapshot_id
from axiomtrace.core.limits import ResourceLimits
from axiomtrace.coverage.parsing_coverage import compute_tier2_parsing_coverage
from axiomtrace.coverage.source_coverage import compute_tier1_source_coverage
from axiomtrace.ingestion.path_guard import validate_relative_path
from axiomtrace.inventory.models import EncodingStatus, FileStatus, InventoryEntry, LineEndingStyle
from axiomtrace.ir.nodes import IRDocument
from axiomtrace.ir.normalization import normalize_parse_result
from axiomtrace.ir.serialization import ir_from_json, ir_to_json
from axiomtrace.ir.source_span import SourceSpan
from axiomtrace.ir.validation import validate_ir_document
from axiomtrace.parsing.diagnostics import ParseResult, ParserMetadata, ParseStatus
from axiomtrace.parsing.python_parser import PythonTreeSitterParser

_SAFE_SEGMENT = st.text(alphabet="abcdefghijklmnopqrstuvwxyz0123456789_", min_size=1, max_size=8)


@pytest.mark.property
@settings(max_examples=40)
@given(
    prefix=st.lists(st.sampled_from(["..", ".", "sub", "C:", "aux"]), min_size=1, max_size=4),
    tail=_SAFE_SEGMENT,
)
def test_path_normalization_never_escapes_root(prefix: list[str], tail: str) -> None:
    candidate = "/".join([*prefix, f"{tail}.py"])
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        try:
            validated = validate_relative_path(root, candidate)
        except UnsafePathError:
            return
        assert validated.resolved_path.is_relative_to(root.resolve())


@pytest.mark.property
@settings(max_examples=40)
@given(
    start_byte=st.integers(min_value=0, max_value=500),
    length=st.integers(min_value=0, max_value=200),
    start_line=st.integers(min_value=1, max_value=100),
    line_delta=st.integers(min_value=0, max_value=50),
)
def test_source_spans_preserve_ordering_and_containment(
    start_byte: int, length: int, start_line: int, line_delta: int
) -> None:
    end_byte = start_byte + length
    end_line = start_line + line_delta
    span = SourceSpan(
        start_byte=start_byte,
        end_byte=end_byte,
        start_line=start_line,
        start_column=0,
        end_line=end_line,
        end_column=5,
    )
    assert span.start_byte <= span.end_byte
    assert span.start_line <= span.end_line
    assert span.contains(span)


@pytest.mark.property
@settings(max_examples=35)
@given(
    fn_name=_SAFE_SEGMENT,
    val=st.integers(min_value=-1000, max_value=1000),
)
def test_ir_roundtrip_and_stable_identifiers(fn_name: str, val: int) -> None:
    src = f"def fn_{fn_name}(x: int) -> int:\n    return x + {val}\n".encode()
    parser = PythonTreeSitterParser()
    lim = ResourceLimits()
    pr1 = parser.parse_bytes("f1", "mod.py", src, lim)
    pr2 = parser.parse_bytes("f1", "mod.py", src, lim)
    m1 = normalize_parse_result(pr1, lim)
    m2 = normalize_parse_result(pr2, lim)
    assert m1 == m2

    doc = IRDocument(
        repo_id="repo_pbt",
        snapshot_id="snap_pbt",
        manifest_snapshot_id="snap_pbt",
        parser_metadata=(pr1.metadata,),
        modules=(m1,),
        completeness=m1.completeness,
    )
    assert validate_ir_document(doc) == []
    rt = ir_from_json(ir_to_json(doc))
    assert rt.modules == doc.modules


@pytest.mark.property
@settings(max_examples=40)
@given(
    pairs=st.lists(
        st.tuples(_SAFE_SEGMENT, st.text(alphabet="0123456789abcdef", min_size=8, max_size=16)),
        min_size=1,
        max_size=10,
        unique_by=lambda p: p[0],
    )
)
def test_inventory_order_does_not_change_snapshot_id(pairs: list[tuple[str, str]]) -> None:
    forward = [(f"{n}.py", h) for n, h in pairs]
    reversed_order = list(reversed(forward))
    assert compute_snapshot_id(forward, "cfg") == compute_snapshot_id(reversed_order, "cfg")
    assert compute_file_id(forward[0][0], forward[0][1]) == compute_file_id(
        forward[0][0], forward[0][1]
    )


@pytest.mark.property
@settings(max_examples=40)
@given(
    statuses=st.lists(
        st.sampled_from(
            [
                ParseStatus.PARSED_FULL,
                ParseStatus.PARSED_PARTIAL,
                ParseStatus.FAILED,
                ParseStatus.UNSUPPORTED_ENCODING,
                ParseStatus.NOT_ATTEMPTED,
            ]
        ),
        min_size=1,
        max_size=25,
    )
)
def test_coverage_counters_consistent_and_never_inflate(statuses: list[ParseStatus]) -> None:
    meta = ParserMetadata("python", "tree-sitter", "0.27.0", "tree-sitter-python", "0.25.0", 15)
    entries = []
    parses = []
    for idx, st_val in enumerate(statuses):
        fid = f"f_{idx}"
        entries.append(
            InventoryEntry(
                file_id=fid,
                relative_path=f"m_{idx}.py",
                detected_language="python",
                size=10,
                sha256="a" * 64,
                read_ok=True,
                encoding_status=EncodingStatus.UTF8,
                line_ending=LineEndingStyle.LF,
                status=FileStatus.ELIGIBLE,
            )
        )
        pb = (
            10
            if st_val == ParseStatus.PARSED_FULL
            else (5 if st_val == ParseStatus.PARSED_PARTIAL else 0)
        )
        parses.append(
            ParseResult(
                file_id=fid,
                relative_path=f"m_{idx}.py",
                status=st_val,
                metadata=meta,
                total_bytes=10,
                parsed_bytes=pb,
                error_bytes=10 - pb,
                max_cst_depth=2,
                error_node_count=0 if st_val == ParseStatus.PARSED_FULL else 1,
                missing_node_count=0,
                tree=None,
                diagnostics=(),
            )
        )

    t1 = compute_tier1_source_coverage(entries, discovery_incomplete=False)
    t2 = compute_tier2_parsing_coverage(entries, parses, discovery_incomplete=False)
    assert t1.read_ratio is not None and 0.0 <= t1.read_ratio <= 1.0
    assert t2.full_parse_ratio is not None and 0.0 <= t2.full_parse_ratio <= 1.0
    assert (
        t2.fully_parsed_files
        + t2.partially_parsed_files
        + t2.failed_parses
        + t2.unsupported_encoding_files
        + t2.resource_limit_blocked_files
        + t2.unattempted_files
        == t2.eligible_python_files
    )
    if any(s != ParseStatus.PARSED_FULL for s in statuses):
        assert t2.full_parse_ratio < 1.0


@pytest.mark.property
@settings(max_examples=40)
@given(raw=st.binary(min_size=0, max_size=256))
def test_arbitrary_bytes_never_crash_parser_or_normalizer(raw: bytes) -> None:
    parser = PythonTreeSitterParser()
    lim = ResourceLimits(max_ast_depth=64)
    pr = parser.parse_bytes("f_fuzz", "fuzz.py", raw, lim)
    assert pr.parsed_bytes + pr.error_bytes == pr.total_bytes
    mod = normalize_parse_result(pr, lim)
    assert mod.file_id == "f_fuzz"
