"""Products API router."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.auth import require_admin
from app.database import get_db
from app.models.category import Category
from app.models.inventory import Inventory
from app.models.product import Product
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.product import (
    InventoryInfo,
    ProductCreate,
    ProductListItem,
    ProductResponse,
    ProductUpdate,
)

router = APIRouter(prefix="/products", tags=["products"])


def _product_to_response(product: Product) -> ProductResponse:
    """Convert a Product model to ProductResponse with inventory info."""
    inv_info = None
    if product.inventory:
        inv = product.inventory
        inv_info = InventoryInfo(
            quantity=inv.quantity,
            reserved=inv.reserved,
            available=inv.quantity - inv.reserved,
            low_stock_threshold=inv.low_stock_threshold,
        )
    return ProductResponse(
        id=product.id,
        name=product.name,
        slug=product.slug,
        description=product.description,
        price=product.price,
        category_id=product.category_id,
        image_url=product.image_url,
        is_active=product.is_active,
        created_at=product.created_at,
        updated_at=product.updated_at,
        inventory=inv_info,
    )


@router.get("", response_model=PaginatedResponse[ProductListItem])
async def list_products(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    category_id: UUID | None = Query(None),
    active_only: bool = Query(True),
    search: str | None = Query(None, max_length=200),
    db: AsyncSession = Depends(get_db),
):
    """List products with filtering and pagination."""
    query = select(Product).options(selectinload(Product.inventory))

    if active_only:
        query = query.where(Product.is_active == True)
    if category_id:
        query = query.where(Product.category_id == category_id)
    if search:
        query = query.where(Product.name.ilike(f"%{search}%"))

    query = query.order_by(Product.name)

    # Count total matching products
    count_query = select(func.count(Product.id))
    if active_only:
        count_query = count_query.where(Product.is_active == True)
    if category_id:
        count_query = count_query.where(Product.category_id == category_id)
    if search:
        count_query = count_query.where(Product.name.ilike(f"%{search}%"))
    total = (await db.execute(count_query)).scalar_one()

    # Paginate
    query = query.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    products = result.scalars().all()

    items = []
    for p in products:
        available = None
        if p.inventory:
            available = p.inventory.quantity - p.inventory.reserved
        items.append(
            ProductListItem(
                id=p.id,
                name=p.name,
                slug=p.slug,
                price=p.price,
                category_id=p.category_id,
                image_url=p.image_url,
                is_active=p.is_active,
                available_quantity=available,
            )
        )

    return PaginatedResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        pages=(total + page_size - 1) // page_size if total > 0 else 0,
    )


@router.get("/{product_id}", response_model=ProductResponse)
async def get_product(
    product_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Get a single product with inventory info."""
    result = await db.execute(
        select(Product)
        .options(selectinload(Product.inventory), selectinload(Product.category))
        .where(Product.id == product_id)
    )
    product = result.scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return _product_to_response(product)


@router.get("/slug/{slug}", response_model=ProductResponse)
async def get_product_by_slug(
    slug: str,
    db: AsyncSession = Depends(get_db),
):
    """Get a product by slug."""
    result = await db.execute(
        select(Product)
        .options(selectinload(Product.inventory), selectinload(Product.category))
        .where(Product.slug == slug)
    )
    product = result.scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return _product_to_response(product)


@router.post("", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
async def create_product(
    data: ProductCreate,
    db: AsyncSession = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    """Create a new product with initial inventory (admin only)."""
    # Validate category exists
    cat_result = await db.execute(select(Category).where(Category.id == data.category_id))
    if not cat_result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Category not found")

    # Check slug uniqueness
    existing = await db.execute(select(Product).where(Product.slug == data.slug))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Product with this slug already exists")

    product = Product(
        name=data.name,
        slug=data.slug,
        description=data.description,
        price=data.price,
        category_id=data.category_id,
        image_url=data.image_url,
    )
    db.add(product)
    await db.flush()

    # Create inventory record for the product
    inventory = Inventory(product_id=product.id, quantity=0, reserved=0)
    db.add(inventory)

    await db.commit()
    await db.refresh(product)

    # Re-fetch with relationships
    result = await db.execute(
        select(Product)
        .options(selectinload(Product.inventory))
        .where(Product.id == product.id)
    )
    product = result.scalar_one()
    return _product_to_response(product)


@router.patch("/{product_id}", response_model=ProductResponse)
async def update_product(
    product_id: UUID,
    data: ProductUpdate,
    db: AsyncSession = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    """Update a product (admin only)."""
    result = await db.execute(
        select(Product).options(selectinload(Product.inventory)).where(Product.id == product_id)
    )
    product = result.scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    update_data = data.model_dump(exclude_unset=True)

    # Validate category if changing
    if "category_id" in update_data:
        cat_result = await db.execute(
            select(Category).where(Category.id == update_data["category_id"])
        )
        if not cat_result.scalar_one_or_none():
            raise HTTPException(status_code=404, detail="Category not found")

    # Check slug uniqueness if changing
    if "slug" in update_data and update_data["slug"] != product.slug:
        existing = await db.execute(
            select(Product).where(Product.slug == update_data["slug"])
        )
        if existing.scalar_one_or_none():
            raise HTTPException(status_code=409, detail="Slug already in use")

    for key, value in update_data.items():
        setattr(product, key, value)

    await db.commit()
    await db.refresh(product)
    return _product_to_response(product)


@router.delete("/{product_id}", response_model=MessageResponse)
async def delete_product(
    product_id: UUID,
    db: AsyncSession = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    """Soft-delete a product by marking it inactive (admin only)."""
    result = await db.execute(select(Product).where(Product.id == product_id))
    product = result.scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    product.is_active = False
    await db.commit()
    return MessageResponse(message="Product deactivated")
