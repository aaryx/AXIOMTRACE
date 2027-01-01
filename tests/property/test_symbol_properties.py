"""Property-based tests for deterministic lexical scopes and symbol tables."""

from __future__ import annotations

import string

from hypothesis import given, settings
from hypothesis import strategies as st

from axiomtrace.core.limits import ResourceLimits
from axiomtrace.ir.nodes import IRDocument
from axiomtrace.ir.normalization import normalize_parse_result
from axiomtrace.parsing.python_parser import PythonTreeSitterParser
from axiomtrace.symbols.scope_builder import build_repository_symbol_table
from axiomtrace.symbols.serialization import symbol_table_from_json, symbol_table_to_json
from axiomtrace.symbols.validation import validate_symbol_table

IDENT_CHARS = string.ascii_lowercase
VALID_NAMES = st.text(alphabet=IDENT_CHARS, min_size=2, max_size=8).filter(
    lambda s: s not in {"if", "in", "is", "or", "as", "do", "for", "def", "and", "not", "try"}
)


@given(
    fn_name=VALID_NAMES,
    param_name=VALID_NAMES,
    local_name=VALID_NAMES,
    val=st.integers(min_value=0, max_value=999),
)
@settings(max_examples=25, deadline=None)
def test_symbol_table_deterministic_roundtrip_and_span_invariants(
    fn_name: str,
    param_name: str,
    local_name: str,
    val: int,
) -> None:
    if fn_name == param_name:
        param_name = f"{param_name}_p"
    if local_name in {fn_name, param_name}:
        local_name = f"{local_name}_v"

    src = (
        f"def {fn_name}({param_name}):\n"
        f"    {local_name} = {val}\n"
        f"    return {param_name} + {local_name}\n"
    ).encode()

    parser = PythonTreeSitterParser()
    pr = parser.parse_bytes("file_prop", "app/prop.py", src, ResourceLimits())
    ir_mod = normalize_parse_result(pr, ResourceLimits())
    doc = IRDocument(
        repo_id="repo_prop",
        snapshot_id="snap_prop",
        manifest_snapshot_id="snap_prop",
        modules=(ir_mod,),
        completeness=ir_mod.completeness,
    )

    t1 = build_repository_symbol_table(doc, source_by_file_id={ir_mod.file_id: src})
    t2 = build_repository_symbol_table(doc, source_by_file_id={ir_mod.file_id: src})

    j1 = symbol_table_to_json(t1)
    j2 = symbol_table_to_json(t2)
    assert j1 == j2
    assert validate_symbol_table(t1) == []
    assert symbol_table_from_json(j1) == t1

    mod = t1.modules[0]
    for sym in mod.symbols:
        assert 0 <= sym.declaration_span.start_byte <= sym.declaration_span.end_byte <= len(src)
    for ref in mod.references:
        assert 0 <= ref.span.start_byte <= ref.span.end_byte <= len(src)
        assert not (ref.target_symbol_id is None and ref.resolution_status.value == "RESOLVED")
