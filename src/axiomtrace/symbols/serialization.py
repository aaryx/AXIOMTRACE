"""Canonical deterministic JSON serialization for RepositorySymbolTable."""

from __future__ import annotations

import hashlib
import json

from pydantic import ValidationError

from axiomtrace.core.errors import IRValidationError
from axiomtrace.symbols.models import RepositorySymbolTable


def _canonical_dict(table: RepositorySymbolTable) -> dict[str, object]:
    payload = table.model_dump(mode="json")
    payload.pop("content_hash", None)
    return payload


def compute_symbol_table_hash(table: RepositorySymbolTable) -> str:
    """Compute SHA-256 hash over canonical deterministic symbol table content."""
    encoded = json.dumps(
        _canonical_dict(table),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def symbol_table_to_json(table: RepositorySymbolTable) -> str:
    """Serialize RepositorySymbolTable deterministically with embedded content_hash."""
    canonical = table.model_copy(update={"content_hash": compute_symbol_table_hash(table)})
    return (
        json.dumps(
            canonical.model_dump(mode="json"),
            sort_keys=True,
            indent=2,
            ensure_ascii=False,
        )
        + "\n"
    )


def symbol_table_from_json(payload: str) -> RepositorySymbolTable:
    """Deserialize JSON into a validated RepositorySymbolTable."""
    try:
        raw = json.loads(payload)
        return RepositorySymbolTable.model_validate(raw)
    except (json.JSONDecodeError, ValidationError) as exc:
        raise IRValidationError(f"Invalid serialized symbol table: {exc}") from exc
