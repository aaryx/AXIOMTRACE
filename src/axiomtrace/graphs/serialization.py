"""Canonical deterministic JSON serialization for ProgramGraphDocument."""

from __future__ import annotations

import hashlib
import json

from pydantic import ValidationError

from axiomtrace.core.errors import IRValidationError
from axiomtrace.graphs.models import ProgramGraphDocument


def _canonical_dict(graph: ProgramGraphDocument) -> dict[str, object]:
    payload = graph.model_dump(mode="json")
    payload.pop("content_hash", None)
    return payload


def compute_graph_hash(graph: ProgramGraphDocument) -> str:
    """Compute SHA-256 content hash over canonical deterministic graph JSON."""
    encoded = json.dumps(
        _canonical_dict(graph),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def graph_to_json(graph: ProgramGraphDocument) -> str:
    """Serialize ProgramGraphDocument deterministically with embedded content_hash."""
    canonical = graph.model_copy(update={"content_hash": compute_graph_hash(graph)})
    return (
        json.dumps(
            canonical.model_dump(mode="json"),
            sort_keys=True,
            indent=2,
            ensure_ascii=False,
        )
        + "\n"
    )


def graph_from_json(payload: str) -> ProgramGraphDocument:
    """Deserialize and schema-validate a serialized ProgramGraphDocument."""
    try:
        raw = json.loads(payload)
        return ProgramGraphDocument.model_validate(raw)
    except (json.JSONDecodeError, ValidationError) as exc:
        raise IRValidationError(f"Invalid serialized program graph: {exc}") from exc
