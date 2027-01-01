# Conservative Call-Target Resolution Specification

Implemented by [`src/axiomtrace/symbols/call_resolver.py`](../../src/axiomtrace/symbols/call_resolver.py).

## 1. Conservative Dispatch Model

`resolve_repository_calls` accounts for **every** syntactic `CALL` IR node (`len(all_ir_calls) == len(calls)`) with full `CallResolutionRecord` provenance:

- **Call Target States (`CallTargetStatus`):**
  - `RESOLVED`: Direct lexical calls, imported internal functions/classes/aliases, `module.fn()` calls, unique `self.method()` / `cls.method()` calls, typed parameters/variables (`gw: PaymentGateway`), and local instantiations (`svc = Service()`).
  - `MULTIPLE_CANDIDATES`: Polymorphic `self.method()` or typed calls overridden in static subclasses, ambiguous imported modules, or untyped receiver attribute calls (`unknown.act()`) matching `>=2` repository methods.
  - `EXTERNAL`: Builtins (`len`, `bool`), verified external module calls (`json.loads`, `fastapi.APIRouter`), external re-exports, and methods invoked on statically tracked external instances (`router = APIRouter(); router.post(...)`).
  - `UNSUPPORTED` (`is_dynamic=True`): Higher-order callback parameters/aliases, dynamic builtins (`getattr`, `eval`, `exec`, `__import__`), subscript calls (`handlers[k]()`), and computed callees.
  - `UNRESOLVED`: Missing targets, unverified third-party packages, and single-candidate untyped receiver calls (preserved in `candidates`, never promoted to `RESOLVED`).

## 2. Explicit Soundness Bounds

AXIOMTRACE does not claim whole-program soundness across reflection, runtime monkeypatching, metaclasses, `*args/**kwargs` forwarding, or arbitrary aliasing; conflicting variable reassignments intentionally invalidate static receiver type hints (`__CONFLICT__`).
