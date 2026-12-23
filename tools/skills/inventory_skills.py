"""Generate reproducible JSON inventories of AXIOMTRACE project-local skills."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from _common import compute_skill_manifest, discover_skills_from_config, parse_skill_markdown


def build_inventory(repo_root: Path) -> dict:
    """Build structured inventory for all discovered project-local skills."""
    repo_root = repo_root.resolve()
    discovered, config_errors = discover_skills_from_config(repo_root)
    records = []
    for item in discovered:
        skill_md = item.path / "SKILL.md"
        fm, _ = parse_skill_markdown(skill_md)
        manifest = compute_skill_manifest(item.path)
        rel_path = item.path.relative_to(repo_root).as_posix()
        origin = "project-native" if item.name.startswith("axiomtrace-") else "imported"
        records.append(
            {
                "name": fm.get("name", item.name),
                "directory_name": item.name,
                "origin": origin,
                "relative_path": rel_path,
                "source_entry": item.source_entry,
                "description": fm.get("description", ""),
                "license": fm.get("license"),
                "metadata": fm.get("metadata"),
                "file_count": len(manifest),
                "skill_md_sha256": manifest.get("SKILL.md"),
                "files_sha256": manifest,
            }
        )
    return {
        "repository_root": str(repo_root),
        "total_skills": len(records),
        "native_skills": sum(1 for r in records if r["origin"] == "project-native"),
        "imported_skills": sum(1 for r in records if r["origin"] == "imported"),
        "config_errors": config_errors,
        "skills": records,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Inventory AXIOMTRACE project-local skills.")
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--output", type=Path, default=None, help="Optional JSON output file path.")
    args = parser.parse_args(argv)

    inv = build_inventory(args.repo_root.resolve())
    payload = json.dumps(inv, indent=2)
    if args.output:
        args.output.write_text(payload + "\n", encoding="utf-8")
        print(f"Wrote inventory for {inv['total_skills']} skills to {args.output}")
    else:
        print(payload)
    return 1 if inv["config_errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
