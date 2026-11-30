"""Admin API router for reports and management."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import require_admin
from app.database import get_db
from app.models.audit_log import AuditLog
from app.models.inventory import Inventory
from app.models.order import Order
from app.models.product import Product
from app.schemas.common import PaginatedResponse

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/dashboard")
async def admin_dashboard(
    db: AsyncSession = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    """Get admin dashboard summary."""
    # Total products
    total_products = (
        await db.execute(select(func.count(Product.id)))
    ).scalar_one()

    # Active products
    active_products = (
        await db.execute(
            select(func.count(Product.id)).where(Product.is_active == True)
        )
    ).scalar_one()

    # Total orders
    total_orders = (
        await db.execute(select(func.count(Order.id)))
    ).scalar_one()

    # Orders by status
    status_counts = (
        await db.execute(
            select(Order.status, func.count(Order.id))
            .group_by(Order.status)
        )
    ).all()

    # Total revenue (confirmed + processing + shipped + delivered)
    revenue = (
        await db.execute(
            select(func.coalesce(func.sum(Order.total_amount), 0)).where(
                Order.status.in_(["confirmed", "processing", "shipped", "delivered"])
            )
        )
    ).scalar_one()

    # Low stock products
    low_stock = (
        await db.execute(
            select(func.count(Inventory.id)).where(
                (Inventory.quantity - Inventory.reserved) <= Inventory.low_stock_threshold
            )
        )
    ).scalar_one()

    return {
        "total_products": total_products,
        "active_products": active_products,
        "total_orders": total_orders,
        "orders_by_status": {s: c for s, c in status_counts},
        "total_revenue": float(revenue),
        "low_stock_count": low_stock,
    }


@router.get("/reports/sales")
async def sales_report(
    days: int = Query(30, ge=1, le=365),
    db: AsyncSession = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    """Sales report for the last N days."""
    result = await db.execute(
        text("""
            SELECT
                date_trunc('day', created_at) as day,
                count(*) as order_count,
                sum(total_amount) as revenue
            FROM app.orders
            WHERE status NOT IN ('cancelled')
                AND created_at >= now() - make_interval(days => :days)
            GROUP BY date_trunc('day', created_at)
            ORDER BY day DESC
        """),
        {"days": days},
    )
    rows = result.all()
    return {
        "period_days": days,
        "daily_sales": [
            {
                "date": str(row[0].date()) if row[0] else None,
                "order_count": row[1],
                "revenue": float(row[2]) if row[2] else 0,
            }
            for row in rows
        ],
    }


@router.get("/reports/inventory")
async def inventory_report(
    db: AsyncSession = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    """Inventory overview report."""
    result = await db.execute(
        text("""
            SELECT
                p.id, p.name, p.slug,
                i.quantity, i.reserved,
                (i.quantity - i.reserved) as available,
                i.low_stock_threshold,
                CASE WHEN (i.quantity - i.reserved) <= i.low_stock_threshold
                    THEN true ELSE false END as is_low_stock
            FROM app.products p
            JOIN app.inventory i ON i.product_id = p.id
            WHERE p.is_active = true
            ORDER BY available ASC
        """)
    )
    rows = result.all()
    return {
        "products": [
            {
                "id": str(row[0]),
                "name": row[1],
                "slug": row[2],
                "quantity": row[3],
                "reserved": row[4],
                "available": row[5],
                "low_stock_threshold": row[6],
                "is_low_stock": row[7],
            }
            for row in rows
        ],
    }


@router.get("/audit-logs")
async def list_audit_logs(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    table_name: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    """List audit logs (admin only)."""
    query = select(AuditLog)
    count_query = select(func.count(AuditLog.id))

    if table_name:
        query = query.where(AuditLog.table_name == table_name)
        count_query = count_query.where(AuditLog.table_name == table_name)

    total = (await db.execute(count_query)).scalar_one()

    query = query.order_by(AuditLog.changed_at.desc())
    query = query.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    logs = result.scalars().all()

    return PaginatedResponse(
        items=[
            {
                "id": log.id,
                "table_name": log.table_name,
                "record_id": str(log.record_id),
                "action": log.action,
                "old_data": log.old_data,
                "new_data": log.new_data,
                "changed_by": str(log.changed_by) if log.changed_by else None,
                "changed_at": log.changed_at.isoformat(),
            }
            for log in logs
        ],
        total=total,
        page=page,
        page_size=page_size,
        pages=(total + page_size - 1) // page_size if total > 0 else 0,
    )
