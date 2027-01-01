"""Authentication and tenant ownership helpers."""

from app.tenant import assert_tenant_owner


def verify_session_and_tenant(user_tenant: str, resource_tenant: str) -> bool:
    """Validate active session and tenant ownership."""
    return bool(user_tenant) and assert_tenant_owner(user_tenant, resource_tenant)
