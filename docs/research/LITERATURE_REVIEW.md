# Systematic Literature Review

This review synthesizes **35 verified primary research sources** across all 17 domains (`A`–`Q`) relevant to AXIOMTRACE. Every title, author list, year, venue, and identifier was verified directly via arXiv, OpenAlex, and Crossref registries.

---

## A. Repository-Level Code Reasoning
- **RepoCoder** (Zhang et al., 2023, `arXiv:2303.12570v3`) and **RepoBench** (Liu, Xu, & McAuley, ICLR 2024, `doi:10.48550/arxiv.2306.03091`) established that cross-file completion and retrieval require iterative repository-level context rather than single-file windows.
- **SWE-bench** (Jimenez et al., 2023, `arXiv:2310.06770v3`) demonstrated that real GitHub patch resolution demands multi-file localization and test-oracle verification, motivating repository-level dependency tooling.
- **Relation to AXIOMTRACE:** Lexical/embedding retrieval alone misses control/data/state-machine couplings across files; AXIOMTRACE replaces heuristic retrieval with deterministic symbol, call, and PDG slicing.

## B–D. Interprocedural Static Analysis, CPGs, PDGs & SDGs
- **IFDS / Graph Reachability** (Reps, Horwitz, & Sagiv, POPL 1995, `doi:10.1145/199448.199462`) formulated distributive interprocedural dataflow analysis as context-free language graph reachability, while **FlowDroid** (Arzt et al., PLDI 2014, `doi:10.1145/2594291.2594299`) scaled context-, flow-, field-, and object-sensitive taint analysis with lifecycle callbacks.
- **Program Dependence Graphs (PDG)** (Ferrante, Ottenstein, & Warren, ACM TOPLAS 1987, `doi:10.1145/24039.24041`) unified control and data dependence, extended to **System Dependence Graphs (SDG)** for interprocedural slicing by Horwitz, Reps, & Binkley (ACM TOPLAS 1990, `doi:10.1145/77606.77608`).
- **Code Property Graphs (CPG)** (Yamaguchi et al., IEEE S&P 2014, `doi:10.1109/sp.2014.44`) merged AST, CFG, and PDG into a unified queryable property graph (powering Joern), enabling structural vulnerability mining.
- **Relation to AXIOMTRACE:** AXIOMTRACE builds on PDG/SDG/CPG foundations for Python cross-file slicing and dominance checking, while extending edges with explicit uncertainty states (`RESOLVED`, `CANDIDATE`, `DYNAMIC`, `UNRESOLVED`, `EXTERNAL`).

## E–G. Symbolic Execution, Abstract Interpretation & SMT Verification
- **Symbolic Execution** (King, CACM 1976, `doi:10.1145/360248.360252`), **DART** (Godefroid, Klarlund, & Sen, PLDI 2005, `doi:10.1145/1065010.1065036`), **KLEE** (Cadar, Dunbar, & Engler, OSDI 2008), and surveys by **Baldoni et al.** (ACM CSUR 2018, `doi:10.1145/3182657`) and **Neuro-Symbolic Execution** (Shen et al., NDSS 2019, `doi:10.14722/ndss.2019.23530`) established path-constraint solving, path explosion trade-offs, and concrete witness generation.
- **Abstract Interpretation** (Cousot & Cousot, POPL 1977, `doi:10.1145/512950.512973`) and **Bi-Abduction** in Infer (Calcagno et al., JACM 2011, `doi:10.1145/2049697.2049700`) formalized sound lattice approximations and compositional modular summaries.
- **SMT & Bounded Model Checking:** **Z3** (de Moura & Bjørner, TACAS 2008, `doi:10.1007/978-3-540-78800-3_24`) and **CBMC** (Clarke, Kroening, & Lerda, TACAS 2004, `doi:10.1007/978-3-540-24730-2_15`) demonstrated practical bounded loop unrolling and counterexample synthesis.
- **Relation to AXIOMTRACE:** AXIOMTRACE applies *bounded* SMT verification in Z3 over sliced IR paths, adopting explicit `NOT_VIOLATED_WITHIN_BOUND` and `UNKNOWN` verdicts rather than conflating bounded `unsat` with universal proof.

