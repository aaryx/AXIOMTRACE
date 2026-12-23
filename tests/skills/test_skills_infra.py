"""Comprehensive tests for AXIOMTRACE skill validation, inventory, and sync utilities."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parents[2] / "tools" / "skills"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from _common import compute_skill_manifest  # noqa: E402
from inventory_skills import build_inventory  # noqa: E402
from sync_skills import MANAGED_MARKER, sync_to_target  # noqa: E402
from verify_skills import validate_workspace  # noqa: E402


def _create_workspace(tmp: Path, skill_name: str = "demo-skill", with_lock: bool = True) -> Path:
    (tmp / ".agents").mkdir(parents=True, exist_ok=True)
    (tmp / ".agents" / "skills.json").write_text(
        json.dumps({"entries": [{"path": "skills"}]}), encoding="utf-8"
    )
    sk_dir = tmp / "skills" / skill_name
    (sk_dir / "references").mkdir(parents=True, exist_ok=True)
    (sk_dir / "references" / "guide.md").write_text("# Guide\n", encoding="utf-8")
    (sk_dir / "SKILL.md").write_text(
        f"---\nname: {skill_name}\ndescription: Valid test skill.\n---\n\nSee [guide](references/guide.md).\n",
        encoding="utf-8",
    )
    if with_lock:
        manifest = compute_skill_manifest(sk_dir)
        lock = {
            "schema_version": 1,
            "imported_skills": [],
            "native_skills": [
                {"name": skill_name, "sha256_manifest": manifest},
            ],
        }
        (tmp / "skills.lock.json").write_text(json.dumps(lock), encoding="utf-8")
    return tmp


class SkillInfrastructureTests(unittest.TestCase):
    def test_valid_workspace_and_inventory(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = _create_workspace(Path(td), "axiomtrace-demo")
            rep = validate_workspace(root)
            self.assertTrue(rep.ok, rep.errors)
            self.assertEqual(rep.passed_skills, 1)
            inv = build_inventory(root)
            self.assertEqual(inv["total_skills"], 1)
            self.assertEqual(inv["native_skills"], 1)

    def test_malformed_skill_md(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = _create_workspace(Path(td), with_lock=False)
            (root / "skills" / "demo-skill" / "SKILL.md").write_text(
                "# No frontmatter\n", encoding="utf-8"
            )
            rep = validate_workspace(root, require_lockfile=False)
            self.assertFalse(rep.ok)
            self.assertTrue(any("Malformed SKILL.md" in e for e in rep.errors))

    def test_invalid_yaml_frontmatter(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = _create_workspace(Path(td), with_lock=False)
            (root / "skills" / "demo-skill" / "SKILL.md").write_text(
                "---\nname: demo-skill\ndescription: [unclosed\n---\nBody\n",
                encoding="utf-8",
            )
            rep = validate_workspace(root, require_lockfile=False)
            self.assertFalse(rep.ok)
            self.assertTrue(any("invalid YAML" in e for e in rep.errors))

    def test_unsupported_metadata_detected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = _create_workspace(Path(td), with_lock=False)
            (root / "skills" / "demo-skill" / "SKILL.md").write_text(
                "---\nname: demo-skill\ndescription: Valid desc.\nrogue_field: true\n---\nBody\n",
                encoding="utf-8",
            )
            rep = validate_workspace(root, require_lockfile=False)
            self.assertFalse(rep.ok)
            self.assertTrue(
                any("Unsupported frontmatter field: 'rogue_field'" in e for e in rep.errors)
            )

    def test_duplicate_skill_names(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = _create_workspace(Path(td), with_lock=False)
            alt = root / "alt_skills" / "demo-skill"
            alt.mkdir(parents=True, exist_ok=True)
            (alt / "SKILL.md").write_text(
                "---\nname: demo-skill\ndescription: Duplicate.\n---\nBody\n",
                encoding="utf-8",
            )
            (root / ".agents" / "skills.json").write_text(
                json.dumps({"entries": [{"path": "skills"}, {"path": "alt_skills"}]}),
                encoding="utf-8",
            )
            rep = validate_workspace(root, require_lockfile=False)
            self.assertFalse(rep.ok)
            self.assertTrue(any("Duplicate skill name" in e for e in rep.errors))

    def test_missing_resources(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = _create_workspace(Path(td), with_lock=False)
            (root / "skills" / "demo-skill" / "SKILL.md").write_text(
                "---\nname: demo-skill\ndescription: Missing ref.\n---\nSee [missing](references/nope.md).\n",
                encoding="utf-8",
            )
            rep = validate_workspace(root, require_lockfile=False)
            self.assertFalse(rep.ok)
            self.assertTrue(any("Missing referenced resource" in e for e in rep.errors))

    def test_modified_hashes_detected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = _create_workspace(Path(td), with_lock=True)
            (root / "skills" / "demo-skill" / "references" / "guide.md").write_text(
                "# Tampered!\n", encoding="utf-8"
            )
            rep = validate_workspace(root, require_lockfile=True)
            self.assertFalse(rep.ok)
            self.assertTrue(any("SHA-256 manifest mismatch" in e for e in rep.errors))

    def test_unsafe_paths_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = _create_workspace(Path(td), with_lock=False)
            (root / "outside.txt").write_text("secret\n", encoding="utf-8")
            (root / "skills" / "demo-skill" / "SKILL.md").write_text(
                "---\nname: demo-skill\ndescription: Traversal.\n---\nSee [escape](../../outside.txt).\n",
                encoding="utf-8",
            )
            (root / ".agents" / "skills.json").write_text(
                json.dumps({"entries": [{"path": "skills"}, {"path": "../escape"}]}),
                encoding="utf-8",
            )
            rep = validate_workspace(root, require_lockfile=False)
            self.assertFalse(rep.ok)
            self.assertTrue(
                any("Unsafe or invalid skills.json entry path" in e for e in rep.errors)
            )
            self.assertTrue(any("Unsafe relative link" in e for e in rep.errors))

    def test_conflicting_destination_blocks_sync(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = _create_workspace(Path(td), with_lock=False)
            unmanaged = root / ".claude" / "skills" / "demo-skill"
            unmanaged.mkdir(parents=True, exist_ok=True)
            (unmanaged / "SKILL.md").write_text("user local skill\n", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                sync_to_target(root, "claude", apply=False)

    def test_interrupted_sync_is_atomic(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = _create_workspace(Path(td), with_lock=False)
            with self.assertRaises(RuntimeError):
                sync_to_target(root, "github", apply=True, simulate_interrupt=True)
            dest = root / ".github" / "skills" / "demo-skill"
            self.assertFalse(dest.exists())
            leftover = list((root / ".github" / "skills").glob(".staging-*"))
            self.assertEqual(leftover, [])

    def test_idempotent_reinstallation(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = _create_workspace(Path(td), with_lock=False)
            first = sync_to_target(root, "claude", apply=True)
            self.assertEqual(first.created, 1)
            self.assertEqual(first.unchanged, 0)
            self.assertTrue((root / ".claude" / "skills" / "demo-skill" / MANAGED_MARKER).exists())

            second = sync_to_target(root, "claude", apply=True)
            self.assertEqual(second.created, 0)
            self.assertEqual(second.updated, 0)
            self.assertEqual(second.unchanged, 1)

    def test_symlink_or_junction_traversal_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = _create_workspace(Path(td), with_lock=False)
            outside = root / "outside_dir"
            outside.mkdir()
            (outside / "leak.txt").write_text("secret", encoding="utf-8")
            link_path = root / "skills" / "demo-skill" / "linked_out"

            created_link = False
            try:
                os.symlink(outside, link_path, target_is_directory=True)
                created_link = True
            except OSError:
                if os.name == "nt":
                    proc = subprocess.run(
                        ["cmd", "/c", "mklink", "/J", str(link_path), str(outside)],
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    created_link = proc.returncode == 0

            self.assertTrue(
                created_link, "Failed to create symlink or Windows junction in test temp dir"
            )
            rep = validate_workspace(root, require_lockfile=False)
            self.assertFalse(rep.ok)
            self.assertTrue(any("Unsafe symlink/junction" in e for e in rep.errors), rep.errors)
            with self.assertRaises(ValueError):
                sync_to_target(root, "claude", apply=True)


if __name__ == "__main__":
    unittest.main()
