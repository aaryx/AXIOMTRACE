"""Unit tests for Component 2: Deterministic Source Inventory."""

from __future__ import annotations

from pathlib import Path

import pytest

from axiomtrace.ingestion.repository import ingest_repository
from axiomtrace.inventory.exclusions import ExclusionPolicy
from axiomtrace.inventory.manifest import manifest_to_json
from axiomtrace.inventory.models import EncodingStatus, FileStatus, LineEndingStyle
from axiomtrace.inventory.scanner import build_source_inventory


@pytest.mark.unit
def test_inventory_classifies_python_exclusions_and_encodings(tmp_path: Path) -> None:
    repo = tmp_path / "inv_repo"
    (repo / "src").mkdir(parents=True)
    (repo / ".venv" / "lib").mkdir(parents=True)
    (repo / "__pycache__").mkdir(parents=True)
    (repo / "node_modules" / "pkg").mkdir(parents=True)

    (repo / "src" / "app.py").write_bytes(b"def ok():\n    return 1\n")
    (repo / "src" / "bom_crlf.py").write_bytes(b"\xef\xbb\xbfd = 1\r\ne = 2\r\n")
    (repo / "src" / "bad_utf8.py").write_bytes(b"\xff\xfe\xfd\x80")
    (repo / "src" / "nulls.py").write_bytes(b"x = 1\x00\n")
    (repo / "README.md").write_text("# Docs\n", encoding="utf-8")
    (repo / ".venv" / "lib" / "site.py").write_text("x = 1\n", encoding="utf-8")
    (repo / "__pycache__" / "app.cpython-312.pyc").write_bytes(b"\x00\x01")
    (repo / "node_modules" / "pkg" / "index.js").write_text(
        "module.exports={};\n", encoding="utf-8"
    )

    ing = ingest_repository(repo)
    inv = build_source_inventory(ing)

    by_path = {e.relative_path: e for e in inv.entries}
    assert by_path["src/app.py"].status == FileStatus.ELIGIBLE
    assert by_path["src/app.py"].detected_language == "python"
    assert by_path["src/app.py"].encoding_status == EncodingStatus.UTF8
    assert by_path["src/app.py"].line_ending == LineEndingStyle.LF

    assert by_path["src/bom_crlf.py"].status == FileStatus.ELIGIBLE
    assert by_path["src/bom_crlf.py"].encoding_status == EncodingStatus.UTF8_BOM
    assert by_path["src/bom_crlf.py"].line_ending == LineEndingStyle.CRLF

    assert by_path["src/bad_utf8.py"].status == FileStatus.ELIGIBLE
    assert by_path["src/bad_utf8.py"].encoding_status == EncodingStatus.UNSUPPORTED_ENCODING

    assert by_path["src/nulls.py"].encoding_status == EncodingStatus.BINARY_OR_NULL_BYTES

    assert by_path["README.md"].status == FileStatus.UNSUPPORTED_LANGUAGE
    assert by_path[".venv/lib/site.py"].status == FileStatus.EXCLUDED_BY_POLICY
    assert by_path[".venv/lib/site.py"].exclusion_reason is not None
    assert by_path["__pycache__/app.cpython-312.pyc"].status == FileStatus.EXCLUDED_BY_POLICY
    assert by_path["node_modules/pkg/index.js"].status == FileStatus.EXCLUDED_BY_POLICY

    # Manifest deterministic JSON export
    j1 = manifest_to_json(inv)
    j2 = manifest_to_json(build_source_inventory(ingest_repository(repo)))
    assert j1 == j2
    assert str(repo) not in j1  # Must not leak machine-specific absolute root path inside file IDs


@pytest.mark.unit
def test_inventory_deterministic_file_ids_across_directory_locations(tmp_path: Path) -> None:
    r1 = tmp_path / "copy1" / "proj"
    r2 = tmp_path / "copy2" / "proj"
    r1.mkdir(parents=True)
    r2.mkdir(parents=True)
    (r1 / "main.py").write_text("x = 1\n", encoding="utf-8")
    (r2 / "main.py").write_text("x = 1\n", encoding="utf-8")

    inv1 = build_source_inventory(ingest_repository(r1), ExclusionPolicy())
    inv2 = build_source_inventory(ingest_repository(r2), ExclusionPolicy())
    assert inv1.entries[0].file_id == inv2.entries[0].file_id
    assert inv1.snapshot_id == inv2.snapshot_id
