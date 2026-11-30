"""Orders API router.

Uses PL/pgSQL procedures for order placement, confirmation, and cancellation
to ensure transactional safety and prevent overselling.
"""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user, require_admin
from app.database import get_db
from app.models.order import Order, OrderItem
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.order import (
    OrderCancelRequest,
    OrderCreate,
    OrderListItem,
    OrderResponse,
)

router = APIRouter(prefix="/orders", tags=["orders"])


@router.post("", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
async def create_order(
    data: OrderCreate,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    """Place a new order using the PL/pgSQL procedure.

    Idempotent: if an order with the same idempotency_key exists, returns it.
    """
    import json

    items_json = json.dumps(
        [{"product_id": str(item.product_id), "quantity": item.quantity} for item in data.items]
    )
    shipping_json = json.dumps(data.shipping_address) if data.shipping_address else None

    try:
        result = await db.execute(
            text("SELECT app.place_order(:user_id, :key, :items::jsonb, :address::jsonb, :notes)"),
            {
                "user_id": user["id"],
                "key": str(data.idempotency_key),
                "items": items_json,
                "address": shipping_json,
                "notes": data.notes,
            },
        )
        order_id = result.scalar_one()
        await db.commit()
    except Exception as e:
        await db.rollback()
        error_msg = str(e)
        if "Insufficient stock" in error_msg:
            raise HTTPException(status_code=409, detail=error_msg)
        elif "not found" in error_msg:
            raise HTTPException(status_code=404, detail=error_msg)
        elif "not available" in error_msg:
            raise HTTPException(status_code=400, detail=error_msg)
        raise HTTPException(status_code=500, detail="Failed to place order")

    # Fetch the created order
    order_result = await db.execute(select(Order).where(Order.id == order_id))
    order = order_result.scalar_one()
    return OrderResponse.model_validate(order)


@router.get("", response_model=PaginatedResponse[OrderListItem])
async def list_orders(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status_filter: str | None = Query(None, alias="status"),
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    """List orders for the current user (or all orders for admin)."""
    query = select(Order)

    # Non-admin users only see their own orders
    if user.get("role") != "admin":
        query = query.where(Order.user_id == user["id"])

    if status_filter:
        query = query.where(Order.status == status_filter)

    query = query.order_by(Order.created_at.desc())

    # Count
    count_conditions = []
    if user.get("role") != "admin":
        count_conditions.append(Order.user_id == user["id"])
    if status_filter:
        count_conditions.append(Order.status == status_filter)

    count_query = select(func.count(Order.id))
    for cond in count_conditions:
        count_query = count_query.where(cond)
    total = (await db.execute(count_query)).scalar_one()

    # Paginate
    query = query.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    orders = result.scalars().all()

    return PaginatedResponse(
        items=[OrderListItem.model_validate(o) for o in orders],
        total=total,
        page=page,
        page_size=page_size,
        pages=(total + page_size - 1) // page_size if total > 0 else 0,
    )


@router.get("/{order_id}", response_model=OrderResponse)
async def get_order(
    order_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    """Get order details."""
    result = await db.execute(select(Order).where(Order.id == order_id))
    order = result.scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    # Non-admin users can only see their own orders
    if user.get("role") != "admin" and str(order.user_id) != user["id"]:
        raise HTTPException(status_code=404, detail="Order not found")

    return OrderResponse.model_validate(order)


@router.post("/{order_id}/confirm", response_model=OrderResponse)
async def confirm_order(
    order_id: UUID,
    db: AsyncSession = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    """Confirm a pending order (admin only)."""
    try:
        await db.execute(
            text("SELECT app.confirm_order(:order_id)"),
            {"order_id": str(order_id)},
        )
        await db.commit()
    except Exception as e:
        await db.rollback()
        error_msg = str(e)
        if "not found" in error_msg:
            raise HTTPException(status_code=404, detail=error_msg)
        elif "cannot be confirmed" in error_msg:
            raise HTTPException(status_code=409, detail=error_msg)
        raise HTTPException(status_code=500, detail="Failed to confirm order")

    result = await db.execute(select(Order).where(Order.id == order_id))
    order = result.scalar_one()
    return OrderResponse.model_validate(order)


@router.post("/{order_id}/cancel", response_model=OrderResponse)
async def cancel_order(
    order_id: UUID,
    data: OrderCancelRequest | None = None,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    """Cancel an order. Customers can cancel their own pending orders.
    Admins can cancel any pending or confirmed order.
    """
    # Check order ownership for non-admin
    result = await db.execute(select(Order).where(Order.id == order_id))
    order = result.scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    if user.get("role") != "admin":
        if str(order.user_id) != user["id"]:
            raise HTTPException(status_code=404, detail="Order not found")
        if order.status != "pending":
            raise HTTPException(
                status_code=409,
                detail="Customers can only cancel pending orders",
            )

    reason = data.reason if data else None

    try:
        await db.execute(
            text("SELECT app.cancel_order(:order_id, :reason)"),
            {"order_id": str(order_id), "reason": reason},
        )
        await db.commit()
    except Exception as e:
        await db.rollback()
        error_msg = str(e)
        if "cannot be cancelled" in error_msg:
            raise HTTPException(status_code=409, detail=error_msg)
        raise HTTPException(status_code=500, detail="Failed to cancel order")

    # Re-fetch
    result = await db.execute(select(Order).where(Order.id == order_id))
    order = result.scalar_one()
    return OrderResponse.model_validate(order)
