"""Unit, property, and integration tests for M03.4 ProgramGraphProvider & rustworkx backend."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from axiomtrace.core.errors import IRValidationError
from axiomtrace.graphs.models import (
    EdgeCertainty,
    GraphEdge,
    GraphEdgeKind,
    GraphNodeKind,
    ProgramGraphDocument,
)
from axiomtrace.graphs.provider import ProgramGraphProvider
from axiomtrace.graphs.rustworkx_provider import RustworkxProgramGraphProvider
from axiomtrace.graphs.serialization import graph_from_json, graph_to_json
from axiomtrace.graphs.trailmark_adapter import probe_trailmark_adapter
from axiomtrace.graphs.validation import validate_program_graph
from axiomtrace.ir.nodes import IRDocument
from axiomtrace.pipeline import run_foundation_pipeline
from axiomtrace.symbols.call_resolver import CallResolutionResult, resolve_repository_calls
from axiomtrace.symbols.import_resolver import (
    ImportResolutionResult,
    extract_declared_dependencies,
    resolve_repository_imports,
)
from axiomtrace.symbols.models import RepositorySymbolTable
from axiomtrace.symbols.scope_builder import build_repository_symbol_table


def _build_artifacts(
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
    sym = build_repository_symbol_table(res.ir_document, source_by_file_id=src_by_id)
    imp = resolve_repository_imports(
        res.ir_document,
        sym,
        declared_dependencies=extract_declared_dependencies(tmp_path / "pyproject.toml"),
        source_by_file_id=src_by_id,
    )
    calls = resolve_repository_calls(res.ir_document, sym, imp)
    return res.ir_document, sym, imp, calls


@pytest.mark.unit
def test_rustworkx_provider_graph_nodes_edges_queries_and_roundtrip(tmp_path: Path) -> None:
    files = {
        "a.py": ("from b import step_b\ndef entry():\n    return step_b() + unknown_sym\n"),
        "b.py": ("def step_b():\n    return leaf()\ndef leaf():\n    return 1\n"),
    }
    ir_doc, sym, imp, calls = _build_artifacts(tmp_path, files)
    provider = RustworkxProgramGraphProvider()
    assert isinstance(provider, ProgramGraphProvider)

    graph = provider.build_graph(ir_doc, sym, imp, calls)
    assert validate_program_graph(graph) == []

    node_kinds = {n.kind for n in graph.nodes}
    assert {
        GraphNodeKind.MODULE,
        GraphNodeKind.SCOPE,
        GraphNodeKind.FUNCTION,
        GraphNodeKind.SYMBOL,
        GraphNodeKind.CALL_SITE,
        GraphNodeKind.UNRESOLVED_REFERENCE,
    }.issubset(node_kinds)

    edge_kinds = {e.kind for e in graph.edges}
    assert {
        GraphEdgeKind.CONTAINS,
        GraphEdgeKind.DECLARES,
        GraphEdgeKind.IMPORTS,
        GraphEdgeKind.REFERENCES,
        GraphEdgeKind.CALLS,
        GraphEdgeKind.UNRESOLVED_REFERENCE,
    }.issubset(edge_kinds)

    # Canonical JSON roundtrip and determinism
    j1 = graph_to_json(graph)
    j2 = graph_to_json(provider.build_graph(ir_doc, sym, imp, calls))
    assert j1 == j2
    assert graph_from_json(j1) == graph

    # Query API: entry -> step_b -> leaf (both via explicit call edges)
    entry_node = next(
        n for n in graph.nodes if n.kind == GraphNodeKind.FUNCTION and n.name == "entry"
    )
    leaf_node = next(
        n for n in graph.nodes if n.kind == GraphNodeKind.FUNCTION and n.name == "leaf"
    )

    fwd = provider.reachable_from(graph, entry_node.node_id, max_depth=8, max_nodes=100)
    assert leaf_node.node_id in fwd.visited_node_ids
    assert fwd.truncated is False

    # Bounded query stops safely and marks truncated=True
    tight = provider.reachable_from(graph, entry_node.node_id, max_depth=1, max_nodes=2)
    assert tight.truncated is True

    rev = provider.reverse_reachable_from(graph, leaf_node.node_id, max_depth=8, max_nodes=100)
    assert entry_node.node_id in rev.visited_node_ids


@pytest.mark.unit
def test_cyclic_call_graph_candidate_dynamic_and_validation_errors(tmp_path: Path) -> None:
    files = {
        "cycle.py": (
            "class A:\n"
            "    def m(self):\n"
            "        return 1\n"
            "class B:\n"
            "    def m(self):\n"
            "        return 2\n"
            "def ping(x):\n"
            "    return pong(x) if x else getattr(x, 'm')()\n"
            "def pong(x):\n"
            "    return ping(x) or x.m()\n"
        )
    }
    ir_doc, sym, imp, calls = _build_artifacts(tmp_path, files)
    provider = RustworkxProgramGraphProvider()
    graph = provider.build_graph(ir_doc, sym, imp, calls)
    assert validate_program_graph(graph) == []

    # Mutual recursion (`ping` <-> `pong`) traverses cleanly without infinite loop
    ping_node = next(
        n for n in graph.nodes if n.kind == GraphNodeKind.FUNCTION and n.name == "ping"
    )
    pong_node = next(
        n for n in graph.nodes if n.kind == GraphNodeKind.FUNCTION and n.name == "pong"
    )
    fwd = provider.reachable_from(graph, ping_node.node_id, max_depth=10, max_nodes=100)
    assert pong_node.node_id in fwd.visited_node_ids
    assert not fwd.truncated

    # Candidate (`x.m()`) and dynamic (`getattr(...)`) edges retain explicit certainty
    possible_edges = [e for e in graph.edges if e.kind == GraphEdgeKind.POSSIBLE_CALL]
    assert len(possible_edges) >= 2
    assert any(e.certainty == EdgeCertainty.CANDIDATE for e in possible_edges)
    assert any(e.certainty == EdgeCertainty.DYNAMIC for e in graph.edges)

    # Validation catches corrupted dangling endpoints & duplicates
    bad_edge = graph.edges[0].model_copy(update={"target_id": "missing_node_id"})
    bad_graph = ProgramGraphDocument(
        repo_id=graph.repo_id,
        snapshot_id=graph.snapshot_id,
        metadata=graph.metadata,
        nodes=(*graph.nodes, graph.nodes[0]),
        edges=(bad_edge, bad_edge),
    )
    errs = validate_program_graph(bad_graph)
    assert any("Duplicate node_id" in e for e in errs)
    assert any("Duplicate edge_id" in e for e in errs)
    assert any("missing target" in e for e in errs)

    with pytest.raises(IRValidationError):
        graph_from_json("{invalid json")


@pytest.mark.unit
def test_optional_trailmark_adapter_reports_deferred_when_not_installed() -> None:
    report = probe_trailmark_adapter()
    assert report.adapter_name == "trailmark"
    assert report.optional_extra == "trailmark>=0.10.0,<0.11"
    # In core test env without [trailmark] extra, cleanly reports unavailable without crashing
    if not report.available:
        assert report.deferred_reason

    with (
        patch("importlib.util.find_spec", return_value=object()),
        patch("importlib.metadata.version", return_value="0.10.0"),
    ):
        mocked_report = probe_trailmark_adapter()
        assert mocked_report.available is True
        assert mocked_report.installed_version == "0.10.0"


@pytest.mark.unit
def test_graph_neighbors_paths_external_proxies_and_certainty_validation(tmp_path: Path) -> None:
    files = {
        "ext.py": (
            "import json\n"
            "import missing_mod\n"
            "from helper import ping\n"
            "def route(data):\n"
            "    parsed = json.loads(data)\n"
            "    return ping(parsed)\n"
        ),
        "helper.py": "def ping(v):\n    return v\n",
    }
    ir_doc, sym, imp, calls = _build_artifacts(tmp_path, files)
    provider = RustworkxProgramGraphProvider()
    graph = provider.build_graph(ir_doc, sym, imp, calls)
    assert validate_program_graph(graph) == []

    route_node = next(
        n for n in graph.nodes if n.kind == GraphNodeKind.FUNCTION and n.name == "route"
    )
    ping_node = next(
        n for n in graph.nodes if n.kind == GraphNodeKind.FUNCTION and n.name == "ping"
    )

    callees = provider.callees_of(graph, route_node.node_id)
    assert any(n.kind == GraphNodeKind.CALL_SITE for n in callees)
    callers = provider.callers_of(graph, ping_node.node_id, edge_kinds=[GraphEdgeKind.CALLS])
    assert len(callers) == 1
    assert provider.callers_of(graph, "missing_id") == ()
    assert provider.callees_of(graph, "missing_id") == ()

    paths = provider.paths_between(graph, route_node.node_id, ping_node.node_id, max_depth=6)
    assert len(paths) == 1
    assert provider.paths_between(graph, "missing_id", ping_node.node_id) == ()
    assert provider.reachable_from(graph, "missing_id").visited_node_ids == ()

    # External proxy & edge certainty present
    assert graph.metadata.edge_certainty_counts.get(EdgeCertainty.EXTERNAL_DEPENDENCY.value, 0) >= 1

    # Depth=1 truncation triggers on outgoing neighbors
    dep1 = provider.reachable_from(graph, route_node.node_id, max_depth=1, max_nodes=100)
    assert dep1.truncated is True

    # Invalid certainty combinations flagged cleanly
    bad_possible = GraphEdge(
        edge_id="ge_bad_possible",
        kind=GraphEdgeKind.POSSIBLE_CALL,
        source_id=route_node.node_id,
        target_id=ping_node.node_id,
        certainty=EdgeCertainty.RESOLVED,
        rule="bad",
    )
    bad_unres = GraphEdge(
        edge_id="ge_bad_unres",
        kind=GraphEdgeKind.UNRESOLVED_REFERENCE,
        source_id=route_node.node_id,
        target_id=ping_node.node_id,
        certainty=EdgeCertainty.RESOLVED,
        rule="bad",
    )
    errs = validate_program_graph(
        graph.model_copy(update={"edges": (*graph.edges, bad_possible, bad_unres)})
    )
    assert any("POSSIBLE_CALL" in e for e in errs)
    assert any("UNRESOLVED_REFERENCE" in e for e in errs)
