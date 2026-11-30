"""Category Pydantic schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, field_validator

from app.utils import slugify


class CategoryCreate(BaseModel):
    name: str
    description: str | None = None
    parent_id: UUID | None = None
    slug: str | None = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        v = v.strip()
        if not v or len(v) > 100:
            raise ValueError("Name must be 1-100 characters")
        return v

    @field_validator("slug", mode="before")
    @classmethod
    def auto_slug(cls, v: str | None, info) -> str:
        if v:
            return slugify(v)
        name = info.data.get("name", "")
        return slugify(name)


class CategoryUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    parent_id: UUID | None = None
    is_active: bool | None = None
    slug: str | None = None

    @field_validator("slug", mode="before")
    @classmethod
    def auto_slug(cls, v: str | None, info) -> str | None:
        if v:
            return slugify(v)
        name = info.data.get("name")
        if name:
            return slugify(name)
        return None


class CategoryResponse(BaseModel):
    id: UUID
    name: str
    slug: str
    description: str | None
    parent_id: UUID | None
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class CategoryTreeResponse(CategoryResponse):
    children: list["CategoryTreeResponse"] = []

    model_config = {"from_attributes": True}
