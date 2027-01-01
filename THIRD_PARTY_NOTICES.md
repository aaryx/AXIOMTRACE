# Third-Party Notices

Original AXIOMTRACE source code and documentation are licensed under the **Apache License 2.0** (see [`LICENSE`](LICENSE)).

## 1. Project-Scoped Agent Skills (`skills/`)
Imported agent skills retain their original upstream licenses and attributions (never relicensed):
- **Trail of Bits (`trailofbits/skills`, commit `c8b882174a4a67ef0ff56ea9eb1f02fd62e764e5`):** `CC-BY-SA-4.0` (45 skills; unreviewed `hooks/` excluded)
- **Obra Superpowers (`obra/superpowers`, commit `522986dabe61efd8bee711a6ffe30df679cf6195`):** `MIT` (13 skills)
- **GitHub Awesome Copilot (`github/awesome-copilot`, commit `72b50b3a8e3730d0d4f715cb8202740894414f74`):** `MIT` (16 skills) and `Apache-2.0` (`quality-playbook/LICENSE.txt`)
- **Anthropic Official Skills (`anthropics/skills`, commit `719bc4d770751e89b8937629f83a2f87bcdef070`):** `Apache-2.0` (`skill-creator/LICENSE.txt`)

Full per-skill attribution, SHA-256 manifests, and commit SHAs are maintained in [`skills/THIRD_PARTY_NOTICES.md`](skills/THIRD_PARTY_NOTICES.md) and [`skills.lock.json`](skills.lock.json).

## 2. Core Runtime & Development Dependencies (`uv.lock`)
- `tree-sitter`, `tree-sitter-python`, `z3-solver`, `pydantic`, `typer`, `rich`, `pyyaml`, `pytest`, `pytest-cov`, `ruff`, `mypy`: `MIT`
- `rustworkx`, `bandit`, `pip-audit`: `Apache-2.0`
- `hypothesis`: `MPL-2.0`
