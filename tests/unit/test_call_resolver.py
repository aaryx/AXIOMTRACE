"""Unit and cross-file tests for M03.3 conservative call-target resolution."""

from __future__ import annotations

from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from axiomtrace.core.limits import ResourceLimits
from axiomtrace.ir.nodes import IRDocument, IRNodeKind
from axiomtrace.ir.normalization import normalize_parse_result
from axiomtrace.parsing.python_parser import PythonTreeSitterParser
from axiomtrace.pipeline import run_foundation_pipeline
from axiomtrace.symbols.call_resolver import (
    CallResolutionResult,
    CallTargetStatus,
    resolve_repository_calls,
)
from axiomtrace.symbols.import_resolver import (
    ImportResolutionResult,
    extract_declared_dependencies,
    resolve_repository_imports,
)
from axiomtrace.symbols.models import RepositorySymbolTable
from axiomtrace.symbols.scope_builder import build_repository_symbol_table


def _resolve_repo(
    tmp_path: Path, files: dict[str, str]
) -> tuple[IRDocument, RepositorySymbolTable, ImportResolutionResult, CallResolutionResult]:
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
    imp_res = resolve_repository_imports(
        res.ir_document, sym_table, declared_dependencies=declared, source_by_file_id=src_by_id
    )
    call_res = resolve_repository_calls(
        res.ir_document,
        sym_table,
        imp_res,
        source_by_file_id=src_by_id,
    )
    return res.ir_document, sym_table, imp_res, call_res


@pytest.mark.unit
def test_direct_aliased_module_self_and_typed_method_calls(tmp_path: Path) -> None:
    files = {
        "pyproject.toml": '[project]\nname = "shop"\ndependencies = ["fastapi"]\n',
        "payments.py": (
            "class PaymentGateway:\n"
            "    def charge(self, amount: int) -> bool:\n"
            "        return self._audit(amount)\n"
            "    def _audit(self, amount: int) -> bool:\n"
            "        return amount > 0\n"
            "def validate_token(tok: str) -> bool:\n"
            "    return len(tok) > 0\n"
        ),
        "checkout.py": (
            "import json\n"
            "from fastapi import HTTPException\n"
            "import payments as pay_mod\n"
            "from payments import PaymentGateway, validate_token as check_tok\n"
            "def run_checkout(gw: PaymentGateway, raw: str) -> bool:\n"
            "    data = json.loads(raw)\n"
            "    def inner_step():\n"
            "        return pay_mod.validate_token('abc')\n"
            "    local_gw = PaymentGateway()\n"
            "    if not check_tok('xyz'):\n"
            "        raise HTTPException(400)\n"
            "    return inner_step() and gw.charge(10) and local_gw.charge(data['x'])\n"
        ),
    }
    ir_doc, _sym, _imp, call_res = _resolve_repo(tmp_path, files)

    total_ir_calls = sum(1 for m in ir_doc.modules for n in m.nodes if n.kind == IRNodeKind.CALL)
    assert call_res.total_call_sites == total_ir_calls
    assert len(call_res.calls) == total_ir_calls

    by_callee = {(c.caller_module, c.raw_callee): c for c in call_res.calls}

    assert by_callee[("payments", "self._audit")].status == CallTargetStatus.RESOLVED
    assert by_callee[("payments", "self._audit")].target is not None
    assert (
        by_callee[("payments", "self._audit")].target.qualified_name
        == "payments.PaymentGateway._audit"
    )

    assert by_callee[("payments", "len")].status == CallTargetStatus.EXTERNAL
    assert by_callee[("checkout", "json.loads")].status == CallTargetStatus.EXTERNAL
    assert by_callee[("checkout", "HTTPException")].status == CallTargetStatus.EXTERNAL

    check_tok = by_callee[("checkout", "check_tok")]
    assert check_tok.status == CallTargetStatus.RESOLVED
    assert check_tok.target is not None
    assert check_tok.target.qualified_name == "payments.validate_token"

    pay_mod_fn = by_callee[("checkout", "pay_mod.validate_token")]
    assert pay_mod_fn.status == CallTargetStatus.RESOLVED
    assert pay_mod_fn.target is not None
    assert pay_mod_fn.target.qualified_name == "payments.validate_token"

    assert by_callee[("checkout", "inner_step")].status == CallTargetStatus.RESOLVED
    assert by_callee[("checkout", "PaymentGateway")].status == CallTargetStatus.RESOLVED
    gw_charge = by_callee[("checkout", "gw.charge")]
    assert gw_charge.status == CallTargetStatus.RESOLVED
    assert gw_charge.target is not None
    assert gw_charge.target.qualified_name == "payments.PaymentGateway.charge"
    assert by_callee[("checkout", "local_gw.charge")].status == CallTargetStatus.RESOLVED


