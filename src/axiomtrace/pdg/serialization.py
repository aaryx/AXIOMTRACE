"""Deterministic JSON serialization and snapshot hashing for ProgramDependenceGraph."""

from __future__ import annotations

import hashlib
import json

from pydantic import ValidationError

from axiomtrace.core.errors import IRValidationError
from axiomtrace.pdg.models import ProgramDependenceGraph


def compute_pdg_hash(pdg: ProgramDependenceGraph) -> str:
    """Compute a deterministic SHA-256 hash over PDG contents excluding content_hash."""
    payload = pdg.model_dump(mode="json", exclude={"content_hash"})
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def pdg_to_json(pdg: ProgramDependenceGraph) -> str:
    """Serialize a ProgramDependenceGraph deterministically to formatted UTF-8 JSON."""
    payload = pdg.model_dump(mode="json")
    return json.dumps(payload, sort_keys=True, indent=2, ensure_ascii=False)


def pdg_from_json(raw_json: str) -> ProgramDependenceGraph:
    """Deserialize and validate a ProgramDependenceGraph JSON document."""
    try:
        data = json.loads(raw_json)
    except json.JSONDecodeError as exc:
        raise IRValidationError(f"Invalid PDG JSON: {exc}") from exc
    if not isinstance(data, dict) or data.get("schema_version") != "axiomtrace.pdg.v1":
        raise IRValidationError("Invalid or unsupported PDG schema_version")
    try:
        return ProgramDependenceGraph.model_validate(data)
    except ValidationError as exc:
        raise IRValidationError(f"Invalid PDG payload: {exc}") from exc
