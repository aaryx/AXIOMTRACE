"""Unit tests for Component 3: Tree-sitter Python Parser Adapter."""

from __future__ import annotations

import pytest

from axiomtrace.core.diagnostics import DiagnosticCode
from axiomtrace.core.limits import ResourceLimits
from axiomtrace.parsing.diagnostics import ParseStatus
from axiomtrace.parsing.python_parser import PythonTreeSitterParser
from axiomtrace.parsing.registry import ParserRegistry


@pytest.mark.unit
def test_parser_registry_and_metadata() -> None:
    registry = ParserRegistry.default()
    parser = registry.get("python")
    assert parser is not None
    assert parser.language == "python"
    assert parser.parser_version != ""
    assert parser.grammar_abi_version > 0
    assert registry.get("unknown_lang") is None


@pytest.mark.unit
def test_parses_complex_valid_python_constructs_and_bom_crlf_unicode() -> None:
    src = (
        "\ufeff"
        "from typing import Any\r\n"
        "@router.post('/orders/{order_id}')\r\n"
        "async def confirm(order_id: int, café: str = '☕') -> dict[str, Any]:\r\n"
        "    def inner(v: int) -> int:\r\n"
        "        return v + 1 if v > 0 else 0\r\n"
        "    items = [inner(i) for i in range(3)]\r\n"
        "    match order_id:\r\n"
        "        case 0:\r\n"
        "            raise ValueError('bad')\r\n"
        "        case _:\r\n"
        "            try:\r\n"
        "                with ctx() as c:\r\n"
        "                    await c.save(items)\r\n"
        "            except RuntimeError as exc:\r\n"
        "                return {'err': str(exc)}\r\n"
        "            finally:\r\n"
        "                pass\r\n"
        "    return {'ok': True, 'café': café}\r\n"
    ).encode("utf-8")

    parser = PythonTreeSitterParser()
    res = parser.parse_bytes("file_1", "app/routes.py", src, ResourceLimits())
    assert res.status == ParseStatus.PARSED_FULL
    assert res.tree is not None
    assert not res.diagnostics
    assert res.error_node_count == 0
    assert res.missing_node_count == 0
    assert res.total_bytes == len(src)


@pytest.mark.unit
def test_empty_file_and_syntax_errors_classified_distinctly() -> None:
    parser = PythonTreeSitterParser()
    empty_res = parser.parse_bytes("f_empty", "empty.py", b"", ResourceLimits())
    assert empty_res.status == ParseStatus.PARSED_FULL
    assert empty_res.tree is not None

    bad_src = b"def broken(x:\n    return x +\n"
    partial_res = parser.parse_bytes("f_bad", "broken.py", bad_src, ResourceLimits())
    assert partial_res.status in {ParseStatus.PARSED_PARTIAL, ParseStatus.FAILED}
    assert partial_res.status != ParseStatus.PARSED_FULL
    assert partial_res.error_node_count + partial_res.missing_node_count > 0
    assert any(
        d.code
        in {
            DiagnosticCode.SYNTAX_ERROR,
            DiagnosticCode.MISSING_CST_NODE,
            DiagnosticCode.PARTIAL_PARSE,
        }
        for d in partial_res.diagnostics
    )


@pytest.mark.unit
def test_encoding_and_resource_limits_enforced_without_crash() -> None:
    parser = PythonTreeSitterParser()

    bad_bytes = b"x = '\xff\xfe'\n"
    enc_res = parser.parse_bytes("f_enc", "bad_enc.py", bad_bytes, ResourceLimits())
    assert enc_res.status == ParseStatus.UNSUPPORTED_ENCODING
    assert any(d.code == DiagnosticCode.UNSUPPORTED_ENCODING for d in enc_res.diagnostics)

    null_bytes = b"x = 1\x00\n"
    null_res = parser.parse_bytes("f_null", "null.py", null_bytes, ResourceLimits())
    assert null_res.status == ParseStatus.UNSUPPORTED_ENCODING

    oversize_res = parser.parse_bytes(
        "f_big", "big.py", b"x = 1\n" * 100, ResourceLimits(max_parse_bytes=64)
    )
    assert oversize_res.status == ParseStatus.RESOURCE_LIMIT_EXCEEDED
    assert any(d.code == DiagnosticCode.RESOURCE_LIMIT_EXCEEDED for d in oversize_res.diagnostics)

    # Deep nesting guarded by max_ast_depth iteratively without RecursionError
    deep_src = b"(" * 600 + b"1" + b")" * 600 + b"\n"
    deep_res = parser.parse_bytes("f_deep", "deep.py", deep_src, ResourceLimits(max_ast_depth=64))
    assert deep_res.status == ParseStatus.RESOURCE_LIMIT_EXCEEDED
    assert any(d.code == DiagnosticCode.RESOURCE_LIMIT_EXCEEDED for d in deep_res.diagnostics)
