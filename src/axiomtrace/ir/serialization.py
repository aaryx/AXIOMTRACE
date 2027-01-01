"""Deterministic JSON serialization and validated round-trip deserialization for IR."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from pydantic import ValidationError

from axiomtrace.core.errors import IRValidationError
from axiomtrace.ir.nodes import IRDocument
from axiomtrace.ir.validation import SUPPORTED_IR_SCHEMA_VERSION, validate_ir_document


def compute_ir_content_hash(document: IRDocument) -> str:
    """Compute deterministic hash of IR content excluding runtime telemetry/timestamps."""
    canonical_core = document.model_copy(update={"content_hash": None}).model_dump(mode="json")
    encoded = json.dumps(canonical_core, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def ir_to_json(
    document: IRDocument,
    *,
    runtime_ms: float | None = None,
    generated_at: str | None = None,
) -> str:
    """Serialize IRDocument deterministically to JSON, separating runtime telemetry."""
    errors = validate_ir_document(document)
    if errors:
        raise IRValidationError("; ".join(errors))

    content_hash = compute_ir_content_hash(document)
    doc_with_hash = document.model_copy(update={"content_hash": content_hash})
    payload: dict[str, Any] = doc_with_hash.model_dump(mode="json")
    if runtime_ms is not None or generated_at is not None:
        payload["telemetry"] = {
            "runtime_ms": runtime_ms,
            "generated_at": generated_at,
        }
    return json.dumps(payload, indent=2, sort_keys=True) + "\n"


def ir_from_json(payload: str) -> IRDocument:
    """Deserialize JSON into a validated IRDocument."""
    try:
        raw = json.loads(payload)
    except json.JSONDecodeError as exc:
        raise IRValidationError(f"Invalid IR JSON: {exc}") from exc

    if not isinstance(raw, dict):
        raise IRValidationError("IR JSON root must be an object")

    schema_ver = raw.get("schema_version")
    if schema_ver != SUPPORTED_IR_SCHEMA_VERSION:
        raise IRValidationError(f"Unsupported IR schema_version: {schema_ver!r}")

    clean_raw = {k: v for k, v in raw.items() if k != "telemetry"}
    try:
        doc = IRDocument.model_validate(clean_raw)
    except ValidationError as exc:
        raise IRValidationError(f"IR schema validation failed: {exc}") from exc

    errors = validate_ir_document(doc)
    if errors:
        raise IRValidationError("; ".join(errors))

    if doc.content_hash is not None:
        expected = compute_ir_content_hash(doc)
        if doc.content_hash != expected:
            raise IRValidationError(
                f"IR content_hash mismatch: expected {expected}, got {doc.content_hash}"
            )
    return doc
