"""Deterministic JSON serialization for SourceInventoryManifest."""

from __future__ import annotations

from axiomtrace.inventory.models import SourceInventoryManifest


def manifest_to_json(manifest: SourceInventoryManifest) -> str:
    """Serialize SourceInventoryManifest deterministically as formatted JSON."""
    return manifest.model_dump_json(indent=2)


def manifest_from_json(payload: str) -> SourceInventoryManifest:
    """Deserialize and validate a SourceInventoryManifest from JSON."""
    return SourceInventoryManifest.model_validate_json(payload)
