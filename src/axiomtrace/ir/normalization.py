"""Iterative CST-to-Normalized-IR lowering preserving all spans and unsupported syntax."""

from __future__ import annotations

import tree_sitter as ts

from axiomtrace.core.diagnostics import (
    Diagnostic,
    DiagnosticCode,
    DiagnosticSeverity,
    DiagnosticSpan,
)
from axiomtrace.core.identifiers import compute_ir_node_id
from axiomtrace.core.limits import ResourceLimits
from axiomtrace.ir.nodes import (
    IRModule,
    IRNode,
    IRNodeKind,
    NormalizationStatus,
    UnsupportedConstruct,
)
from axiomtrace.ir.source_span import SourceSpan
from axiomtrace.parsing.diagnostics import ParseResult, ParseStatus

_TRANSPARENT_CONTAINERS = frozenset(
    {
        "block",
        "expression_statement",
        "decorated_definition",
        "parameters",
        "argument_list",
        "parenthesized_expression",
        "interpolation",
    }
)

_CST_TO_IR_KIND: dict[str, IRNodeKind] = {
    "module": IRNodeKind.MODULE,
    "import_statement": IRNodeKind.IMPORT,
    "import_from_statement": IRNodeKind.IMPORT,
    "future_import_statement": IRNodeKind.IMPORT,
    "class_definition": IRNodeKind.CLASS,
    "decorator": IRNodeKind.DECORATOR,
    "assignment": IRNodeKind.ASSIGNMENT,
    "augmented_assignment": IRNodeKind.ASSIGNMENT,
    "annotated_assignment": IRNodeKind.ASSIGNMENT,
    "call": IRNodeKind.CALL,
    "attribute": IRNodeKind.ATTRIBUTE,
    "integer": IRNodeKind.LITERAL,
    "float": IRNodeKind.LITERAL,
    "string": IRNodeKind.LITERAL,
    "concatenated_string": IRNodeKind.LITERAL,
    "true": IRNodeKind.LITERAL,
    "false": IRNodeKind.LITERAL,
    "none": IRNodeKind.LITERAL,
    "identifier": IRNodeKind.NAME_REF,
    "binary_operator": IRNodeKind.OPERATOR,
    "comparison_operator": IRNodeKind.OPERATOR,
    "unary_operator": IRNodeKind.OPERATOR,
    "boolean_operator": IRNodeKind.OPERATOR,
    "not_operator": IRNodeKind.OPERATOR,
    "list": IRNodeKind.COLLECTION,
    "dictionary": IRNodeKind.COLLECTION,
    "tuple": IRNodeKind.COLLECTION,
    "set": IRNodeKind.COLLECTION,
    "pair": IRNodeKind.COLLECTION,
    "keyword_argument": IRNodeKind.ASSIGNMENT,
    "subscript": IRNodeKind.SUBSCRIPT,
    "slice": IRNodeKind.SUBSCRIPT,
    "type": IRNodeKind.TYPE_ANNOTATION,
    "generic_type": IRNodeKind.TYPE_ANNOTATION,
    "list_comprehension": IRNodeKind.COMPREHENSION,
    "dictionary_comprehension": IRNodeKind.COMPREHENSION,
    "set_comprehension": IRNodeKind.COMPREHENSION,
    "generator_expression": IRNodeKind.COMPREHENSION,
    "match_statement": IRNodeKind.PATTERN_MATCH,
    "case_clause": IRNodeKind.PATTERN_MATCH,
    "if_statement": IRNodeKind.CONDITIONAL,
    "elif_clause": IRNodeKind.CONDITIONAL,
    "else_clause": IRNodeKind.CONDITIONAL,
    "conditional_expression": IRNodeKind.CONDITIONAL,
    "for_statement": IRNodeKind.LOOP,
    "while_statement": IRNodeKind.LOOP,
    "return_statement": IRNodeKind.RETURN,
    "raise_statement": IRNodeKind.RAISE,
    "try_statement": IRNodeKind.TRY_EXCEPT,
    "except_clause": IRNodeKind.TRY_EXCEPT,
    "finally_clause": IRNodeKind.TRY_EXCEPT,
    "with_statement": IRNodeKind.WITH_CONTEXT,
    "with_clause": IRNodeKind.WITH_CONTEXT,
    "with_item": IRNodeKind.WITH_CONTEXT,
    "await": IRNodeKind.AWAIT,
    "pass_statement": IRNodeKind.NOOP_STMT,
    "break_statement": IRNodeKind.LOOP,
    "continue_statement": IRNodeKind.LOOP,
}

