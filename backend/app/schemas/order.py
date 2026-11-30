"""Order Pydantic schemas."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, field_validator


class OrderItemCreate(BaseModel):
    product_id: UUID
    quantity: int

    @field_validator("quantity")
    @classmethod
    def validate_quantity(cls, v: int) -> int:
        if v <= 0:
            raise ValueError("Quantity must be greater than 0")
        return v


class OrderCreate(BaseModel):
    items: list[OrderItemCreate]
    shipping_address: dict | None = None
    notes: str | None = None
    idempotency_key: UUID

    @field_validator("items")
    @classmethod
    def validate_items(cls, v: list[OrderItemCreate]) -> list[OrderItemCreate]:
        if not v:
            raise ValueError("Order must contain at least one item")
        # Check for duplicate products
        product_ids = [item.product_id for item in v]
        if len(product_ids) != len(set(product_ids)):
            raise ValueError("Duplicate products in order")
        return v


class OrderItemResponse(BaseModel):
    id: UUID
    product_id: UUID
    quantity: int
    unit_price: Decimal
    total_price: Decimal
    created_at: datetime

    model_config = {"from_attributes": True}


class OrderResponse(BaseModel):
    id: UUID
    user_id: UUID
    idempotency_key: UUID
    order_number: str
    status: str
    total_amount: Decimal
    shipping_address: dict | None
    notes: str | None
    created_at: datetime
    updated_at: datetime
    cancelled_at: datetime | None
    cancellation_reason: str | None
    items: list[OrderItemResponse] = []

    model_config = {"from_attributes": True}


class OrderListItem(BaseModel):
    id: UUID
    order_number: str
    status: str
    total_amount: Decimal
    created_at: datetime

    model_config = {"from_attributes": True}


class OrderCancelRequest(BaseModel):
    reason: str | None = None
