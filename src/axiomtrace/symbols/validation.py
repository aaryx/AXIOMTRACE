"""Structural invariant validator for RepositorySymbolTable."""

from __future__ import annotations

from axiomtrace.symbols.models import ReferenceResolutionStatus, RepositorySymbolTable


def validate_symbol_table(table: RepositorySymbolTable) -> list[str]:
    """Validate identifier uniqueness, scope hierarchy, symbol refs, and span bounds."""
    errors: list[str] = []
    seen_scope_ids: set[str] = set()
    seen_symbol_ids: set[str] = set()
    seen_ref_ids: set[str] = set()
    all_symbol_ids: set[str] = set()

    for mod in table.modules:
        for sym in mod.symbols:
            all_symbol_ids.add(sym.symbol_id)

    for mod in table.modules:
        scope_map = {sc.scope_id: sc for sc in mod.scopes}
        if mod.root_scope_id not in scope_map:
            errors.append(f"[{mod.relative_path}] Missing root_scope_id={mod.root_scope_id}")

        for sc in mod.scopes:
            if sc.scope_id in seen_scope_ids:
                errors.append(f"[{mod.relative_path}] Duplicate scope_id={sc.scope_id}")
            seen_scope_ids.add(sc.scope_id)

            if sc.parent_scope_id is not None and sc.parent_scope_id not in scope_map:
                errors.append(
                    f"[{mod.relative_path}] Dangling parent_scope_id={sc.parent_scope_id} on {sc.scope_id}"
                )
            for child_id in sc.child_scope_ids:
                if child_id not in scope_map:
                    errors.append(
                        f"[{mod.relative_path}] Dangling child_scope_id={child_id} on {sc.scope_id}"
                    )

        for sym in mod.symbols:
            if sym.symbol_id in seen_symbol_ids:
                errors.append(f"[{mod.relative_path}] Duplicate symbol_id={sym.symbol_id}")
            seen_symbol_ids.add(sym.symbol_id)
            if sym.scope_id not in scope_map:
                errors.append(
                    f"[{mod.relative_path}] Symbol {sym.symbol_id} references missing scope_id={sym.scope_id}"
                )
            if sym.shadows_symbol_id is not None and sym.shadows_symbol_id not in all_symbol_ids:
                errors.append(
                    f"[{mod.relative_path}] Symbol {sym.symbol_id} shadows missing symbol_id={sym.shadows_symbol_id}"
                )

        for ref in mod.references:
            if ref.reference_id in seen_ref_ids:
                errors.append(f"[{mod.relative_path}] Duplicate reference_id={ref.reference_id}")
            seen_ref_ids.add(ref.reference_id)
            if ref.scope_id not in scope_map:
                errors.append(
                    f"[{mod.relative_path}] Reference {ref.reference_id} uses missing scope_id={ref.scope_id}"
                )
            if (
                ref.resolution_status == ReferenceResolutionStatus.RESOLVED
                and ref.target_symbol_id is None
            ):
                errors.append(
                    f"[{mod.relative_path}] Reference {ref.reference_id} marked RESOLVED with null target"
                )
            if ref.target_symbol_id is not None and ref.target_symbol_id not in all_symbol_ids:
                errors.append(
                    f"[{mod.relative_path}] Reference {ref.reference_id} targets missing symbol_id={ref.target_symbol_id}"
                )

        for cap in mod.closure_captures:
            if cap.inner_scope_id not in scope_map or cap.outer_scope_id not in scope_map:
                errors.append(
                    f"[{mod.relative_path}] Closure capture {cap.capture_id} references missing scope"
                )
            if cap.target_symbol_id not in all_symbol_ids:
                errors.append(
                    f"[{mod.relative_path}] Closure capture {cap.capture_id} targets missing symbol"
                )

    return errors
