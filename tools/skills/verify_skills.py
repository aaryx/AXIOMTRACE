"""Validate skill metadata, structure, references, security, and lockfile hashes."""

from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from _common import (
    ALLOWED_SPEC_FIELDS,
    KNOWN_EXTENSION_FIELDS,
    MARKDOWN_LINK_RE,
    NAME_PATTERN,
    DiscoveredSkill,
    compute_skill_manifest,
    discover_skills_from_config,
    is_unsafe_link,
    parse_skill_markdown,
    strip_fenced_code_blocks,
    validate_safe_child,
)


@dataclass
class ValidationReport:
    """Result of validating a project-local skill collection."""

    checked_skills: int = 0
    passed_skills: int = 0
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return len(self.errors) == 0


def validate_single_skill(
    skill: DiscoveredSkill,
    repo_root: Path,
    strict_extensions: bool = False,
) -> tuple[list[str], list[str]]:
    """Validate one skill directory against the Agent Skills Open Standard and safety rules."""
    errors: list[str] = []
    warnings: list[str] = []
    prefix = f"[{skill.name}]"

    # 1. Symlink and traversal scan across entire skill directory
    for root, dirs, files in os.walk(skill.path, followlinks=False):
        root_p = Path(root)
        for d in dirs:
            dp = root_p / d
            if is_unsafe_link(dp):
                errors.append(f"{prefix} Unsafe symlink/junction directory: {dp}")
            else:
                try:
                    validate_safe_child(skill.path, dp)
                except ValueError as exc:
                    errors.append(f"{prefix} {exc}")
        for fn in files:
            fp = root_p / fn
            if is_unsafe_link(fp):
                errors.append(f"{prefix} Unsafe symlink/junction file: {fp}")
            else:
                try:
                    validate_safe_child(skill.path, fp)
                except ValueError as exc:
                    errors.append(f"{prefix} {exc}")

    # 2. Parse SKILL.md frontmatter
    skill_md = skill.path / "SKILL.md"
    if not skill_md.exists():
        errors.append(f"{prefix} Missing SKILL.md")
        return errors, warnings

    try:
        fm, body = parse_skill_markdown(skill_md)
    except Exception as exc:
        errors.append(f"{prefix} Malformed SKILL.md / invalid YAML: {exc}")
        return errors, warnings

    # 3. Validate required fields
    name = fm.get("name")
    if not isinstance(name, str) or not name:
        errors.append(f"{prefix} Missing or non-string 'name' field")
    else:
        if len(name) > 64:
            errors.append(f"{prefix} 'name' exceeds 64 chars ({len(name)})")
        if not NAME_PATTERN.match(name):
            errors.append(f"{prefix} Invalid 'name' format: {name!r}")
        if name != skill.path.name:
            errors.append(f"{prefix} 'name' ({name!r}) must match directory ({skill.path.name!r})")

    desc = fm.get("description")
    if not isinstance(desc, str) or not desc.strip():
        errors.append(f"{prefix} Missing or empty 'description' field")
    elif len(desc) > 1024:
        errors.append(f"{prefix} 'description' exceeds 1024 chars ({len(desc)})")

    compat = fm.get("compatibility")
    if compat is not None and (
        not isinstance(compat, str) or not compat.strip() or len(compat) > 500
    ):
        errors.append(f"{prefix} Invalid 'compatibility' (must be 1..500 chars string)")

    meta = fm.get("metadata")
    if meta is not None and not isinstance(meta, dict):
        errors.append(f"{prefix} 'metadata' must be a key-value mapping")

    # 4. Unsupported metadata detection
    for key in sorted(fm.keys()):
        if key in ALLOWED_SPEC_FIELDS:
            continue
        if key in KNOWN_EXTENSION_FIELDS:
            msg = f"{prefix} Host-specific extension frontmatter key: {key!r}"
            if strict_extensions:
                errors.append(msg)
            else:
                warnings.append(msg)
        else:
            errors.append(f"{prefix} Unsupported frontmatter field: {key!r}")

    # 5. Relative link & missing resource checks
    clean_body = strip_fenced_code_blocks(body)
    for raw_target in MARKDOWN_LINK_RE.findall(clean_body):
        if raw_target.startswith(("http://", "https://", "mailto:", "#")):
            continue
        if raw_target.startswith("**"):
            continue
        if raw_target.startswith("{baseDir}/"):
            rel_target = raw_target[len("{baseDir}/") :]
            candidate = skill.path / rel_target
        elif raw_target.startswith("plugins/"):
            # Upstream cross-plugin doc mention (e.g., testing-handbook-generator)
            warnings.append(f"{prefix} Upstream repo-relative mention: {raw_target}")
            continue
        else:
            candidate = skill.path / raw_target

        # Allow parent traversal inside explicit plugin_root for bundled ToB plugins,
        # or sibling cross-skill links within skills/ when the sibling is an approved skill.
        if skill.plugin_root is not None:
            boundary = skill.plugin_root
        elif raw_target.startswith("../") and not raw_target.startswith("../../"):
            boundary = (repo_root / "skills").resolve()
        else:
            boundary = skill.path
        try:
            resolved = validate_safe_child(boundary, candidate)
        except ValueError as exc:
            errors.append(f"{prefix} Unsafe relative link {raw_target!r}: {exc}")
            continue
        if not resolved.exists():
            errors.append(f"{prefix} Missing referenced resource: {raw_target!r}")

    return errors, warnings


