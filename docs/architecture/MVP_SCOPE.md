# AXIOMTRACE MVP Scope & Unsupported Constructs

## 1. Selected MVP Scope (Python-First + FastAPI)

- **Target Language:** Python `3.10+` syntax parsed statically via `tree-sitter-python` (tool runtime on Python `3.12`).
- **Primary Application Target:** FastAPI web services (routers, `APIRouter`, `Depends(...)` dependency injection, Pydantic request models, service/repository helper modules, explicit state enums/fields).
- **Supported Verification Constructs:**
  - Explicit module imports, aliased imports, relative package imports, and static function/method calls
  - Intraprocedural and bounded interprocedural control-flow branches (`if`/`elif`/`else`, early `return`, `raise`, `try`/`except`/`finally`)
  - Explicit state variables/enums and integer/boolean/enum/string-equality predicates encodable in Z3
  - User-authored and reviewed YAML business invariants (preconditions, postconditions, state transitions, ownership/role dominance, idempotency/conservation checks)
  - Bounded loop unrolling (`k` configurable) and bounded call-depth slicing

## 2. Explicit Unsupported MVP Capabilities (Conservative Uncertainty Rules)

AXIOMTRACE **never** promises sound verification of arbitrary Python programs. Every unsupported construct encountered along an obligation path MUST be recorded explicitly in the graph/coverage ledger and propagate `UNSUPPORTED` or `UNKNOWN` (never silent `PASS`):

| Construct | MVP Handling & Uncertainty Semantics |
| :--- | :--- |
| **Reflection** (`getattr`, `setattr`, `hasattr`, `globals()`, `vars()`) | Emits `DYNAMIC` call/attribute edge; downstream path marked uncertain (`UNSUPPORTED`/`UNKNOWN`) |
| **Dynamic Imports** (`importlib.import_module`, `__import__`) | Emits `UNRESOLVED` import dependency; excluded from resolved symbol coverage denominator? **No** — remains visible in unresolved denominator |
| **Monkey Patching** (runtime module/class attribute mutation) | Static module bindings assumed invariant unless local; out-of-scope runtime patching documented as explicit model assumption |
| **Higher-Order Functions & Callbacks** (runtime function variables, closures passed dynamically) | Bounded local lambda/decorator tracking where syntactic; arbitrary callable parameters emit `CANDIDATE` or `DYNAMIC` edges |
| **Aliasing & Mutable Heap Graphs** | Conservative intra-procedural / field-path tracking; complex cross-module shared mutable object aliasing emits `OVER_APPROXIMATED` / `UNKNOWN` |
| **Exceptions** | Explicit `try`/`except`/`finally` and `raise` edges modeled in CFG; implicit C-level or arbitrary library exceptions flagged via `EXTERNAL_DEPENDENCY` assumptions |
| **Async Execution & Concurrency** (`asyncio.gather`, threads, race windows) | `async def` / `await` lowered sequentially within single-request CFG; true concurrent interleaving/TOCTOU across requests marked `UNSUPPORTED_CONCURRENCY` (modeled via explicit idempotency/atomicity rules rather than arbitrary thread interleaving) |
| **External Services & Network Calls** (HTTP clients, Stripe, queues) | Treated as `EXTERNAL_DEPENDENCY` summary nodes with explicit side-effect/failure assumptions |
| **Database Side Effects & Raw SQL / Complex ORM Queries** | Modeled via declared persistence-boundary summaries/annotations; dynamic raw SQL or triggers outside model marked `UNSUPPORTED` |
| **Unbounded Loops & Recursion** | Bounded unrolling up to depth `k`; reaching `k` without counterexample produces `NOT_VIOLATED_WITHIN_BOUND`, never universal `PROVEN` |
| **Dynamic Dispatch & Polymorphism** (duck typing, unannotated receivers, `**kwargs` forwarding) | Emits bounded `CANDIDATE` edges across matching class/protocol methods; exceeds bound or unannotated receiver emits `UNRESOLVED` |

## 3. Future Expansion Roadmap (Post-MVP)
1. **Phase 2:** Django & Flask Python framework adapters (`@login_required`, class-based views, SQLAlchemy/Django ORM models).
2. **Phase 3:** TypeScript / Node.js (`Express` / `NestJS`) and Go (`net/http` / `Gin`) Tree-sitter frontends.
3. **Phase 4:** Cross-service / distributed saga workflow graphs.