# Purely syntactic punctuation/keyword tokens skipped when unnamed
_EXTRACTABLE_NAMED_OR_ERROR = True


def _node_span(node: ts.Node) -> SourceSpan:
    return SourceSpan(
        start_byte=node.start_byte,
        end_byte=node.end_byte,
        start_line=node.start_point.row + 1,
        start_column=node.start_point.column,
        end_line=node.end_point.row + 1,
        end_column=node.end_point.column,
    )


def _extract_symbol_name(node: ts.Node) -> str | None:
    if node.type in {"function_definition", "class_definition"}:
        name_node = node.child_by_field_name("name")
        if name_node is not None and name_node.text is not None:
            return name_node.text.decode("utf-8", errors="replace")
    elif node.type == "identifier" and node.text is not None:
        return node.text.decode("utf-8", errors="replace")
    elif node.type == "attribute":
        attr = node.child_by_field_name("attribute")
        if attr is not None and attr.text is not None:
            return attr.text.decode("utf-8", errors="replace")
    elif node.type == "call":
        fn = node.child_by_field_name("function")
        if fn is not None and fn.text is not None:
            return fn.text.decode("utf-8", errors="replace")[:128]
    return None


def normalize_parse_result(
    parse_result: ParseResult,
    limits: ResourceLimits,
) -> IRModule:
    """Lower a ParseResult iteratively into a normalized IRModule."""
    if parse_result.tree is None or parse_result.status in {
        ParseStatus.UNSUPPORTED_ENCODING,
        ParseStatus.RESOURCE_LIMIT_EXCEEDED,
        ParseStatus.NOT_ATTEMPTED,
    }:
        return IRModule(
            file_id=parse_result.file_id,
            relative_path=parse_result.relative_path,
            file_byte_length=parse_result.total_bytes,
            parse_status=parse_result.status.value,
            completeness="INCOMPLETE",
            nodes=(),
            unsupported_constructs=(),
            diagnostics=parse_result.diagnostics,
        )

    root = parse_result.tree.root_node
    nodes: list[IRNode] = []
    children_map: dict[str, list[str]] = {}
    unsupported: list[UnsupportedConstruct] = []
    diagnostics = list(parse_result.diagnostics)
    hit_limit = False

    # Iterative pre-order traversal: (cst_node, parent_ir_id)
    stack: list[tuple[ts.Node, str | None]] = [(root, None)]
    ordinal = 0

    while stack:
        cst_node, parent_ir_id = stack.pop()

        if not cst_node.is_named and not cst_node.is_error and not cst_node.is_missing:
            continue
        if cst_node.type == "comment":
            continue
        if cst_node.type in _TRANSPARENT_CONTAINERS:
            for child in reversed(cst_node.children):
                stack.append((child, parent_ir_id))
            continue

        if len(nodes) >= limits.max_ir_nodes:
            hit_limit = True
            if len(diagnostics) < limits.max_diagnostics:
                diagnostics.append(
                    Diagnostic(
                        code=DiagnosticCode.RESOURCE_LIMIT_EXCEEDED,
                        severity=DiagnosticSeverity.ERROR,
                        file_id=parse_result.file_id,
                        relative_path=parse_result.relative_path,
                        message=f"IR node count exceeded max_ir_nodes={limits.max_ir_nodes}",
                    )
                )
            break

        span = _node_span(cst_node)
        unsupported_reason: str | None = None
        norm_status = NormalizationStatus.NORMALIZED

        if cst_node.is_error:
            kind = IRNodeKind.SYNTAX_ERROR
            norm_status = NormalizationStatus.PARTIAL
            unsupported_reason = "tree_sitter_error_node"
        elif cst_node.is_missing:
            kind = IRNodeKind.MISSING_CST
            norm_status = NormalizationStatus.PARTIAL
            unsupported_reason = f"missing_token:{cst_node.type}"
        elif cst_node.type == "function_definition":
            is_async = any(c.type == "async" for c in cst_node.children)
            kind = IRNodeKind.ASYNC_FUNCTION if is_async else IRNodeKind.FUNCTION
        elif cst_node.type in {
            "typed_parameter",
            "default_parameter",
            "typed_default_parameter",
            "list_splat_pattern",
            "dictionary_splat_pattern",
        }:
            kind = IRNodeKind.PARAMETER
        elif cst_node.type in _CST_TO_IR_KIND:
            kind = _CST_TO_IR_KIND[cst_node.type]
            if cst_node.has_error:
                norm_status = NormalizationStatus.PARTIAL
        else:
            kind = IRNodeKind.UNSUPPORTED
            norm_status = NormalizationStatus.UNSUPPORTED
            unsupported_reason = f"unsupported_cst_type:{cst_node.type}"

        node_id = compute_ir_node_id(
            parse_result.file_id,
            kind.value,
            span.start_byte,
            span.end_byte,
            ordinal,
        )
        ordinal += 1

        sym = _extract_symbol_name(cst_node)
        children_map[node_id] = []
        if parent_ir_id is not None:
            children_map[parent_ir_id].append(node_id)

        ir_node = IRNode(
            node_id=node_id,
            kind=kind,
            parent_id=parent_ir_id,
            child_ids=(),
            file_id=parse_result.file_id,
            span=span,
            symbol_name=sym,
            cst_type=cst_node.type,
            normalization_status=norm_status,
            unsupported_reason=unsupported_reason,
        )
        nodes.append(ir_node)

        if unsupported_reason is not None:
            unsupported.append(
                UnsupportedConstruct(
                    node_id=node_id,
                    file_id=parse_result.file_id,
                    cst_type=cst_node.type,
                    reason=unsupported_reason,
                    span=span,
                )
            )
            if kind == IRNodeKind.UNSUPPORTED and len(diagnostics) < limits.max_diagnostics:
                diagnostics.append(
                    Diagnostic(
                        code=DiagnosticCode.UNSUPPORTED_SYNTAX,
                        severity=DiagnosticSeverity.INFO,
                        file_id=parse_result.file_id,
                        relative_path=parse_result.relative_path,
                        span=DiagnosticSpan(
                            start_byte=span.start_byte,
                            end_byte=span.end_byte,
                            start_line=span.start_line,
                            start_column=span.start_column,
                            end_line=span.end_line,
                            end_column=span.end_column,
                        ),
                        message=f"Preserved unsupported Python construct: {cst_node.type}",
                    )
                )

        if not cst_node.is_error and not cst_node.is_missing:
            if cst_node.type == "string":
                for child in reversed(cst_node.children):
                    if child.type == "interpolation":
                        stack.append((child, node_id))
            elif cst_node.type not in {"integer", "float", "true", "false", "none", "identifier"}:
                for child in reversed(cst_node.children):
                    stack.append((child, node_id))

    finalized_nodes = tuple(
        n.model_copy(update={"child_ids": tuple(children_map.get(n.node_id, ()))}) for n in nodes
    )

    if hit_limit or parse_result.status == ParseStatus.FAILED:
        completeness = "INCOMPLETE"
    elif parse_result.status == ParseStatus.PARSED_PARTIAL or unsupported:
        completeness = "PARTIAL"
    else:
        completeness = "COMPLETE"

    return IRModule(
        file_id=parse_result.file_id,
        relative_path=parse_result.relative_path,
        file_byte_length=parse_result.total_bytes,
        parse_status=parse_result.status.value,
        completeness=completeness,
        nodes=finalized_nodes,
        unsupported_constructs=tuple(unsupported),
        diagnostics=tuple(diagnostics),
    )
