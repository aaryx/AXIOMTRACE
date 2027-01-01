"""Optional version-gated Trailmark compatibility probe per ADR-0002."""

from __future__ import annotations

import importlib.metadata
import importlib.util

from pydantic import BaseModel, ConfigDict


class TrailmarkCompatibilityReport(BaseModel):
    """Availability and version-compatibility status for optional trailmark extra."""

    model_config = ConfigDict(frozen=True)

    adapter_name: str = "trailmark"
    optional_extra: str = "trailmark>=0.10.0,<0.11"
    available: bool
    installed_version: str | None = None
    deferred_reason: str | None = None


def probe_trailmark_adapter() -> TrailmarkCompatibilityReport:
    """Check whether optional `trailmark` is available without requiring it at runtime."""
    spec = importlib.util.find_spec("trailmark")
    if spec is None:
        return TrailmarkCompatibilityReport(
            available=False,
            deferred_reason=(
                "Optional [trailmark] extra is not installed in the locked environment; "
                "ADR-0002 keeps native rustworkx as primary backend and defers live "
                "Trailmark differential adapter execution to environments with `trailmark>=0.10.0`."
            ),
        )
    try:
        ver = importlib.metadata.version("trailmark")
    except importlib.metadata.PackageNotFoundError:
        ver = None
    return TrailmarkCompatibilityReport(
        available=True,
        installed_version=ver,
        deferred_reason=None,
    )