def validate_workspace(
    repo_root: Path,
    lockfile_path: Path | None = None,
    require_lockfile: bool = True,
    strict_extensions: bool = False,
) -> ValidationReport:
    """Validate all discovered skills, duplicates, config paths, and lockfile hashes."""
    report = ValidationReport()
    repo_root = repo_root.resolve()
    discovered, cfg_errors = discover_skills_from_config(repo_root)
    report.errors.extend(cfg_errors)

    # Check duplicate skill names
    seen: dict[str, Path] = {}
    for sk in discovered:
        if sk.name in seen:
            report.errors.append(f"Duplicate skill name {sk.name!r}: {seen[sk.name]} and {sk.path}")
        else:
            seen[sk.name] = sk.path

    # Validate each skill
    for sk in discovered:
        report.checked_skills += 1
        errs, warns = validate_single_skill(sk, repo_root, strict_extensions=strict_extensions)
        report.errors.extend(errs)
        report.warnings.extend(warns)
        if not errs:
            report.passed_skills += 1

    # Validate lockfile
    lf_path = lockfile_path or (repo_root / "skills.lock.json")
    if not lf_path.exists():
        if require_lockfile:
            report.errors.append(f"Missing required lockfile: {lf_path}")
        return report

    try:
        lock_data = json.loads(lf_path.read_text(encoding="utf-8"))
    except Exception as exc:
        report.errors.append(f"Invalid lockfile JSON {lf_path}: {exc}")
        return report

    locked_entries: dict[str, dict[str, Any]] = {}
    for group in ("imported_skills", "native_skills"):
        for rec in lock_data.get(group, []):
            locked_entries[rec["name"]] = rec

    for sk in discovered:
        if sk.name not in locked_entries:
            report.errors.append(f"[{sk.name}] Missing entry in skills.lock.json")
            continue
        rec = locked_entries[sk.name]
        expected_manifest = rec.get("sha256_manifest") or {}
        try:
            actual_manifest = compute_skill_manifest(sk.path)
        except ValueError as exc:
            report.errors.append(f"[{sk.name}] Manifest computation failed: {exc}")
            continue
        if expected_manifest != actual_manifest:
            missing = set(expected_manifest) - set(actual_manifest)
            extra = set(actual_manifest) - set(expected_manifest)
            changed = [
                k
                for k in set(expected_manifest) & set(actual_manifest)
                if expected_manifest[k] != actual_manifest[k]
            ]
            report.errors.append(
                f"[{sk.name}] SHA-256 manifest mismatch (missing={sorted(missing)}, extra={sorted(extra)}, modified={sorted(changed)})"
            )

    for locked_name in sorted(set(locked_entries) - set(seen)):
        report.errors.append(
            f"[{locked_name}] Present in skills.lock.json but not discovered on disk"
        )

    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate AXIOMTRACE skills and integrity lockfile."
    )
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--no-lockfile", action="store_true", help="Skip lockfile verification.")
    parser.add_argument(
        "--strict-extensions", action="store_true", help="Treat non-core extension keys as errors."
    )
    args = parser.parse_args(argv)

    rep = validate_workspace(
        args.repo_root.resolve(),
        require_lockfile=not args.no_lockfile,
        strict_extensions=args.strict_extensions,
    )
    print(
        f"Checked skills: {rep.checked_skills}, Passed: {rep.passed_skills}, Warnings: {len(rep.warnings)}, Errors: {len(rep.errors)}"
    )
    for w in rep.warnings:
        print(f"WARN: {w}")
    for e in rep.errors:
        print(f"ERROR: {e}")
    return 0 if rep.ok else 1


if __name__ == "__main__":
    sys.exit(main())