@pytest.mark.unit
def test_ambiguous_inheritance_dynamic_dispatch_and_unverified_external_uncertainty(
    tmp_path: Path,
) -> None:
    files = {
        "handlers.py": (
            "class BaseHandler:\n"
            "    def execute(self):\n"
            "        return self.process()\n"
            "    def process(self):\n"
            "        return 1\n"
            "class StripeHandler(BaseHandler):\n"
            "    def process(self):\n"
            "        return 2\n"
            "class PaypalHandler:\n"
            "    def process(self):\n"
            "        return 3\n"
        ),
        "app.py": (
            "import thirdparty_unverified\n"
            "from handlers import StripeHandler, PaypalHandler\n"
            "def invoke(unknown_obj, cb, table, key):\n"
            "    a = unknown_obj.process()\n"
            "    b = cb(1)\n"
            "    c = getattr(unknown_obj, 'process')()\n"
            "    d = table[key]()\n"
            "    e = missing_fn()\n"
            "    f = thirdparty_unverified.ping()\n"
            "    return (a, b, c, d, e, f)\n"
        ),
    }
    _ir, _sym, _imp, call_res = _resolve_repo(tmp_path, files)
    by_callee = {(c.caller_module, c.raw_callee): c for c in call_res.calls}

    # BaseHandler.self.process() has Subclass override -> MULTIPLE_CANDIDATES (BaseHandler + StripeHandler)
    base_self = by_callee[("handlers", "self.process")]
    assert base_self.status == CallTargetStatus.MULTIPLE_CANDIDATES
    assert len(base_self.candidates) >= 2

    # Untyped receiver with multiple repo `process` methods -> MULTIPLE_CANDIDATES, never RESOLVED
    unk = by_callee[("app", "unknown_obj.process")]
    assert unk.status == CallTargetStatus.MULTIPLE_CANDIDATES
    assert len(unk.candidates) >= 3

    # Higher-order parameter callback -> UNSUPPORTED (dynamic)
    cb_call = by_callee[("app", "cb")]
    assert cb_call.status == CallTargetStatus.UNSUPPORTED
    assert cb_call.is_dynamic is True

    # Computed / getattr / subscript calls -> UNSUPPORTED (dynamic)
    dyn_sub = by_callee[("app", "table[key]")]
    assert dyn_sub.status == CallTargetStatus.UNSUPPORTED
    assert dyn_sub.is_dynamic is True

    # Direct missing function & unverified third-party package -> UNRESOLVED
    assert by_callee[("app", "missing_fn")].status == CallTargetStatus.UNRESOLVED
    assert by_callee[("app", "thirdparty_unverified.ping")].status == CallTargetStatus.UNRESOLVED


@pytest.mark.unit
def test_reexport_attr_constructor_chained_and_single_untyped_candidate(tmp_path: Path) -> None:
    files = {
        "core.py": (
            "def leaf_fn():\n"
            "    return 1\n"
            "class AuditBase:\n"
            "    def write_log(self):\n"
            "        return 2\n"
            "    def unique_method(self):\n"
            "        return 3\n"
        ),
        "facade.py": "from core import leaf_fn\nimport json\n",
        "sub.py": (
            "from core import AuditBase\n"
            "class ChildBase(AuditBase):\n"
            "    def call_parent(self):\n"
            "        return self.write_log()\n"
            "class OverrideBase(AuditBase):\n"
            "    def write_log(self):\n"
            "        return 9\n"
        ),
        "driver.py": (
            "import facade\n"
            "from core import AuditBase\n"
            "from sub import ChildBase\n"
            "def run_edges(typed_base: AuditBase, unknown_p, ok_flag: bool):\n"
            "    a = facade.leaf_fn()\n"
            "    b = facade.json.loads('{}')\n"
            "    c = facade.does_not_exist()\n"
            "    d = ChildBase().call_parent()\n"
            "    e = typed_base.write_log()\n"
            "    f = unknown_p.unique_method()\n"
            "    x = AuditBase()\n"
            "    if ok_flag:\n"
            "        x = ChildBase()\n"
            "    g = x.write_log()\n"
            "    return (a, b, c, d, e, f, g)\n"
        ),
    }
    _ir, _sym, _imp, call_res = _resolve_repo(tmp_path, files)
    by_callee = {(c.caller_module, c.raw_callee): c for c in call_res.calls}

    # Inherited base method on subclass without overriding it
    assert by_callee[("sub", "self.write_log")].status == CallTargetStatus.RESOLVED
    assert by_callee[("driver", "ChildBase().call_parent")].status == CallTargetStatus.RESOLVED
    assert by_callee[("driver", "facade.leaf_fn")].status == CallTargetStatus.RESOLVED
    assert by_callee[("driver", "facade.does_not_exist")].status == CallTargetStatus.UNRESOLVED

    # Typed receiver with subclass override -> MULTIPLE_CANDIDATES
    assert (
        by_callee[("driver", "typed_base.write_log")].status == CallTargetStatus.MULTIPLE_CANDIDATES
    )

    # Single repo method on untyped receiver must NOT be guessed as RESOLVED
    unk_single = by_callee[("driver", "unknown_p.unique_method")]
    assert unk_single.status == CallTargetStatus.UNRESOLVED
    assert len(unk_single.candidates) == 1

    # Conflicting variable reassignments clear unambiguous type -> MULTIPLE_CANDIDATES (never single guess)
    assert by_callee[("driver", "x.write_log")].status == CallTargetStatus.MULTIPLE_CANDIDATES