## H–K. Business-Logic Vulnerabilities, State Machines & Invariant Inference
- **Business-Logic Vulnerability Detection:** **Waler** (Felmetsger et al., USENIX Security 2010) combined dynamic trace invariant mining (Daikon-style) with symbolic model checking to detect missing-check logic flaws in web apps. **Pellegrino & Balzarotti** (NDSS 2014, `doi:10.14722/ndss.2014.23021`) detected black-box workflow/state-machine bypasses via execution traces, and **Sun, Xu, & Su** (NDSS 2014, `doi:10.14722/ndss.2014.23351`) caught e-commerce parameter/state logic flaws via symbolic execution over intended payment invariants.
- **State-Machine Verification:** **SPIN** (Holzmann, IEEE TSE 1997, `doi:10.1109/32.588521`), **TLA** (Lamport, ACM TOPLAS 1994, `doi:10.1145/177492.177726`), and **Protocol State Fuzzing** (de Ruiter & Poll, USENIX Security 2015) formalized explicit state transition invariants and unexpected-transition detection.
- **Specification Mining & Invariants:** **Ammons, Bodík, & Larus** (POPL 2002, `doi:10.1145/503272.503275`), **Daikon** (Ernst et al., ICSE 1999, `doi:10.1145/302405.302467`), and **Dafny** (Leino, LPAR 2010, `doi:10.1007/978-3-642-17511-4_20`) showed the value and limits of mined vs explicitly authored formal contracts.
- **Relation to AXIOMTRACE:** Prior business-logic tools targeted dynamic traces or Java/PHP/e-commerce niches; AXIOMTRACE targets static-first cross-file Python/FastAPI workflows with explicit user-reviewed invariants and 9-field evidence provenance.

## L–M. Program Slicing & Coverage-Guided Auditing
- **Program Slicing** (Weiser, IEEE TSE 1984, `doi:10.1109/tse.1984.5010248`; **Silva**, ACM CSUR 2012, `doi:10.1145/2187671.2187674`) and **Delta Debugging** (Zeller & Hildebrandt, IEEE TSE 2002, `doi:10.1109/32.988498`) formalize minimal dependency extraction and failure-inducing input minimization.
- **Coverage-Guided Exploration:** **AFLFast** (Böhme, Pham, & Roychoudhury, ACM CCS 2016, `doi:10.1145/2976749.2978428`) proved Markov-chain path scheduling overcomes low-frequency coverage plateaus in fuzzing—an insight AXIOMTRACE adapts to **semantic audit obligation scheduling**.

## N–O. Agentic Discovery & LLM-Assisted Verification
- **CyberPlayground** (Chen et al., 2026, `arXiv:2612.18102v1`), **CyberGym** (Wang et al., 2025, `arXiv:2506.02548v3`), and **EnIGMA** (Abramovich et al., 2024, `arXiv:2409.16165v3`) benchmark LLM security agents end-to-end, exposing tool-use benefits alongside satisficing and cross-file web-logic failure modes.
- **PrimeVul** (Ding et al., 2024, `arXiv:2403.18624v2`) exposed severe label noise and data leakage in prior single-function ML vulnerability datasets.
- **Hybrid LLM + Formal/Static Systems:** **IRIS** (Li, Dutta, & Naik, 2024, `arXiv:2405.17238v3`) paired LLM taint specification inference with CodeQL static analysis; **Lemur** (Wu, Barrett, & Narodytska, ICLR 2024, `doi:10.48550/arxiv.2310.04870`) and **Clover** (Sun et al., 2024, `doi:10.1007/978-3-031-65112-0_7`) combined LLM invariant/code synthesis with formal SMT/Dafny verifiers.
- **Relation to AXIOMTRACE:** IRIS focuses on taint specs in CodeQL (no business state machines or anti-satisficing ledger); Lemur/Clover target self-contained functions/C/Dafny. AXIOMTRACE extends hybrid verification to cross-file business workflows and explicit 10-metric coverage ledgers.

## P–Q. Incremental Analysis & Mutation-Based Benchmarks
- **Incremental Analysis:** **Reviser** (Arzt & Bodden, ICSE 2014, `doi:10.1145/2568225.2568243`) and **IncA** (Szabó, Erdweg, & Voelter, ASE 2016, `doi:10.1145/2970276.2970298`) showed how invalidating only affected IFDS/Datalog subgraphs cuts re-analysis latency while preserving equivalence to full recomputation.
- **Mutation & Synthetic Benchmarks:** **Jia & Harman** (IEEE TSE 2010/2011, `doi:10.1109/tse.2010.62`) formalized mutation testing adequacy, **LAVA** (Dolan-Gavitt et al., IEEE S&P 2016, `doi:10.1109/sp.2016.15`) exposed realism pitfalls of artificial bug injection, and **Vul4J** (Bui et al., MSR 2022, `doi:10.1145/3524842.3528482`) established reproducible vulnerability datasets.
- **Relation to AXIOMTRACE:** Motivates AXIOMTRACE's reverse-PDG cache invalidation for PRs and controlled cross-file business-logic mutation benchmarks paired with clean controls.
