"""Configurable exclusion rules for generated, vendor, and environment directories."""

from __future__ import annotations

from pathlib import PurePosixPath

from pydantic import BaseModel, ConfigDict

DEFAULT_EXCLUDED_DIRS: tuple[str, ...] = (
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    "build",
    "dist",
    "node_modules",
    ".mypy_cache",
    ".ruff_cache",
    ".pytest_cache",
    ".tox",
    ".eggs",
)


class ExclusionPolicy(BaseModel):
    """Explicit exclusion policy separate from unknown, unreadable, or unsupported files.

    Gitignore policy: `.gitignore` files inside untrusted target repositories are NOT
    executed or implicitly applied as silent exclusions. Only explicitly configured
    directories/patterns here are excluded and recorded in the manifest.
    """

    model_config = ConfigDict(frozen=True)

    excluded_dir_names: tuple[str, ...] = DEFAULT_EXCLUDED_DIRS
    excluded_suffixes: tuple[str, ...] = (".pyc", ".pyo", ".pyd", ".so", ".dll", ".exe")

    def match_exclusion(self, relative_posix_path: str) -> str | None:
        """Return explicit exclusion reason if path matches policy, else None."""
        parts = PurePosixPath(relative_posix_path).parts
        dir_set = set(self.excluded_dir_names)
        for seg in parts[:-1]:
            if seg in dir_set:
                return f"excluded_dir:{seg}"
        filename = parts[-1] if parts else relative_posix_path
        for suffix in self.excluded_suffixes:
            if filename.endswith(suffix):
                return f"excluded_suffix:{suffix}"
        return None
