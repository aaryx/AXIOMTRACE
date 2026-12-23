"""Shared helpers for AXIOMTRACE skill discovery, validation, and integrity checks."""

from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

NAME_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
ALLOWED_SPEC_FIELDS = {
    "name",
    "description",
    "license",
    "compatibility",
    "metadata",
    "allowed-tools",
}
KNOWN_EXTENSION_FIELDS = {
    "argument-hint",
    "disable-model-invocation",
    "effort",
    "type",
    "user-invocable",
}
MARKDOWN_LINK_RE = re.compile(r"\[[^\]]*\]\(([^)#\s]+)")


@dataclass(frozen=True)
class DiscoveredSkill:
    """Represents a skill directory discovered from workspace configuration."""

    name: str
    path: Path
    source_entry: str
    plugin_root: Path | None = None


def is_unsafe_link(path: Path) -> bool:
    """Return True if path is a symlink or Windows directory junction."""
    if path.is_symlink():
        return True
    is_junc = getattr(path, "is_junction", None)
    return bool(is_junc and is_junc())


def sha256_file(path: Path) -> str:
    """Return hex SHA-256 digest of a file without following unsafe symlinks."""
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def compute_skill_manifest(skill_dir: Path) -> dict[str, str]:
    """Compute sorted relative-path -> SHA-256 map for all regular files in skill_dir."""
    manifest: dict[str, str] = {}
    for root, dirs, files in os.walk(skill_dir, followlinks=False):
        dirs.sort()
        files.sort()
        root_path = Path(root)
        for d in dirs:
            dp = root_path / d
            if is_unsafe_link(dp):
                raise ValueError(f"Unsafe symlink/junction directory detected: {dp}")
        for fn in files:
            fp = root_path / fn
            if is_unsafe_link(fp):
                raise ValueError(f"Unsafe symlink/junction file detected: {fp}")
            rel = fp.relative_to(skill_dir).as_posix()
            manifest[rel] = sha256_file(fp)
    return manifest


def parse_skill_markdown(skill_md: Path) -> tuple[dict[str, Any], str]:
    """Parse SKILL.md YAML frontmatter and markdown body strictly."""
    if is_unsafe_link(skill_md):
        raise ValueError(f"SKILL.md cannot be a symlink/junction: {skill_md}")
    text = skill_md.read_text(encoding="utf-8")
    if not text.startswith("---"):
        raise ValueError("Missing opening YAML frontmatter delimiter '---'")
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        raise ValueError("Opening line must be exact '---'")
    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        raise ValueError("Missing closing YAML frontmatter delimiter '---'")
    fm_raw = "".join(lines[1:end_idx])
    body = "".join(lines[end_idx + 1 :])
    data = yaml.safe_load(fm_raw)
    if not isinstance(data, dict):
        raise ValueError("YAML frontmatter must parse to a mapping")
    return data, body


def validate_safe_child(base: Path, target: Path) -> Path:
    """Resolve target and ensure it does not escape base via symlinks or traversal."""
    base_resolved = base.resolve()
    target_resolved = target.resolve()
    if not target_resolved.is_relative_to(base_resolved):
        raise ValueError(f"Path traversal escapes base directory {base_resolved}: {target}")
    return target_resolved


def strip_fenced_code_blocks(markdown: str) -> str:
    """Remove fenced code blocks so illustrative snippets aren't treated as file links."""
    out_lines: list[str] = []
    in_fence = False
    fence_marker = ""
    for line in markdown.splitlines():
        stripped = line.lstrip()
        if stripped.startswith(("```", "~~~")):
            marker = stripped[:3]
            if not in_fence:
                in_fence = True
                fence_marker = marker
                continue
            if marker == fence_marker:
                in_fence = False
                fence_marker = ""
                continue
        if not in_fence:
            out_lines.append(line)
    return "\n".join(out_lines)


def discover_skills_from_config(repo_root: Path) -> tuple[list[DiscoveredSkill], list[str]]:
    """Discover skills using .agents/skills.json (or skills/ fallback) with strict path checks."""
    errors: list[str] = []
    discovered: list[DiscoveredSkill] = []
    config_path = repo_root / ".agents" / "skills.json"

    if config_path.exists():
        cfg = json.loads(config_path.read_text(encoding="utf-8"))
        entries = cfg.get("entries", [])
        for entry in entries:
            rel_entry = entry.get("path", "")
            if not rel_entry or rel_entry.startswith("/") or ".." in Path(rel_entry).parts:
                errors.append(f"Unsafe or invalid skills.json entry path: {rel_entry!r}")
                continue
            entry_dir = (repo_root / rel_entry).resolve()
            if not entry_dir.is_relative_to(repo_root.resolve()):
                errors.append(f"Entry escapes repository root: {rel_entry!r}")
                continue
            if not entry_dir.is_dir():
                errors.append(f"Configured entry directory does not exist: {rel_entry}")
                continue
            excludes = set(entry.get("exclude", []))
            include_only = set(entry.get("include_only", []))
            plugin_root: Path | None = None
            if entry_dir.name == "skills" and entry_dir.parent.parent.name == "_plugins":
                plugin_root = entry_dir.parent

            for child in sorted(entry_dir.iterdir()):
                if child.name in excludes:
                    continue
                if include_only and child.name not in include_only:
                    continue
                if is_unsafe_link(child):
                    errors.append(f"Unsafe symlink/junction skill directory: {child}")
                    continue
                if child.is_dir() and (child / "SKILL.md").exists():
                    discovered.append(
                        DiscoveredSkill(
                            name=child.name,
                            path=child,
                            source_entry=rel_entry,
                            plugin_root=plugin_root,
                        )
                    )
    else:
        skills_dir = repo_root / "skills"
        if skills_dir.is_dir():
            for child in sorted(skills_dir.iterdir()):
                if child.is_dir() and (child / "SKILL.md").exists():
                    discovered.append(
                        DiscoveredSkill(
                            name=child.name,
                            path=child,
                            source_entry="skills",
                            plugin_root=None,
                        )
                    )
    return discovered, errors
