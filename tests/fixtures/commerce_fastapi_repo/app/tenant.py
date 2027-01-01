"""Tenant isolation invariants."""


def assert_tenant_owner(actor_tenant: str, owner_tenant: str) -> bool:
    """Return True iff actor belongs to owning tenant."""
    return actor_tenant == owner_tenant
