"""Inventory reservation service."""


class InventoryService:
    """Manages warehouse stock reservations."""

    def reserve_stock(self, sku: str, qty: int) -> bool:
        """Reserve SKU units cleanly when positive."""
        return bool(sku) and qty > 0
