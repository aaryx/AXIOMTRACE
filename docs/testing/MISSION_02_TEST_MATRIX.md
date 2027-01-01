# Mission 02 Test Matrix

| Suite | File | Scope Covered | Observed Status |
| :--- | :--- | :--- | :--- |
| **Core & Limits (Unit)** | `tests/unit/test_core_and_limits.py` | `ResourceLimits`, deterministic IDs, `Diagnostic` | **3 passed** |
| **Ingestion (Unit)** | `tests/unit/test_ingestion.py` | Root validation, `.git/HEAD` safe read, depth/count caps, stable order | **4 passed** |
| **Inventory (Unit)** | `tests/unit/test_inventory.py` | Exclusions, BOM/CRLF/binary/encoding, deterministic IDs | **2 passed** |
| **Parsing (Unit)** | `tests/unit/test_parsing.py` | Registry, valid Python constructs, partial/error parses, limits | **4 passed** |
| **IR & Coverage (Unit)** | `tests/unit/test_ir_and_coverage.py` | `SourceSpan`, CST->IR lowering, unsupported preservation, JSON roundtrip, Tier 1–2 | **4 passed** |
| **Edge Cases (Unit)** | `tests/unit/test_coverage_and_edge_cases.py` | Detached HEAD, byte/deadline caps, unreadable dirs, IR corruption | **5 passed** |
| **Property-Based (PBT)** | `tests/property/test_foundation_properties.py` | Path safety, span order, IR roundtrip, order invariance, coverage consistency, raw bytes | **6 passed** |
| **Security (Adversarial)** | `tests/security/test_ingestion_security.py`, `test_parser_and_ir_security.py` | Traversal, UNC, ADS, reserved names, Windows junction, inode loop, nesting, tampered hashes, inert injection, zero target exec | **22 passed, 1 skipped** (`os.symlink` privilege on Windows) |
| **Integration (E2E)** | `tests/integration/test_foundation_pipeline.py` | `valid_commerce_app` & `mixed_quality_repo` end-to-end | **2 passed** |
| **Skills Infra** | `tests/skills/test_skills_infra.py` | Skill schema, hashes, symlinks/junctions, atomic sync | **12 passed** |
| **Total** | `pytest --cov=src/axiomtrace --cov-branch` | **65 collected** | **64 passed, 1 skipped; 92% branch coverage** |
