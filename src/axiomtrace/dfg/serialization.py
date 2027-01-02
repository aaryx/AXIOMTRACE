"""Deterministic JSON serialization and snapshot hashing for RepositoryDFGSet."""

from __future__ import annotations

import hashlib
import json

from pydantic import ValidationError

from axiomtrace.core.errors import IRValidationError
from axiomtrace.dfg.models import RepositoryDFGSet


def compute_dfg_hash(dfg_set: RepositoryDFGSet) -> str:
    """Compute a deterministic SHA-256 hash excluding content_hash itself."""
    payload = dfg_set.model_dump(mode="json", exclude={"content_hash"})
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def dfg_to_json(dfg_set: RepositoryDFGSet) -> str:
    """Serialize a RepositoryDFGSet deterministically to formatted UTF-8 JSON."""
    payload = dfg_set.model_dump(mode="json")
    return json.dumps(payload, sort_keys=True, indent=2, ensure_ascii=False)


def dfg_from_json(raw_json: str) -> RepositoryDFGSet:
    """Deserialize and validate a RepositoryDFGSet JSON document."""
    try:
        data = json.loads(raw_json)
    except json.JSONDecodeError as exc:
        raise IRValidationError(f"Invalid DFG JSON: {exc}") from exc
    if not isinstance(data, dict) or data.get("schema_version") != "axiomtrace.dfg.v1":
        raise IRValidationError("Invalid or unsupported DFG schema_version")
    try:
        return RepositoryDFGSet.model_validate(data)
    except ValidationError as exc:
        raise IRValidationError(f"Invalid DFG payload: {exc}") from exc
