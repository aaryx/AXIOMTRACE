"""Configurable, validated resource bounds for AXIOMTRACE analysis."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ResourceLimits(BaseModel):
    """Validated resource ceilings preventing unbounded memory or CPU exhaustion."""

    model_config = ConfigDict(frozen=True)

    max_file_bytes: int = Field(default=2 * 1024 * 1024, gt=0)
    max_total_bytes: int = Field(default=128 * 1024 * 1024, gt=0)
    max_file_count: int = Field(default=10_000, gt=0)
    max_dir_depth: int = Field(default=32, gt=0)
    max_parse_bytes: int = Field(default=2 * 1024 * 1024, gt=0)
    max_ast_depth: int = Field(default=512, gt=0)
    max_diagnostics: int = Field(default=5_000, gt=0)
    max_ir_nodes: int = Field(default=500_000, gt=0)
    deadline_seconds: float | None = Field(default=300.0, gt=0.0)

    @model_validator(mode="after")
    def _validate_cross_bounds(self) -> ResourceLimits:
        if self.max_total_bytes < self.max_file_bytes:
            raise ValueError("max_total_bytes must be >= max_file_bytes")
        return self