@given(n_calls=st.integers(min_value=1, max_value=5))
@settings(max_examples=15, deadline=None)
def test_property_call_sites_preserved_and_resolved_has_target(n_calls: int) -> None:
    lines = ["def helper():\n    return 1\ndef runner():\n"]
    for _ in range(n_calls):
        lines.append("    helper()\n")
    src = "".join(lines).encode("utf-8")

    pr = PythonTreeSitterParser().parse_bytes("f_prop", "app/calls.py", src, ResourceLimits())
    ir_mod = normalize_parse_result(pr, ResourceLimits())
    doc = IRDocument(
        repo_id="r",
        snapshot_id="s",
        manifest_snapshot_id="s",
        modules=(ir_mod,),
        completeness="COMPLETE",
    )
    sym = build_repository_symbol_table(doc, source_by_file_id={ir_mod.file_id: src})
    imp = resolve_repository_imports(doc, sym, source_by_file_id={ir_mod.file_id: src})
    calls = resolve_repository_calls(doc, sym, imp)

    assert calls.total_call_sites == n_calls
    assert len(calls.calls) == n_calls
    for rec in calls.calls:
        assert rec.status == CallTargetStatus.RESOLVED
        assert rec.target is not None


@pytest.mark.unit
def test_external_param_annotation_external_reexport_and_ambiguous_import_calls(
    tmp_path: Path,
) -> None:
    files = {
        "pyproject.toml": '[project]\nname = "edges"\ndependencies = ["fastapi"]\n',
        "ext_reexp.py": "from fastapi import APIRouter\nfrom json import loads as json_loads\n",
        "dup.py": "def hit():\n    return 1\n",
        "src/dup.py": "def hit():\n    return 2\n",
        "caller.py": (
            "from fastapi import APIRouter\n"
            "import ext_reexp\n"
            "import dup\n"
            "from dup import hit\n"
            "from ext_reexp import *\n"
            "def use_ext(r: APIRouter):\n"
            "    r.get('/health')\n"
            "    ext_reexp.json_loads('{}')\n"
            "    dup.hit()\n"
            "    hit()\n"
        ),
    }
    _ir, _sym, _imp, call_res = _resolve_repo(tmp_path, files)
    by_callee = {(c.caller_module, c.raw_callee): c for c in call_res.calls}

    assert by_callee[("caller", "r.get")].status == CallTargetStatus.EXTERNAL
    assert by_callee[("caller", "ext_reexp.json_loads")].status == CallTargetStatus.EXTERNAL
    assert by_callee[("caller", "dup.hit")].status == CallTargetStatus.MULTIPLE_CANDIDATES
    assert by_callee[("caller", "hit")].status == CallTargetStatus.MULTIPLE_CANDIDATES


@pytest.mark.unit
def test_multilevel_inheritance_annotated_local_noncallable_and_missing_imports(
    tmp_path: Path,
) -> None:
    files = {
        "pyproject.toml": '[project]\nname = "edges2"\ndependencies = ["fastapi"]\n',
        "defs.py": (
            "CONST_NUM = 123\n"
            "class GrandBase:\n"
            "    def root_op(self):\n"
            "        return self.missing_self_method()\n"
            "class MidBase(GrandBase):\n"
            "    pass\n"
            "class LeafSvc(MidBase):\n"
            "    def leaf_op(self):\n"
            "        return self.root_op()\n"
            "def make_svc():\n"
            "    return LeafSvc()\n"
        ),
        "use.py": (
            "from defs import CONST_NUM, LeafSvc as AliasedLeaf, make_svc\n"
            "from missing_pkg import ghost_call\n"
            "from unverified import ExtClass\n"
            "def runner(unverified_p: ExtClass):\n"
            "    svc: AliasedLeaf = make_svc()\n"
            "    a = svc.root_op()\n"
            "    b = AliasedLeaf().leaf_op()\n"
            "    c = CONST_NUM()\n"
            "    d = ghost_call()\n"
            "    e = unverified_p.unknown_op()\n"
            "    svc = make_svc()\n"
            "    f = svc.root_op()\n"
            "    return (a, b, c, d, e, f)\n"
        ),
    }
    _ir, _sym, _imp, call_res = _resolve_repo(tmp_path, files)
    by_callee = {(c.caller_module, c.raw_callee): c for c in call_res.calls}

    assert by_callee[("defs", "self.missing_self_method")].status == CallTargetStatus.UNRESOLVED
    assert by_callee[("defs", "self.root_op")].status == CallTargetStatus.RESOLVED
    assert by_callee[("use", "AliasedLeaf")].status == CallTargetStatus.RESOLVED
    assert by_callee[("use", "AliasedLeaf().leaf_op")].status == CallTargetStatus.RESOLVED
    assert by_callee[("use", "CONST_NUM")].status == CallTargetStatus.UNRESOLVED
    assert by_callee[("use", "ghost_call")].status == CallTargetStatus.UNRESOLVED
    assert by_callee[("use", "unverified_p.unknown_op")].status == CallTargetStatus.UNRESOLVED
