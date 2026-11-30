"""Concurrency tests for order placement.

These tests verify that the system prevents overselling under concurrent load.
They use multiple concurrent database connections to simulate real-world conditions.
"""

import asyncio
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine


@pytest.mark.asyncio
async def test_concurrent_orders_no_overselling(setup_database, database_url):
    """Multiple concurrent orders for the same product must not oversell.

    Creates a product with exactly 5 units, then fires 10 concurrent orders
    each requesting 1 unit. Exactly 5 should succeed and 5 should fail.
    """
    engine = create_async_engine(database_url, echo=False, pool_size=20)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    # Setup: create category, product, and stock
    async with factory() as session:
        await session.execute(text("SET search_path TO app, public"))

        # Create category
        cat_id = uuid.uuid4()
        await session.execute(text("""
            INSERT INTO app.categories (id, name, slug)
            VALUES (:id, :name, :slug)
        """), {"id": str(cat_id), "name": f"ConcTest-{uuid.uuid4().hex[:6]}", "slug": f"conctest-{uuid.uuid4().hex[:6]}"})

        # Create product
        prod_id = uuid.uuid4()
        await session.execute(text("""
            INSERT INTO app.products (id, name, slug, price, category_id)
            VALUES (:id, :name, :slug, 50.00, :cat_id)
        """), {"id": str(prod_id), "name": f"ConcProduct-{uuid.uuid4().hex[:6]}", "slug": f"concprod-{uuid.uuid4().hex[:6]}", "cat_id": str(cat_id)})

        # Create inventory with exactly 5 units
        await session.execute(text("""
            INSERT INTO app.inventory (product_id, quantity, reserved)
            VALUES (:prod_id, 5, 0)
        """), {"prod_id": str(prod_id)})

        await session.commit()

    # Fire 10 concurrent order attempts
    user_id = uuid.uuid4()
    results = []

    async def attempt_order(index: int):
        """Attempt to place an order in its own session/transaction."""
        async with factory() as session:
            try:
                await session.execute(text("SET search_path TO app, public"))
                key = uuid.uuid4()
                items = f'[{{"product_id": "{prod_id}", "quantity": 1}}]'

                result = await session.execute(
                    text("SELECT app.place_order(:uid, :key, :items::jsonb, NULL, NULL)"),
                    {"uid": str(user_id), "key": str(key), "items": items},
                )
                order_id = result.scalar_one()
                await session.commit()
                return ("success", order_id)
            except Exception as e:
                await session.rollback()
                return ("failed", str(e))

    # Run all 10 concurrently
    tasks = [attempt_order(i) for i in range(10)]
    results = await asyncio.gather(*tasks)

    successes = [r for r in results if r[0] == "success"]
    failures = [r for r in results if r[0] == "failed"]

    # Exactly 5 should succeed (we had 5 units)
    assert len(successes) == 5, f"Expected 5 successes, got {len(successes)}. Results: {results}"
    assert len(failures) == 5, f"Expected 5 failures, got {len(failures)}"

    # Verify inventory state: quantity=5, reserved=5, available=0
    async with factory() as session:
        await session.execute(text("SET search_path TO app, public"))
        inv = await session.execute(text("""
            SELECT quantity, reserved FROM app.inventory WHERE product_id = :pid
        """), {"pid": str(prod_id)})
        row = inv.one()
        assert row[0] == 5, f"quantity should be 5, got {row[0]}"
        assert row[1] == 5, f"reserved should be 5, got {row[1]}"

    # Verify stock movements: exactly 5 reservation movements
    async with factory() as session:
        await session.execute(text("SET search_path TO app, public"))
        movements = await session.execute(text("""
            SELECT count(*) FROM app.stock_movements
            WHERE product_id = :pid AND movement_type = 'reservation'
        """), {"pid": str(prod_id)})
        count = movements.scalar_one()
        assert count == 5, f"Expected 5 reservation movements, got {count}"

    await engine.dispose()


@pytest.mark.asyncio
async def test_concurrent_cancel_and_order(setup_database, database_url):
    """Concurrent cancel + new order should not create inconsistencies."""
    engine = create_async_engine(database_url, echo=False, pool_size=20)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    # Setup
    async with factory() as session:
        await session.execute(text("SET search_path TO app, public"))

        cat_id = uuid.uuid4()
        await session.execute(text("""
            INSERT INTO app.categories (id, name, slug) VALUES (:id, :name, :slug)
        """), {"id": str(cat_id), "name": f"CC-{uuid.uuid4().hex[:6]}", "slug": f"cc-{uuid.uuid4().hex[:6]}"})

        prod_id = uuid.uuid4()
        await session.execute(text("""
            INSERT INTO app.products (id, name, slug, price, category_id)
            VALUES (:id, :name, :slug, 25.00, :cat_id)
        """), {"id": str(prod_id), "name": f"CC-Prod-{uuid.uuid4().hex[:6]}", "slug": f"cc-prod-{uuid.uuid4().hex[:6]}", "cat_id": str(cat_id)})

        await session.execute(text("""
            INSERT INTO app.inventory (product_id, quantity, reserved) VALUES (:pid, 2, 0)
        """), {"pid": str(prod_id)})

        await session.commit()

    # Place an order for 2 units (uses all stock)
    user_id = uuid.uuid4()
    async with factory() as session:
        await session.execute(text("SET search_path TO app, public"))
        order_key = uuid.uuid4()
        items = f'[{{"product_id": "{prod_id}", "quantity": 2}}]'
        result = await session.execute(
            text("SELECT app.place_order(:uid, :key, :items::jsonb, NULL, NULL)"),
            {"uid": str(user_id), "key": str(order_key), "items": items},
        )
        order_id = result.scalar_one()
        await session.commit()

    # Concurrently: cancel that order AND try to place a new one for 2 units
    async def cancel():
        async with factory() as session:
            try:
                await session.execute(text("SET search_path TO app, public"))
                await session.execute(
                    text("SELECT app.cancel_order(:oid, 'concurrent test')"),
                    {"oid": str(order_id)},
                )
                await session.commit()
                return "cancelled"
            except Exception as e:
                await session.rollback()
                return f"cancel_failed: {e}"

    async def new_order():
        async with factory() as session:
            try:
                await session.execute(text("SET search_path TO app, public"))
                new_key = uuid.uuid4()
                items = f'[{{"product_id": "{prod_id}", "quantity": 2}}]'
                result = await session.execute(
                    text("SELECT app.place_order(:uid, :key, :items::jsonb, NULL, NULL)"),
                    {"uid": str(user_id), "key": str(new_key), "items": items},
                )
                await session.commit()
                return "ordered"
            except Exception as e:
                await session.rollback()
                return f"order_failed: {e}"

    results = await asyncio.gather(cancel(), new_order())

    # Verify inventory consistency: quantity >= reserved >= 0
    async with factory() as session:
        await session.execute(text("SET search_path TO app, public"))
        inv = await session.execute(text("""
            SELECT quantity, reserved FROM app.inventory WHERE product_id = :pid
        """), {"pid": str(prod_id)})
        row = inv.one()
        assert row[0] >= 0, f"quantity should be >= 0, got {row[0]}"
        assert row[1] >= 0, f"reserved should be >= 0, got {row[1]}"
        assert row[0] >= row[1], f"quantity ({row[0]}) should be >= reserved ({row[1]})"

    await engine.dispose()
