"""FastAPI commerce, checkout, inventory, auth, tenant, payment, refund, and idempotency fixture."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class UserContext:
    user_id: str
    tenant_id: str
    role: str


def get_current_user(token_sub: str = "demo-user", tenant_id: str = "tenant-a") -> UserContext:
    """Synthetic dependency stub representing authenticated request context."""
    return UserContext(user_id=token_sub, tenant_id=tenant_id, role="customer")


def require_tenant_access(actor: UserContext, resource_tenant_id: str) -> None:
    if actor.tenant_id != resource_tenant_id:
        raise PermissionError("Cross-tenant access denied")
