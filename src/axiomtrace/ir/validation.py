"""Structural and provenance validation for Normalized IR documents."""

from __future__ import annotations

from axiomtrace.ir.nodes import IRDocument, IRModule, IRNode, IRNodeKind

SUPPORTED_IR_SCHEMA_VERSION = "1.0.0"


def validate_ir_module(module: IRModule) -> list[str]:
    """Validate structural, span, parent/child, and cycle invariants within one IRModule."""
    errors: list[str] = []
    nodes_by_id: dict[str, IRNode] = {}

    for node in module.nodes:
        if node.node_id in nodes_by_id:
            errors.append(f"[{module.relative_path}] Duplicate IR node_id: {node.node_id}")
        else:
            nodes_by_id[node.node_id] = node

        if node.file_id != module.file_id:
            errors.append(
                f"[{module.relative_path}] Unknown source file_id {node.file_id!r} on node {node.node_id}"
            )
        try:
            node.span.validate_within_file(module.file_byte_length)
        except ValueError as exc:
            errors.append(f"[{module.relative_path}] Malformed span on {node.node_id}: {exc}")

    roots = [n for n in module.nodes if n.parent_id is None]
    if module.nodes and len(roots) != 1:
        errors.append(f"[{module.relative_path}] Expected exactly 1 root node, found {len(roots)}")
    if roots and roots[0].kind != IRNodeKind.MODULE:
        errors.append(
            f"[{module.relative_path}] Root node must have kind MODULE, got {roots[0].kind}"
        )

    for node in module.nodes:
        if node.parent_id is not None:
            parent = nodes_by_id.get(node.parent_id)
            if parent is None:
                errors.append(
                    f"[{module.relative_path}] Missing parent reference {node.parent_id!r} on {node.node_id}"
                )
            else:
                if node.node_id not in parent.child_ids:
                    errors.append(
                        f"[{module.relative_path}] Parent {parent.node_id} missing child link {node.node_id}"
                    )
                if not parent.span.contains(node.span):
                    errors.append(
                        f"[{module.relative_path}] Child span {node.node_id} escapes parent {parent.node_id}"
                    )

        for cid in node.child_ids:
            child = nodes_by_id.get(cid)
            if child is None:
                errors.append(
                    f"[{module.relative_path}] Missing child reference {cid!r} on {node.node_id}"
                )
            elif child.parent_id != node.node_id:
                errors.append(
                    f"[{module.relative_path}] Child {cid} parent_id mismatch (expected {node.node_id})"
                )

        # Cycle check walking upward
        visited: set[str] = {node.node_id}
        curr_pid = node.parent_id
        while curr_pid is not None:
            if curr_pid in visited:
                errors.append(f"[{module.relative_path}] Cyclic parent reference at {curr_pid}")
                break
            visited.add(curr_pid)
            parent_obj = nodes_by_id.get(curr_pid)
            curr_pid = parent_obj.parent_id if parent_obj is not None else None

    return errors


def validate_ir_document(document: IRDocument) -> list[str]:
    """Validate schema version, cross-module uniqueness, and every IRModule."""
    errors: list[str] = []
    if document.schema_version != SUPPORTED_IR_SCHEMA_VERSION:
        errors.append(
            f"Unsupported IR schema_version {document.schema_version!r}; expected {SUPPORTED_IR_SCHEMA_VERSION!r}"
        )

    seen_files: set[str] = set()
    for mod in document.modules:
        if mod.file_id in seen_files:
            errors.append(f"Duplicate IRModule file_id: {mod.file_id}")
        seen_files.add(mod.file_id)
        errors.extend(validate_ir_module(mod))

    return errors
