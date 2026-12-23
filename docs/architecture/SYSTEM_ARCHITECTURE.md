# AXIOMTRACE System Architecture

AXIOMTRACE is structured as a **local-first, deterministic-first verification pipeline** with strict separation between deterministic program analysis/SMT solving and optional, quarantined LLM reasoning.

## 1. Architectural Principles

1. **Deterministic Core Invariant:** Stages 1–14, 16–18 operate completely offline with zero LLM API keys.
2. **Untrusted Input Boundary:** Analyzed repositories and untrusted YAML/specs are read-only passive data; target code is never imported or executed during static/symbolic stages.
3. **Provider-Independent Graph Abstraction:** Core CFG/DFG/PDG, workflow, and coverage engines target AXIOMTRACE's typed graph interfaces, allowing `Tree-sitter` native lowering and optional `Trailmark` adapters without vendor lock-in.
4. **Quarantined AI Layer:** Optional LLM components inspect only minimal graph-guided slices and emit `AI_HYPOTHESIS` records that MUST pass deterministic/9-field provenance verification before entering findings.

## 2. System Context Diagram

```mermaid
flowchart LR
    User["Engineer / CI Pipeline"] --> CLI["AXIOMTRACE CLI & API"]
    TargetRepo["Target Repository (Read-Only Untrusted Input)"] --> Ingest["1. Repository Ingestion (Path/Symlink Guard)"]
    InvSpec["Invariant Spec (YAML + JSON Schema)"] --> InvParser["8. Invariant Spec Validator"]
    CLI --> Core["AXIOMTRACE Deterministic Core"]
    Ingest --> Core
    InvParser --> Core
    Core --> OptionalAdapter["Optional Adapters (Trailmark / Semgrep / CodeQL)"]
    Core --> OptionalLLM["15. Optional LLM Reasoning (Bounded Slices Only)"]
    OptionalLLM -->|"AI_HYPOTHESIS (Quarantined)"| EvidenceGate["13. Evidence & Verification Gate"]
    Core --> EvidenceGate
    EvidenceGate --> Outputs["17. Reports (SARIF 2.1.0, JSON Ledger, 10-Metric Coverage)"]
```

## 3. Component Architecture Diagram

```mermaid
flowchart TD
    subgraph Ingestion_and_IR["Layer 1: Safe Ingestion & IR"]
        C1["1. Repository Ingestion"] --> C2["2. Source Inventory"]
        C2 --> C3["3. Parser Adapters (Tree-sitter)"]
        C3 --> C4["4. Normalized AST IR"]
    end

    subgraph Program_Graphs["Layer 2: Cross-File Graphs"]
        C4 --> C5["5. Symbol Resolution"]
        C5 --> C6["6. Program Graph Providers (IR/CFG/DFG/PDG + Optional Trailmark)"]
        C6 --> C7["7. Business Workflow Modeling"]
    end

    subgraph Specification_and_Scheduling["Layer 3: Invariants & Anti-Satisficing"]
        C8["8. Invariant Specification"] --> C9["9. Verification Obligation Generator"]
        C7 --> C9
        C9 --> C14["14. Anti-Satisficing Audit Scheduler & Ledger"]
        C16["16. Incremental PR Blast-Radius Analyzer"] --> C14
    end

    subgraph Verification_and_Coverage["Layer 4: Verification & Accounting"]
        C14 --> C11["11. Bounded Symbolic & Z3 SMT Verifier"]
        C11 --> C12["12. Counterexample Generator"]
        C14 --> C15["15. Optional LLM Slice Reasoner"]
        C11 --> C13["13. Evidence Provenance Manager"]
        C12 --> C13
        C15 -->|"Quarantined AI_HYPOTHESIS"| C13
        C14 --> C10["10. 10-Metric Semantic Coverage Engine"]
        C13 --> C10
    end

    C10 --> C17["17. Reporting (SARIF / JSON / Markdown)"]
    C13 --> C17
    C17 --> C18["18. CLI & CI Integration"]
```
