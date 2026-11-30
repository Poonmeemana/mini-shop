"""Product Pydantic schemas."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, field_validator

from app.utils import slugify


class ProductCreate(BaseModel):
    name: str
    description: str | None = None
    price: Decimal
    category_id: UUID
    image_url: str | None = None
    slug: str | None = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        v = v.strip()
        if not v or len(v) > 200:
            raise ValueError("Name must be 1-200 characters")
        return v

    @field_validator("price")
    @classmethod
    def validate_price(cls, v: Decimal) -> Decimal:
        if v <= 0:
            raise ValueError("Price must be greater than 0")
        return v

    @field_validator("slug", mode="before")
    @classmethod
    def auto_slug(cls, v: str | None, info) -> str:
        if v:
            return slugify(v)
        name = info.data.get("name", "")
        return slugify(name)


class ProductUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    price: Decimal | None = None
    category_id: UUID | None = None
    image_url: str | None = None
    is_active: bool | None = None
    slug: str | None = None

    @field_validator("price")
    @classmethod
    def validate_price(cls, v: Decimal | None) -> Decimal | None:
        if v is not None and v <= 0:
            raise ValueError("Price must be greater than 0")
        return v

    @field_validator("slug", mode="before")
    @classmethod
    def auto_slug(cls, v: str | None, info) -> str | None:
        if v:
            return slugify(v)
        name = info.data.get("name")
        if name:
            return slugify(name)
        return None


class InventoryInfo(BaseModel):
    quantity: int
    reserved: int
    available: int
    low_stock_threshold: int

    model_config = {"from_attributes": True}


class ProductResponse(BaseModel):
    id: UUID
    name: str
    slug: str
    description: str | None
    price: Decimal
    category_id: UUID
    image_url: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime
    inventory: InventoryInfo | None = None

    model_config = {"from_attributes": True}


class ProductListItem(BaseModel):
    id: UUID
    name: str
    slug: str
    price: Decimal
    category_id: UUID
    image_url: str | None
    is_active: bool
    available_quantity: int | None = None

    model_config = {"from_attributes": True}
