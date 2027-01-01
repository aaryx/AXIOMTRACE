"""Unit and integration tests for M03.2 static cross-file import resolution."""

from __future__ import annotations

from pathlib import Path

import pytest

from axiomtrace.ir.nodes import IRDocument
from axiomtrace.pipeline import run_foundation_pipeline
from axiomtrace.symbols.import_resolver import (
    ImportResolutionStatus,
    extract_declared_dependencies,
    resolve_repository_imports,
)
from axiomtrace.symbols.models import RepositorySymbolTable
from axiomtrace.symbols.scope_builder import build_repository_symbol_table


def _analyze_temp_repo(
    tmp_path: Path, files: dict[str, str]
) -> tuple[IRDocument, RepositorySymbolTable, frozenset[str]]:
    for rel, content in files.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
    res = run_foundation_pipeline(tmp_path)
    src_by_id = {
        e.file_id: (tmp_path / e.relative_path).read_bytes()
        for e in res.manifest.entries
        if (tmp_path / e.relative_path).is_file()
    }
    sym_table = build_repository_symbol_table(res.ir_document, source_by_file_id=src_by_id)
    declared = extract_declared_dependencies(tmp_path / "pyproject.toml")
    return res.ir_document, sym_table, declared


@pytest.mark.unit
def test_absolute_relative_alias_package_init_and_reexport_resolution(tmp_path: Path) -> None:
    files = {
        "pkg/__init__.py": "from .sub.core import Helper as PublicHelper\n",
        "pkg/sub/__init__.py": "",
        "pkg/sub/core.py": "class Helper:\n    def ping(self):\n        return 1\n",
        "pkg/sub/caller.py": (
            "from .core import Helper as LocalHelper\n"
            "from .. import PublicHelper\n"
            "import pkg.sub.core as core_mod\n"
        ),
    }
    ir_doc, sym_table, declared = _analyze_temp_repo(tmp_path, files)
    imp_res = resolve_repository_imports(ir_doc, sym_table, declared_dependencies=declared)

    by_stmt = {(b.source_module, b.local_name): b for b in imp_res.bindings}

    local_helper = by_stmt[("pkg.sub.caller", "LocalHelper")]
    assert local_helper.status == ImportResolutionStatus.RESOLVED_INTERNAL
    assert local_helper.target_module == "pkg.sub.core"
    assert local_helper.target_symbol_name == "Helper"
    assert local_helper.target_symbol_id is not None

    pub_helper = by_stmt[("pkg.sub.caller", "PublicHelper")]
    assert pub_helper.status == ImportResolutionStatus.RESOLVED_INTERNAL
    assert pub_helper.target_module == "pkg.sub.core"
    assert pub_helper.target_symbol_id == local_helper.target_symbol_id
    assert len(pub_helper.reexport_chain) >= 1

    core_mod = by_stmt[("pkg.sub.caller", "core_mod")]
    assert core_mod.status == ImportResolutionStatus.RESOLVED_INTERNAL
    assert core_mod.target_module == "pkg.sub.core"


@pytest.mark.unit
def test_same_named_modules_namespace_packages_and_stdlib_vs_unverified_external(
    tmp_path: Path,
) -> None:
    files = {
        "pyproject.toml": '[project]\nname = "demo"\ndependencies = ["fastapi>=0.110"]\n',
        "svc_a/__init__.py": "",
        "svc_a/utils.py": "def calc():\n    return 'a'\n",
        "svc_b/__init__.py": "",
        "svc_b/utils.py": "def calc():\n    return 'b'\n",
        "ns_only/plugin.py": "VALUE = 42\n",
        "consumer.py": (
            "import json\n"
            "from fastapi import FastAPI\n"
            "import pytest\n"  # Installed in host env, NOT declared in repo pyproject.toml!
            "from svc_a import utils as utils_a\n"
            "from svc_b.utils import calc as calc_b\n"
            "from ns_only import plugin\n"
            "import nonexistent_internal_pkg\n"
        ),
    }
    ir_doc, sym_table, declared = _analyze_temp_repo(tmp_path, files)
    assert "fastapi" in declared
    assert "pytest" not in declared

    imp_res = resolve_repository_imports(ir_doc, sym_table, declared_dependencies=declared)
    by_name = {b.local_name: b for b in imp_res.bindings}

    assert by_name["json"].status == ImportResolutionStatus.RESOLVED_EXTERNAL
    assert by_name["FastAPI"].status == ImportResolutionStatus.RESOLVED_EXTERNAL
    # Crucial anti-assumption gate: host-installed `pytest` is NOT marked resolved without manifest
    assert by_name["pytest"].status == ImportResolutionStatus.UNRESOLVED
    assert by_name["nonexistent_internal_pkg"].status == ImportResolutionStatus.UNRESOLVED

    assert by_name["utils_a"].status == ImportResolutionStatus.RESOLVED_INTERNAL
    assert by_name["utils_a"].target_module == "svc_a.utils"
    assert by_name["calc_b"].status == ImportResolutionStatus.RESOLVED_INTERNAL
    assert by_name["calc_b"].target_module == "svc_b.utils"
    assert by_name["plugin"].status == ImportResolutionStatus.RESOLVED_INTERNAL
    assert by_name["plugin"].target_module == "ns_only.plugin"


