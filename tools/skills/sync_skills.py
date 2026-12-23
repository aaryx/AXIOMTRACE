"""Safe, idempotent, project-scoped skill synchronization across agent client directories."""

from __future__ import annotations

import argparse
import os
import shutil
import sys
import uuid
from dataclasses import dataclass
from pathlib import Path

from _common import compute_skill_manifest, discover_skills_from_config, is_unsafe_link

SUPPORTED_TARGETS = {
    "agents": ".agents/skills",
    "claude": ".claude/skills",
    "github": ".github/skills",
}
MANAGED_MARKER = ".axiomtrace-managed"


@dataclass
class SyncSummary:
    """Summary of a synchronization plan or execution."""

    target_dir: Path
    total_skills: int
    created: int = 0
    updated: int = 0
    unchanged: int = 0
    dry_run: bool = True


def _copy_skill_atomic(src: Path, dest: Path, simulate_interrupt: bool = False) -> None:
    """Stage skill files into a temp sibling directory before atomic replacement."""
    stage_dir = dest.parent / f".staging-{dest.name}-{uuid.uuid4().hex[:8]}"
    try:
        for root, dirs, files in os.walk(src, followlinks=False):
            dirs[:] = sorted(d for d in dirs if not is_unsafe_link(Path(root) / d))
            rel_root = Path(root).relative_to(src)
            out_dir = stage_dir / rel_root
            out_dir.mkdir(parents=True, exist_ok=True)
            for fn in sorted(files):
                sp = Path(root) / fn
                if is_unsafe_link(sp):
                    raise ValueError(f"Refusing to sync symlink/junction: {sp}")
                shutil.copy2(sp, out_dir / fn)
        (stage_dir / MANAGED_MARKER).write_text("managed-by=axiomtrace-sync\n", encoding="utf-8")
        if simulate_interrupt:
            raise RuntimeError("Simulated interruption during staged sync")
        if dest.exists():
            shutil.rmtree(dest)
        stage_dir.rename(dest)
    except Exception:
        if stage_dir.exists():
            shutil.rmtree(stage_dir, ignore_errors=True)
        raise


def sync_to_target(
    repo_root: Path,
    target_key: str,
    apply: bool = False,
    overwrite_unmanaged: bool = False,
    simulate_interrupt: bool = False,
) -> SyncSummary:
    """Synchronize canonical skills into a client discovery folder safely and idempotently."""
    if target_key not in SUPPORTED_TARGETS:
        raise ValueError(
            f"Unsupported target {target_key!r}; expected one of {sorted(SUPPORTED_TARGETS)}"
        )
    repo_root = repo_root.resolve()
    target_dir = (repo_root / SUPPORTED_TARGETS[target_key]).resolve()
    if not target_dir.is_relative_to(repo_root.resolve()):
        raise ValueError(f"Target escapes repo root: {target_dir}")

    discovered, cfg_errors = discover_skills_from_config(repo_root)
    if cfg_errors:
        raise ValueError(f"Invalid discovery config: {cfg_errors}")

    seen_names: set[str] = set()
    for sk in discovered:
        if sk.name in seen_names:
            raise ValueError(f"Duplicate skill name prevents safe sync: {sk.name}")
        seen_names.add(sk.name)

    summary = SyncSummary(target_dir=target_dir, total_skills=len(discovered), dry_run=not apply)
    if apply:
        target_dir.mkdir(parents=True, exist_ok=True)

    for idx, sk in enumerate(discovered):
        dest = target_dir / sk.name
        if is_unsafe_link(dest):
            raise ValueError(f"Refusing to overwrite symlink/junction destination: {dest}")
        src_manifest = compute_skill_manifest(sk.path)

        if dest.exists():
            if not (dest / MANAGED_MARKER).exists() and not overwrite_unmanaged:
                raise FileExistsError(
                    f"Conflicting unmanaged destination exists: {dest}. Pass --overwrite-unmanaged to replace."
                )
            dst_manifest = compute_skill_manifest(dest)
            dst_manifest.pop(MANAGED_MARKER, None)
            if dst_manifest == src_manifest:
                summary.unchanged += 1
                continue
            summary.updated += 1
            if apply:
                _copy_skill_atomic(
                    sk.path, dest, simulate_interrupt=(simulate_interrupt and idx == 0)
                )
        else:
            summary.created += 1
            if apply:
                _copy_skill_atomic(
                    sk.path, dest, simulate_interrupt=(simulate_interrupt and idx == 0)
                )

    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Safely sync canonical AXIOMTRACE skills to client discovery paths."
    )
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--target", choices=sorted(SUPPORTED_TARGETS), required=True)
    parser.add_argument("--apply", action="store_true", help="Apply changes (default is dry-run).")
    parser.add_argument(
        "--overwrite-unmanaged", action="store_true", help="Replace unmanaged conflicting folders."
    )
    args = parser.parse_args(argv)

    summary = sync_to_target(
        args.repo_root.resolve(),
        args.target,
        apply=args.apply,
        overwrite_unmanaged=args.overwrite_unmanaged,
    )
    mode = "APPLIED" if not summary.dry_run else "DRY-RUN"
    print(
        f"[{mode}] target={summary.target_dir} total={summary.total_skills} "
        f"created={summary.created} updated={summary.updated} unchanged={summary.unchanged}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
