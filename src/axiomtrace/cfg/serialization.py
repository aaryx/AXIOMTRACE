"""Canonical deterministic JSON serialization for RepositoryCFGSet."""

from __future__ import annotations

import hashlib
import json

from pydantic import ValidationError

from axiomtrace.cfg.models import RepositoryCFGSet
from axiomtrace.core.errors import IRValidationError


def _canonical_dict(cfg_set: RepositoryCFGSet) -> dict[str, object]:
    payload = cfg_set.model_dump(mode="json")
    payload.pop("content_hash", None)
    return payload


def compute_cfg_hash(cfg_set: RepositoryCFGSet) -> str:
    """Compute SHA-256 content hash over canonical CFG JSON."""
    encoded = json.dumps(
        _canonical_dict(cfg_set),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def cfg_to_json(cfg_set: RepositoryCFGSet) -> str:
    """Serialize RepositoryCFGSet deterministically with embedded content_hash."""
    canonical = cfg_set.model_copy(update={"content_hash": compute_cfg_hash(cfg_set)})
    return (
        json.dumps(
            canonical.model_dump(mode="json"),
            sort_keys=True,
            indent=2,
            ensure_ascii=False,
        )
        + "\n"
    )


def cfg_from_json(payload: str) -> RepositoryCFGSet:
    """Deserialize JSON into a validated RepositoryCFGSet."""
    try:
        raw = json.loads(payload)
        return RepositoryCFGSet.model_validate(raw)
    except (json.JSONDecodeError, ValidationError) as exc:
        raise IRValidationError(f"Invalid serialized CFG set: {exc}") from exc