@pytest.mark.unit
def test_circular_imports_wildcard_dynamic_and_relative_escape(tmp_path: Path) -> None:
    files = {
        "a.py": "from b import fn_b\ndef fn_a():\n    return 1\n",
        "b.py": "from a import fn_a\ndef fn_b():\n    return 2\n",
        "cyc_reexp/__init__.py": "from .x import Sym\n",
        "cyc_reexp/x.py": "from .y import Sym\n",
        "cyc_reexp/y.py": "from .x import Sym\n",
        "edge.py": (
            "from a import *\n"
            "from ...too_far import x\n"
            "import importlib\n"
            "mod = importlib.import_module('secret_plugin')\n"
            "dyn = __import__('other')\n"
        ),
    }
    ir_doc, sym_table, _ = _analyze_temp_repo(tmp_path, files)
    # Marker check: target code never executed
    imp_res = resolve_repository_imports(ir_doc, sym_table, max_reexport_hops=4)

    assert len(imp_res.import_cycles) >= 1
    by_mod_name = {(b.source_module, b.local_name): b for b in imp_res.bindings}
    assert by_mod_name[("a", "fn_b")].status == ImportResolutionStatus.RESOLVED_INTERNAL
    assert by_mod_name[("b", "fn_a")].status == ImportResolutionStatus.RESOLVED_INTERNAL

    edge_bindings = [b for b in imp_res.bindings if b.source_module == "edge"]
    statuses = {b.status for b in edge_bindings}
    assert ImportResolutionStatus.UNSUPPORTED in statuses  # wildcard import
    assert ImportResolutionStatus.UNRESOLVED in statuses  # ...too_far escape
    assert ImportResolutionStatus.DYNAMIC in statuses  # importlib.import_module / __import__

    cyc_binding = by_mod_name[("cyc_reexp", "Sym")]
    assert cyc_binding.status in {
        ImportResolutionStatus.AMBIGUOUS,
        ImportResolutionStatus.UNRESOLVED,
    }


@pytest.mark.unit
def test_src_layout_ambiguous_modules_hop_limit_and_missing_symbol(tmp_path: Path) -> None:
    files = {
        "dup.py": "def fn():\n    return 1\n",
        "src/dup.py": "def fn():\n    return 2\n",
        "src/core_only.py": "def run():\n    return 3\n",
        "chain_a.py": "from chain_b import item\n",
        "chain_b.py": "from chain_c import item\n",
        "chain_c.py": "from chain_d import item\n",
        "chain_d.py": "item = 99\n",
        "main.py": (
            "from core_only import run\n"
            "from core_only import missing_sym\n"
            "from dup import fn\n"
            "from chain_a import item\n"
        ),
    }
    ir_doc, sym_table, declared = _analyze_temp_repo(tmp_path, files)
    res_tight = resolve_repository_imports(
        ir_doc, sym_table, declared_dependencies=declared, max_reexport_hops=1
    )
    by_local = {(b.source_module, b.local_name): b for b in res_tight.bindings}
    assert by_local[("main", "run")].status == ImportResolutionStatus.RESOLVED_INTERNAL
    assert by_local[("main", "missing_sym")].status == ImportResolutionStatus.UNRESOLVED
    assert by_local[("main", "fn")].status == ImportResolutionStatus.AMBIGUOUS
    assert by_local[("main", "item")].status == ImportResolutionStatus.UNRESOLVED
    assert by_local[("main", "item")].resolution_reason == "reexport_hop_limit_exceeded"
