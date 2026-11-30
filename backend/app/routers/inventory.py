"""Inventory management API router."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import require_admin
from app.database import get_db
from app.models.inventory import Inventory
from app.models.stock_movement import StockMovement
from app.schemas.common import PaginatedResponse
from app.schemas.inventory import InventoryResponse, StockAdjustment, StockMovementResponse

router = APIRouter(prefix="/inventory", tags=["inventory"])


@router.get("/{product_id}", response_model=InventoryResponse)
async def get_inventory(
    product_id: UUID,
    db: AsyncSession = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    """Get inventory for a product (admin only)."""
    result = await db.execute(
        select(Inventory).where(Inventory.product_id == product_id)
    )
    inventory = result.scalar_one_or_none()
    if not inventory:
        raise HTTPException(status_code=404, detail="Inventory record not found")

    return InventoryResponse(
        id=inventory.id,
        product_id=inventory.product_id,
        quantity=inventory.quantity,
        reserved=inventory.reserved,
        available=inventory.quantity - inventory.reserved,
        low_stock_threshold=inventory.low_stock_threshold,
        updated_at=inventory.updated_at,
    )


@router.post("/{product_id}/adjust", response_model=InventoryResponse)
async def adjust_stock(
    product_id: UUID,
    data: StockAdjustment,
    db: AsyncSession = Depends(get_db),
    admin: dict = Depends(require_admin),
):
    """Adjust inventory stock level (admin only).

    Uses row locking to prevent concurrent modification.
    Records an adjustment stock movement.
    """
    # Lock inventory row
    result = await db.execute(
        select(Inventory)
        .where(Inventory.product_id == product_id)
        .with_for_update()
    )
    inventory = result.scalar_one_or_none()
    if not inventory:
        raise HTTPException(status_code=404, detail="Inventory record not found")

    new_quantity = inventory.quantity + data.quantity_change
    if new_quantity < 0:
        raise HTTPException(
            status_code=400,
            detail=f"Adjustment would result in negative stock. Current: {inventory.quantity}, change: {data.quantity_change}",
        )

    if new_quantity < inventory.reserved:
        raise HTTPException(
            status_code=400,
            detail=f"Adjustment would make quantity less than reserved. Reserved: {inventory.reserved}",
        )

    inventory.quantity = new_quantity

    # Record stock movement
    movement = StockMovement(
        product_id=product_id,
        quantity_change=data.quantity_change,
        movement_type="adjustment" if data.quantity_change >= 0 else "adjustment",
        notes=data.notes,
    )
    db.add(movement)

    await db.commit()
    await db.refresh(inventory)

    return InventoryResponse(
        id=inventory.id,
        product_id=inventory.product_id,
        quantity=inventory.quantity,
        reserved=inventory.reserved,
        available=inventory.quantity - inventory.reserved,
        low_stock_threshold=inventory.low_stock_threshold,
        updated_at=inventory.updated_at,
    )


@router.post("/{product_id}/restock", response_model=InventoryResponse)
async def restock(
    product_id: UUID,
    data: StockAdjustment,
    db: AsyncSession = Depends(get_db),
    admin: dict = Depends(require_admin),
):
    """Add stock via purchase (admin only). quantity_change must be positive."""
    if data.quantity_change <= 0:
        raise HTTPException(status_code=400, detail="Restock quantity must be positive")

    result = await db.execute(
        select(Inventory)
        .where(Inventory.product_id == product_id)
        .with_for_update()
    )
    inventory = result.scalar_one_or_none()
    if not inventory:
        raise HTTPException(status_code=404, detail="Inventory record not found")

    inventory.quantity += data.quantity_change

    movement = StockMovement(
        product_id=product_id,
        quantity_change=data.quantity_change,
        movement_type="purchase",
        notes=data.notes or "Restock",
    )
    db.add(movement)

    await db.commit()
    await db.refresh(inventory)

    return InventoryResponse(
        id=inventory.id,
        product_id=inventory.product_id,
        quantity=inventory.quantity,
        reserved=inventory.reserved,
        available=inventory.quantity - inventory.reserved,
        low_stock_threshold=inventory.low_stock_threshold,
        updated_at=inventory.updated_at,
    )


@router.get("/{product_id}/movements", response_model=PaginatedResponse[StockMovementResponse])
async def list_stock_movements(
    product_id: UUID,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    """List stock movements for a product (admin only)."""
    from sqlalchemy import func

    # Count
    count_query = select(func.count(StockMovement.id)).where(
        StockMovement.product_id == product_id
    )
    total = (await db.execute(count_query)).scalar_one()

    # Query
    query = (
        select(StockMovement)
        .where(StockMovement.product_id == product_id)
        .order_by(StockMovement.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    result = await db.execute(query)
    movements = result.scalars().all()

    return PaginatedResponse(
        items=[StockMovementResponse.model_validate(m) for m in movements],
        total=total,
        page=page,
        page_size=page_size,
        pages=(total + page_size - 1) // page_size if total > 0 else 0,
    )
