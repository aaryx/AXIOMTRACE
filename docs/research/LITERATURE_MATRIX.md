# Literature Verification Matrix (35 Primary Sources)

| ID | Topic | Year | Venue | Identifier | First Author(s) | Primary Contribution | Evaluation / Limitations | Relation to AXIOMTRACE |
| :--- | :--- | ---: | :--- | :--- | :--- | :--- | :--- | :--- |
| L01 | A | 2023 | arXiv | `2303.12570v3` | Zhang et al. | Iterative repo-level retrieval (RepoCoder) | Code completion; lexical similarity misses semantic flows | Motivates graph slicing over text retrieval |
| L02 | A | 2024 | ICLR | `10.48550/arxiv.2306.03091` | Liu et al. | RepoBench cross-file benchmark | Auto-completion; no security or invariant semantics | Cross-file context evaluation insight |
| L03 | A | 2023 | arXiv | `2310.06770v3` | Jimenez et al. | SWE-bench real GitHub issue resolution | Patching/tests; not security auditing or coverage | Ground-truth test-oracle discipline |
| L04 | B | 1995 | POPL | `10.1145/199448.199462` | Reps et al. | IFDS interprocedural graph reachability | Finite distributive problems; assumes known call graph | Theoretical basis for interprocedural DFG |
| L05 | B | 2014 | PLDI | `10.1145/2594291.2594299` | Arzt et al. | FlowDroid context/flow/lifecycle taint | Android/Java; requires explicit lifecycle modeling | Framework entrypoint/callback modeling |
| L06 | C | 2014 | IEEE S&P | `10.1109/sp.2014.44` | Yamaguchi et al. | Code Property Graphs (AST+CFG+PDG) | C/C++ focus; structural queries without business FSMs | Core structural graph inspiration |
| L07 | D | 1987 | TOPLAS | `10.1145/24039.24041` | Ferrante et al. | Program Dependence Graph (PDG) | Intraprocedural compiler optimization foundation | Core PDG representation |
| L08 | D | 1990 | TOPLAS | `10.1145/77606.77608` | Horwitz et al. | System Dependence Graph (SDG) slicing | Static interprocedural slicing; dynamic dispatch limits | Multi-file slice boundary model |
| L09 | E | 1976 | CACM | `10.1145/360248.360252` | King | Symbolic execution & path conditions | Foundational; path explosion on loops/branches | Path condition encoding basis |
| L10 | E | 2005 | PLDI | `10.1145/1065010.1065036` | Godefroid et al. | DART directed concolic testing | Executes target code dynamically | Contrasts with AXIOMTRACE static-first boundary |
| L11 | E | 2008 | OSDI | OpenAlex `W1710734607` | Cadar et al. | KLEE symbolic execution on Coreutils | LLVM bitcode; memory/C systems focus | Counterexample witness design |
| L12 | E | 2018 | ACM CSUR | `10.1145/3182657` | Baldoni et al. | Survey of symbolic execution techniques | Catalogs solver, memory, path-explosion bottlenecks | Guides bounded solving & `UNKNOWN` handling |
| L13 | E | 2019 | NDSS | `10.14722/ndss.2019.23530` | Shen et al. | Neuro-symbolic constraint approximation | Approximate neural models lack soundness | Reinforces strict deterministic solver gates |
| L14 | F | 1977 | POPL | `10.1145/512950.512973` | Cousot & Cousot | Abstract interpretation lattice theory | Fixpoint over-approximation trades precision for soundness | Over-approximation & conservative edge semantics |
| L15 | F | 2011 | JACM | `10.1145/2049697.2049700` | Calcagno et al. | Bi-abduction compositional shape analysis | Memory/heap properties; underlies Meta Infer | Modular per-function summary pattern |
| L16 | G | 2008 | TACAS | `10.1007/978-3-540-78800-3_24` | de Moura & Bjørner | Z3 efficient SMT solver | Solver timeouts/undecidability on nonlinear/strings | Core SMT backend with strict timeout bounds |
| L17 | G | 2004 | TACAS | `10.1007/978-3-540-24730-2_15` | Clarke et al. | CBMC bounded model checking | ANSI-C loop unwinding; bounded safety != universal proof | Direct precedent for `NOT_VIOLATED_WITHIN_BOUND` |
| L18 | H | 2010 | USENIX Sec | OpenAlex `W33764377` | Felmetsger et al. | Waler web logic flaw detection | Requires dynamic traces + JSP/Java; mined invariants noisy | Motivates explicit invariants + static workflows |
| L19 | H | 2014 | NDSS | `10.14722/ndss.2014.23021` | Pellegrino & Balzarotti | Black-box state/workflow flaw detection | Black-box HTTP crawling misses unreached internal paths | Shows need for white-box workflow coverage |
| L20 | H | 2014 | NDSS | `10.14722/ndss.2014.23351` | Sun, Xu, & Su | E-commerce symbolic logic flaw detection | Narrowly models payment checkout invariants | Generalizes to user-specified Invariant DSL |
| L21 | I | 1997 | IEEE TSE | `10.1109/32.588521` | Holzmann | SPIN explicit-state model checker | State-space explosion on large concrete domains | Motivates symbolic/SMT transition checking |
| L22 | I | 1994 | TOPLAS | `10.1145/177492.177726` | Lamport | Temporal Logic of Actions (TLA) | Specification-only; disconnected from Python source | Inspires transition guards & temporal ordering |
| L23 | I | 2015 | USENIX Sec | OpenAlex `W1769343819` | de Ruiter & Poll | Protocol state fuzzing of TLS | Active black-box probing; network protocols | State-machine bypass witness pattern |
| L24 | J | 2002 | POPL | `10.1145/503272.503275` | Ammons et al. | Mining temporal API specs from traces | Dynamic traces produce false/incomplete specs | Motivates human-reviewed invariant promotion |
| L25 | K | 1999 | ICSE | `10.1145/302405.302467` | Ernst et al. | Daikon dynamic invariant discovery | Depends on test suite quality; non-authoritative | Candidate invariants require review gate |
| L26 | K | 2010 | LPAR | `10.1007/978-3-642-17511-4_20` | Leino | Dafny verification-aware language | Requires rewriting code in Dafny | AXIOMTRACE brings invariants to existing Python |
| L27 | L | 1984 | IEEE TSE | `10.1109/tse.1984.5010248` | Weiser | Program slicing definition | Original intra/interprocedural slicing basis | Core slice provenance & minimality |
| L28 | L | 2012 | ACM CSUR | `10.1145/2187671.2187674` | Silva | Taxonomy of program slicing techniques | Clarifies static/dynamic/backward/forward slicing | Grounds AXIOMTRACE slicing criteria |
| L29 | L/Q | 2002 | IEEE TSE | `10.1109/32.988498` | Zeller & Hildebrandt | Delta debugging input minimization | Requires executable failure oracle | Counterexample minimization strategy |
| L30 | M | 2016 | ACM CCS | `10.1145/2976749.2978428` | Böhme et al. | AFLFast Markov coverage scheduling | Dynamic binary fuzzing | Parallel priority-ledger obligation scheduling |
| L31 | N | 2026 | arXiv | `2612.18102v1` | Chen et al. | **CyberPlayground** benchmark (178 tasks, 501 vulns) | Top recall 61.7%; web L2 id 23.2%; 93.4% voluntary stop | Primary empirical problem motivation |
| L32 | N | 2025 | arXiv | `2506.02548v3` | Wang et al. | CyberGym cybersecurity agent benchmark | Historical C/C++ fuzzing tasks; contamination risk | Highlights need for non-leaked business logic |
| L33 | N | 2024 | arXiv | `2409.16165v3` | Abramovich et al. | EnIGMA interactive LM agent tools | CTF / known challenges, not blind repo coverage | Tool-interface design insights |
| L34 | N/Q | 2024 | arXiv | `2403.18624v2` | Ding et al. | PrimeVul clean vulnerability dataset | Function-level; exposes label noise & leakage | Motivates cross-file project-level benchmarks |
| L35 | O | 2024 | arXiv | `2405.17238v3` | Li, Dutta, & Naik | IRIS: LLM taint specs + CodeQL | Taint-only; no business FSMs or obligation ledger | Closest hybrid SAST+LLM reference |
| L36 | O | 2024 | ICLR | `10.48550/arxiv.2310.04870` | Wu et al. | Lemur: LLM + automated verification | C/SV-COMP; single-program properties | Proof-obligation separation pattern |
| L37 | O | 2024 | LNCS | `10.1007/978-3-031-65112-0_7` | Sun et al. | Clover: closed-loop code + Dafny verification | Small self-contained functions; requires Dafny | Consistency-checking philosophy |
| L38 | P | 2014 | ICSE | `10.1145/2568225.2568243` | Arzt & Bodden | Reviser incremental IFDS/IDE updates | Soundness requires exact reverse-dependency invalidation | Incremental PR blast-radius design |
| L39 | P | 2016 | ASE | `10.1145/2970276.2970298` | Szabó et al. | IncA incremental analysis DSL | Datalog fixpoint maintenance | Cache-key invalidation semantics |
| L40 | Q | 2010 | IEEE TSE | `10.1109/tse.2010.62` | Jia & Harman | Mutation testing survey | Traditional syntactic mutants vs business semantics | Semantic business-logic mutation testing |
| L41 | Q | 2016 | IEEE S&P | `10.1109/sp.2016.15` | Dolan-Gavitt et al. | LAVA automated bug injection | Artificial dataflow signatures detectable | Avoid artificial mutation tells in benchmarks |
| L42 | Q | 2022 | MSR | `10.1145/3524842.3528482` | Bui et al. | Vul4J reproducible Java vulns | Known CVEs; Java-only | Reproducible ground-truth packaging |
