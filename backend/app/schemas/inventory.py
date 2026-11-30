"""Inventory Pydantic schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class InventoryResponse(BaseModel):
    id: UUID
    product_id: UUID
    quantity: int
    reserved: int
    available: int
    low_stock_threshold: int
    updated_at: datetime

    model_config = {"from_attributes": True}


class StockAdjustment(BaseModel):
    quantity_change: int
    notes: str | None = None


class StockMovementResponse(BaseModel):
    id: UUID
    product_id: UUID
    quantity_change: int
    movement_type: str
    reference_id: UUID | None
    notes: str | None
    created_at: datetime

    model_config = {"from_attributes": True}
