"""Tree-sitter Python parser adapter (static-only, bounded, iterative CST inspection)."""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version

import tree_sitter as ts
import tree_sitter_python as tsp

from axiomtrace.core.diagnostics import (
    Diagnostic,
    DiagnosticCode,
    DiagnosticSeverity,
    DiagnosticSpan,
)
from axiomtrace.core.limits import ResourceLimits
from axiomtrace.parsing.diagnostics import ParseResult, ParserMetadata, ParseStatus


def _pkg_version(name: str) -> str:
    try:
        return version(name)
    except PackageNotFoundError:
        return "unknown"


class PythonTreeSitterParser:
    """Deterministic Python parser backed by locked tree-sitter & tree-sitter-python."""

    def __init__(self) -> None:
        self._ts_language = ts.Language(tsp.language())
        self._metadata = ParserMetadata(
            language="python",
            parser_backend="tree-sitter",
            parser_version=_pkg_version("tree-sitter"),
            grammar_package="tree-sitter-python",
            grammar_version=_pkg_version("tree-sitter-python"),
            grammar_abi_version=self._ts_language.abi_version,
        )

    @property
    def language(self) -> str:
        return "python"

    @property
    def parser_version(self) -> str:
        return self._metadata.parser_version

    @property
    def grammar_abi_version(self) -> int:
        return self._metadata.grammar_abi_version

    @property
    def metadata(self) -> ParserMetadata:
        return self._metadata

    def parse_bytes(
        self,
        file_id: str,
        relative_path: str,
        source_bytes: bytes,
        limits: ResourceLimits,
    ) -> ParseResult:
        """Parse raw UTF-8 Python bytes iteratively within resource bounds."""
        total_bytes = len(source_bytes)

        if total_bytes > limits.max_parse_bytes:
            diag = Diagnostic(
                code=DiagnosticCode.RESOURCE_LIMIT_EXCEEDED,
                severity=DiagnosticSeverity.ERROR,
                file_id=file_id,
                relative_path=relative_path,
                message=f"Input {total_bytes} bytes exceeds max_parse_bytes={limits.max_parse_bytes}",
            )
            return ParseResult(
                file_id=file_id,
                relative_path=relative_path,
                status=ParseStatus.RESOURCE_LIMIT_EXCEEDED,
                metadata=self._metadata,
                total_bytes=total_bytes,
                parsed_bytes=0,
                error_bytes=total_bytes,
                max_cst_depth=0,
                error_node_count=0,
                missing_node_count=0,
                tree=None,
                diagnostics=(diag,),
            )

        if b"\x00" in source_bytes:
            diag = Diagnostic(
                code=DiagnosticCode.UNSUPPORTED_ENCODING,
                severity=DiagnosticSeverity.ERROR,
                file_id=file_id,
                relative_path=relative_path,
                message="File contains NUL bytes and cannot be parsed as UTF-8 Python source",
            )
            return ParseResult(
                file_id=file_id,
                relative_path=relative_path,
                status=ParseStatus.UNSUPPORTED_ENCODING,
                metadata=self._metadata,
                total_bytes=total_bytes,
                parsed_bytes=0,
                error_bytes=total_bytes,
                max_cst_depth=0,
                error_node_count=0,
                missing_node_count=0,
                tree=None,
                diagnostics=(diag,),
            )

        try:
            payload = source_bytes[3:] if source_bytes.startswith(b"\xef\xbb\xbf") else source_bytes
            payload.decode("utf-8")
        except UnicodeDecodeError as exc:
            diag = Diagnostic(
                code=DiagnosticCode.UNSUPPORTED_ENCODING,
                severity=DiagnosticSeverity.ERROR,
                file_id=file_id,
                relative_path=relative_path,
                message=f"Invalid UTF-8 source encoding at byte {exc.start}",
            )
            return ParseResult(
                file_id=file_id,
                relative_path=relative_path,
                status=ParseStatus.UNSUPPORTED_ENCODING,
                metadata=self._metadata,
                total_bytes=total_bytes,
                parsed_bytes=0,
                error_bytes=total_bytes,
                max_cst_depth=0,
                error_node_count=0,
                missing_node_count=0,
                tree=None,
                diagnostics=(diag,),
            )

        parser = ts.Parser(self._ts_language)
        tree = parser.parse(source_bytes)
        root = tree.root_node

        diagnostics: list[Diagnostic] = []
        error_count = 0
        missing_count = 0
        max_depth = 0
        error_intervals: list[tuple[int, int]] = []
        valid_top_level = 0

        for top_child in root.children:
            if not top_child.is_error and not top_child.is_missing and not top_child.has_error:
                valid_top_level += 1

        # Iterative CST inspection bounded by max_ast_depth
        stack: list[tuple[ts.Node, int]] = [(root, 0)]
        while stack:
            node, depth = stack.pop()
            if depth > max_depth:
                max_depth = depth
            if depth > limits.max_ast_depth:
                diag = Diagnostic(
                    code=DiagnosticCode.RESOURCE_LIMIT_EXCEEDED,
                    severity=DiagnosticSeverity.ERROR,
                    file_id=file_id,
                    relative_path=relative_path,
                    message=f"AST depth {depth} exceeds max_ast_depth={limits.max_ast_depth}",
                )
                return ParseResult(
                    file_id=file_id,
                    relative_path=relative_path,
                    status=ParseStatus.RESOURCE_LIMIT_EXCEEDED,
                    metadata=self._metadata,
                    total_bytes=total_bytes,
                    parsed_bytes=0,
                    error_bytes=total_bytes,
                    max_cst_depth=max_depth,
                    error_node_count=error_count,
                    missing_node_count=missing_count,
                    tree=None,
                    diagnostics=(diag,),
                )

            if node.is_error or node.is_missing:
                span = DiagnosticSpan(
                    start_byte=node.start_byte,
                    end_byte=node.end_byte,
                    start_line=node.start_point.row + 1,
                    start_column=node.start_point.column,
                    end_line=node.end_point.row + 1,
                    end_column=node.end_point.column,
                )
                if node.is_missing:
                    missing_count += 1
                    code = DiagnosticCode.MISSING_CST_NODE
                    msg = f"Missing expected syntax node: {node.type}"
                else:
                    error_count += 1
                    code = DiagnosticCode.SYNTAX_ERROR
                    msg = f"Syntax error span at lines {span.start_line}-{span.end_line}"
                if node.end_byte > node.start_byte:
                    error_intervals.append((node.start_byte, node.end_byte))
                if len(diagnostics) < limits.max_diagnostics:
                    diagnostics.append(
                        Diagnostic(
                            code=code,
                            severity=DiagnosticSeverity.ERROR,
                            file_id=file_id,
                            relative_path=relative_path,
                            span=span,
                            message=msg,
                        )
                    )
                continue

            for child in reversed(node.children):
                stack.append((child, depth + 1))

        # Merge disjoint error byte intervals accurately
        error_bytes = 0
        if error_intervals:
            error_intervals.sort()
            cur_s, cur_e = error_intervals[0]
            for s, e in error_intervals[1:]:
                if s <= cur_e:
                    cur_e = max(cur_e, e)
                else:
                    error_bytes += cur_e - cur_s
                    cur_s, cur_e = s, e
            error_bytes += cur_e - cur_s
        error_bytes = min(error_bytes, total_bytes)

        if error_count == 0 and missing_count == 0 and not root.has_error:
            status = ParseStatus.PARSED_FULL
            parsed_bytes = total_bytes
            error_bytes = 0
        elif valid_top_level == 0 and total_bytes > 0 and error_bytes == total_bytes:
            status = ParseStatus.FAILED
            parsed_bytes = 0
        else:
            status = ParseStatus.PARSED_PARTIAL
            parsed_bytes = total_bytes - error_bytes
            if len(diagnostics) < limits.max_diagnostics:
                diagnostics.append(
                    Diagnostic(
                        code=DiagnosticCode.PARTIAL_PARSE,
                        severity=DiagnosticSeverity.WARNING,
                        file_id=file_id,
                        relative_path=relative_path,
                        message=(
                            f"Partial parse: {error_count} error(s), {missing_count} missing node(s)"
                        ),
                    )
                )

        return ParseResult(
            file_id=file_id,
            relative_path=relative_path,
            status=status,
            metadata=self._metadata,
            total_bytes=total_bytes,
            parsed_bytes=parsed_bytes,
            error_bytes=error_bytes,
            max_cst_depth=max_depth,
            error_node_count=error_count,
            missing_node_count=missing_count,
            tree=tree,
            diagnostics=tuple(diagnostics),
        )
