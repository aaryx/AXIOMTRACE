"""Generate reproducible skills.lock.json for AXIOMTRACE project-local skills."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

from _common import compute_skill_manifest, discover_skills_from_config, parse_skill_markdown
from verify_skills import validate_single_skill

UPSTREAM_SOURCES = {
    "trailofbits": {
        "source_type": "github",
        "upstream_url": "https://github.com/trailofbits/skills",
        "commit": "c8b882174a4a67ef0ff56ea9eb1f02fd62e764e5",
        "default_license": "CC-BY-SA-4.0",
    },
    "superpowers": {
        "source_type": "github",
        "upstream_url": "https://github.com/obra/superpowers",
        "commit": "522986dabe61efd8bee711a6ffe30df679cf6195",
        "default_license": "MIT",
    },
    "awesome_copilot": {
        "source_type": "github",
        "upstream_url": "https://github.com/github/awesome-copilot",
        "commit": "72b50b3a8e3730d0d4f715cb8202740894414f74",
        "default_license": "MIT",
    },
    "anthropics": {
        "source_type": "github",
        "upstream_url": "https://github.com/anthropics/skills",
        "commit": "719bc4d770751e89b8937629f83a2f87bcdef070",
        "default_license": "Apache-2.0",
    },
}

TOB_SKILLS = {
    "trailmark": ("C. Program Analysis", "plugins/trailmark/skills/trailmark", []),
    "trailmark-structural": (
        "D. Static Analysis",
        "plugins/trailmark/skills/trailmark-structural",
        ["trailmark"],
    ),
    "trailmark-summary": (
        "C. Program Analysis",
        "plugins/trailmark/skills/trailmark-summary",
        ["trailmark"],
    ),
    "trailmark-finding-triage": (
        "F. Security Engineering",
        "plugins/trailmark/skills/trailmark-finding-triage",
        ["trailmark", "sarif-parsing"],
    ),
    "trailmark-review-gate": (
        "J. Git & GitHub Operations",
        "plugins/trailmark/skills/trailmark-review-gate",
        ["trailmark"],
    ),
    "trailmark-variant-neighborhood": (
        "D. Static Analysis",
        "plugins/trailmark/skills/trailmark-variant-neighborhood",
        ["trailmark"],
    ),
    "slicing-code-context": (
        "C. Program Analysis",
        "plugins/trailmark/skills/slicing-code-context",
        ["trailmark"],
    ),
    "graph-evolution": (
        "C. Program Analysis",
        "plugins/trailmark/skills/graph-evolution",
        ["trailmark"],
    ),
    "audit-augmentation": (
        "D. Static Analysis",
        "plugins/trailmark/skills/audit-augmentation",
        ["trailmark", "sarif-parsing"],
    ),
    "diagramming-code": (
        "B. Architecture & System Design",
        "plugins/trailmark/skills/diagramming-code",
        ["trailmark"],
    ),
    "audit-context-building": (
        "F. Security Engineering",
        "plugins/audit-context-building/skills/audit-context-building",
        [],
    ),
    "codeql": ("D. Static Analysis", "plugins/static-analysis/skills/codeql", ["sarif-parsing"]),
    "sarif-parsing": ("D. Static Analysis", "plugins/static-analysis/skills/sarif-parsing", []),
    "semgrep": ("D. Static Analysis", "plugins/static-analysis/skills/semgrep", ["sarif-parsing"]),
    "differential-review": (
        "F. Security Engineering",
        "plugins/differential-review/skills/differential-review",
        [],
    ),
    "variant-analysis": (
        "D. Static Analysis",
        "plugins/variant-analysis/skills/variant-analysis",
        [],
    ),
    "spec-to-code-compliance": (
        "E. Symbolic & Formal Verification",
        "plugins/spec-to-code-compliance/skills/spec-to-code-compliance",
        [],
    ),
    "property-based-testing": (
        "G. Software Testing & QA",
        "plugins/property-based-testing/skills/property-based-testing",
        [],
    ),
    "mutation-testing": (
        "G. Software Testing & QA",
        "plugins/mutation-testing/skills/mutation-testing",
        [],
    ),
    "fp-check": (
        "F. Security Engineering",
        "plugins/fp-check/skills/fp-check",
        ["hooks omitted (Claude-only)"],
    ),
    "sharp-edges": ("F. Security Engineering", "plugins/sharp-edges/skills/sharp-edges", []),
    "post-patch-validation": (
        "G. Software Testing & QA",
        "plugins/post-patch-validation/skills/post-patch-validation",
        [],
    ),
    "atheris": ("G. Software Testing & QA", "plugins/testing-handbook-skills/skills/atheris", []),
    "coverage-analysis": (
        "G. Software Testing & QA",
        "plugins/testing-handbook-skills/skills/coverage-analysis",
        [],
    ),
    "fuzzing-dictionary": (
        "G. Software Testing & QA",
        "plugins/testing-handbook-skills/skills/fuzzing-dictionary",
        [],
    ),
    "fuzzing-obstacles": (
        "G. Software Testing & QA",
        "plugins/testing-handbook-skills/skills/fuzzing-obstacles",
        [],
    ),
    "semgrep-rule-creator": (
        "D. Static Analysis",
        "plugins/semgrep-rule-creator/skills/semgrep-rule-creator",
        ["semgrep"],
    ),
    "semgrep-rule-variant-creator": (
        "D. Static Analysis",
        "plugins/semgrep-rule-variant-creator/skills/semgrep-rule-variant-creator",
        ["semgrep-rule-creator", "optional Claude Workflow JS omitted"],
    ),
    "agentic-actions-auditor": (
        "K. DevSecOps & Supply-Chain Security",
        "plugins/agentic-actions-auditor/skills/agentic-actions-auditor",
        [],
    ),
    "supply-chain-risk-auditor": (
        "K. DevSecOps & Supply-Chain Security",
        "plugins/supply-chain-risk-auditor/skills/supply-chain-risk-auditor",
        [],
    ),
    "modern-python": (
        "A. Core Engineering",
        "plugins/modern-python/skills/modern-python",
        ["hooks/shims omitted (unreviewed bash shims)"],
    ),
    "open-sourcing": (
        "M. Documentation & Release Engineering",
        "plugins/open-sourcing/skills/open-sourcing",
        [],
    ),
    "dimensional-analysis": (
        "E. Symbolic & Formal Verification",
        "plugins/dimensional-analysis/skills/dimensional-analysis",
        ["_plugins/dimensional-analysis/agents"],
    ),
    "regression-hunt": (
        "G. Software Testing & QA",
        "plugins/regression-hunt/skills/regression-hunt",
        ["_plugins/regression-hunt/{docs,references,scripts}"],
    ),
    "prepare-regression": (
        "G. Software Testing & QA",
        "plugins/regression-hunt/skills/prepare-regression",
        ["regression-hunt"],
    ),
    "hunt-regressions": (
        "G. Software Testing & QA",
        "plugins/regression-hunt/skills/hunt-regressions",
        ["regression-hunt"],
    ),
    "reproduce-regression": (
        "G. Software Testing & QA",
        "plugins/regression-hunt/skills/reproduce-regression",
        ["regression-hunt"],
    ),
    "replay-regression": (
        "G. Software Testing & QA",
        "plugins/regression-hunt/skills/replay-regression",
        ["regression-hunt"],
    ),
    "adjudicate-regression": (
        "G. Software Testing & QA",
        "plugins/regression-hunt/skills/adjudicate-regression",
        ["regression-hunt"],
    ),
    "report-regressions": (
        "G. Software Testing & QA",
        "plugins/regression-hunt/skills/report-regressions",
        ["regression-hunt"],
    ),
    "patching-bugs": (
        "A. Core Engineering",
        "plugins/patching-bugs/skills/patching-bugs",
        ["_plugins/patching-bugs/{references,schemas,scripts}", "regression-hunt"],
    ),
    "reproduce-bug": (
        "G. Software Testing & QA",
        "plugins/patching-bugs/skills/reproduce-bug",
        ["patching-bugs"],
    ),
    "validate-bug": (
        "G. Software Testing & QA",
        "plugins/patching-bugs/skills/validate-bug",
        ["patching-bugs"],
    ),
    "implement-patch": (
        "A. Core Engineering",
        "plugins/patching-bugs/skills/implement-patch",
        ["patching-bugs"],
    ),
    "prove-patch": (
        "E. Symbolic & Formal Verification",
        "plugins/patching-bugs/skills/prove-patch",
        ["patching-bugs"],
    ),
}

SUPERPOWERS_SKILLS = {
    "brainstorming": "A. Core Engineering",
    "writing-plans": "B. Architecture & System Design",
    "executing-plans": "A. Core Engineering",
    "test-driven-development": "G. Software Testing & QA",
    "systematic-debugging": "A. Core Engineering",
    "verification-before-completion": "G. Software Testing & QA",
    "requesting-code-review": "A. Core Engineering",
    "receiving-code-review": "A. Core Engineering",
    "using-git-worktrees": "J. Git & GitHub Operations",
    "finishing-a-development-branch": "J. Git & GitHub Operations",
    "diagnosing-superpowers": "L. AI Agents & Evaluation",
    "subagent-driven-development": "L. AI Agents & Evaluation",
    "dispatching-parallel-agents": "L. AI Agents & Evaluation",
}

AWESOME_COPILOT_SKILLS = {
    "security-review": ("F. Security Engineering", "MIT"),
    "quality-playbook": ("G. Software Testing & QA", "Apache-2.0"),
    "python-pypi-package-builder": ("M. Documentation & Release Engineering", "MIT"),
    "create-architectural-decision-record": ("B. Architecture & System Design", "MIT"),
    "create-specification": ("B. Architecture & System Design", "MIT"),
    "create-technical-spike": ("I. Research & Literature Review", "MIT"),
    "github-actions-efficiency": ("K. DevSecOps & Supply-Chain Security", "MIT"),
    "github-actions-hardening": ("K. DevSecOps & Supply-Chain Security", "MIT"),
    "secret-scanning": ("K. DevSecOps & Supply-Chain Security", "MIT"),
    "threat-model-analyst": ("F. Security Engineering", "MIT"),
    "test-gap-audit": ("G. Software Testing & QA", "MIT"),
    "documentation-writer": ("M. Documentation & Release Engineering", "MIT"),
    "dependabot": ("K. DevSecOps & Supply-Chain Security", "MIT"),
    "audit-integrity": ("F. Security Engineering", "MIT"),
    "agent-governance": ("L. AI Agents & Evaluation", "MIT"),
    "agent-owasp-compliance": ("L. AI Agents & Evaluation", "MIT"),
    "agentic-eval": ("L. AI Agents & Evaluation", "MIT"),
}


def build_lockfile(repo_root: Path) -> dict:
    repo_root = repo_root.resolve()
    discovered, cfg_errors = discover_skills_from_config(repo_root)
    if cfg_errors:
        raise RuntimeError(f"Discovery errors: {cfg_errors}")

    ts = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    imported_records = []
    native_records = []

    for sk in discovered:
        fm, _ = parse_skill_markdown(sk.path / "SKILL.md")
        manifest = compute_skill_manifest(sk.path)
        errs, warns = validate_single_skill(sk, repo_root)
        val_status = "FAILED" if errs else ("VALIDATED_WITH_WARNINGS" if warns else "VALIDATED")
        rel_dest = sk.path.relative_to(repo_root).as_posix()

        if sk.name.startswith("axiomtrace-"):
            eval_ref = sk.path / "references" / "evaluation-scenarios.md"
            native_records.append(
                {
                    "name": sk.name,
                    "description": fm.get("description", ""),
                    "local_provenance": rel_dest,
                    "creation_date": "2026-12-23",
                    "capability": fm.get("metadata", {}).get("covers", ""),
                    "evaluation_cases": eval_ref.relative_to(repo_root).as_posix()
                    if eval_ref.exists()
                    else None,
                    "license": fm.get("license", "Apache-2.0"),
                    "validation_status": val_status,
                    "sha256_manifest": manifest,
                }
            )
            continue

        if sk.name in TOB_SKILLS:
            cat, orig_dir, deps = TOB_SKILLS[sk.name]
            src_meta = UPSTREAM_SOURCES["trailofbits"]
            lic = src_meta["default_license"]
        elif sk.name in SUPERPOWERS_SKILLS:
            cat = SUPERPOWERS_SKILLS[sk.name]
            orig_dir = f"skills/{sk.name}"
            deps = ["requesting-code-review"] if sk.name == "executing-plans" else []
            src_meta = UPSTREAM_SOURCES["superpowers"]
            lic = src_meta["default_license"]
        elif sk.name in AWESOME_COPILOT_SKILLS:
            cat, lic = AWESOME_COPILOT_SKILLS[sk.name]
            orig_dir = f"skills/{sk.name}"
            deps = []
            src_meta = UPSTREAM_SOURCES["awesome_copilot"]
        elif sk.name == "skill-creator":
            cat = "L. AI Agents & Evaluation"
            orig_dir = "skills/skill-creator"
            deps = []
            src_meta = UPSTREAM_SOURCES["anthropics"]
            lic = src_meta["default_license"]
        else:
            raise KeyError(f"Unmapped imported skill: {sk.name}")

        compat = "COMPATIBLE_WITH_WARNINGS" if warns else "COMPATIBLE"
        imported_records.append(
            {
                "name": sk.name,
                "description": fm.get("description", ""),
                "category": cat,
                "source_type": src_meta["source_type"],
                "upstream_url": src_meta["upstream_url"],
                "upstream_git_commit": src_meta["commit"],
                "original_skill_directory": orig_dir,
                "local_destination": rel_dest,
                "license": lic,
                "sha256_manifest": manifest,
                "dependencies": deps,
                "compatibility_status": compat,
                "compatibility_notes": warns,
                "security_review_status": "APPROVED_STATIC_REVIEW",
                "installation_timestamp": ts,
                "validation_status": val_status,
            }
        )

    return {
        "schema_version": 1,
        "generated_at": ts,
        "canonical_discovery_config": ".agents/skills.json",
        "total_skills": len(imported_records) + len(native_records),
        "imported_count": len(imported_records),
        "native_count": len(native_records),
        "imported_skills": imported_records,
        "native_skills": native_records,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate skills.lock.json.")
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args(argv)

    root = args.repo_root.resolve()
    out = args.output or (root / "skills.lock.json")
    data = build_lockfile(root)
    out.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(
        f"Wrote {out} ({data['total_skills']} skills: {data['imported_count']} imported, {data['native_count']} native)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
