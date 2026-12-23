# AXIOMTRACE Data, Control, and Trust Flows

## 1. Verification Data Flow

```mermaid
flowchart LR
    Src["Python Source Files"] -->|"Read-only UTF-8"| CST["Tree-sitter CST + ParseDiagnostics"]
    CST -->|"Span-preserving lowering"| IR["Normalized AST IR + UnsupportedNodes"]
    IR --> Sym["Cross-File SymbolTable"]
    Sym --> Graph["CFG / DFG / PDG + Typed CallEdges"]
    Graph --> Wf["Business Workflow & State Machine Model"]
    Spec["YAML Invariant Spec"] --> Gen["Obligation Generator"]
    Wf --> Gen
    Gen --> Ledger["Persistent Audit Obligation Ledger"]
    Ledger -->|"Minimal PDG Slice"| Z3["Bounded Z3 SMT Verifier"]
    Z3 -->|"SAT"| Witness["Counterexample Witness"]
    Z3 -->|"UNSAT / BOUNDED / UNKNOWN"| Verdict["7-State Result"]
    Witness --> Evidence["9-Field Evidence Gate"]
    Verdict --> Evidence
    Ledger --> Cov["10-Metric Semantic Coverage"]
    Evidence --> Report["SARIF 2.1.0 + Audit Report"]
    Cov --> Report
```

## 2. Audit Obligation Lifecycle

```mermaid
stateDiagram-v2
    [*] --> PENDING : Registered upfront by Obligation Generator
    PENDING --> IN_PROGRESS : Dispatched by Anti-Satisficing Scheduler
    IN_PROGRESS --> PROVEN : Exhaustive UNSAT within declared model
    IN_PROGRESS --> COUNTEREXAMPLE_FOUND : Validated SAT witness
    IN_PROGRESS --> NOT_VIOLATED_WITHIN_BOUND : Bounded UNSAT up to depth k
    IN_PROGRESS --> UNKNOWN : Solver timeout or incomplete theory
    IN_PROGRESS --> UNSUPPORTED : Unsupported Python construct or unresolved dynamic edge
    IN_PROGRESS --> ERROR : Internal verifier/adapter fault
    PENDING --> NOT_EVALUATED : Global budget/time exhausted (Audit = INCOMPLETE)
    IN_PROGRESS --> NOT_EVALUATED : Interrupted / timed out before verdict
```

## 3. Evidence Flow (Deterministic vs. Optional AI)

```mermaid
flowchart TD
    Det["Deterministic Path (AST/PDG/Z3/Test)"] -->|"9-Field Check + Witness Validation"| Conf["CONFIRMED_FINDING"]
    OptAI["Optional LLM Slice Analysis"] -->|"Always Quarantined"| Hyp["AI_HYPOTHESIS"]
    Hyp -->|"Deterministic Gate (Symbol + Span + Path + Z3/FP-Check)"| Gate{"Verified?"}
    Gate -->|"Yes + 9 Fields Complete"| Conf
    Gate -->|"No / Hallucinated Ref / Unresolved Edge"| Rej["REJECTED_OR_UNVERIFIED (Never in Confirmed SARIF)"]
```

## 4. Trust Boundaries

```mermaid
flowchart LR
    subgraph Untrusted_Zone["UNTRUSTED ZONE (Passive Data Only)"]
        Repo["Target Repo Files, Symlinks, Comments, Git Diffs"]
        UntrustedSpec["External / LLM-Suggested Invariants"]
        LLMOut["Raw LLM Responses"]
    end

    subgraph Security_Gate["ENFORCED BOUNDARIES"]
        PathGuard["Path & Symlink Containment + Size/Depth Caps"]
        SchemaGate["Strict YAML + Pydantic Schema + Human Review Gate"]
        DataFence["Data Fencing + 9-Field Provenance Gate"]
    end

    subgraph Trusted_Core["TRUSTED DETERMINISTIC CORE"]
        IRGraph["IR, SymbolTable, CFG/DFG/PDG"]
        LedgerZ3["Obligation Ledger, Z3 Solver, Coverage Engine"]
    end

    Repo --> PathGuard --> IRGraph
    UntrustedSpec --> SchemaGate --> LedgerZ3
    LLMOut --> DataFence --> LedgerZ3
```
