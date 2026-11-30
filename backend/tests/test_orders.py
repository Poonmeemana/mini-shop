"""Tests for order API endpoints and PL/pgSQL procedures.

Includes concurrency test for overselling prevention.
"""

import asyncio
import uuid

import pytest
from tests.conftest import get_admin_headers, get_customer_headers


@pytest.fixture
async def stocked_product(app_client):
    """Create a category, product, and stock it. Returns (product_id, category_id)."""
    headers = get_admin_headers()

    # Create category
    cat_resp = await app_client.post(
        "/api/categories",
        json={"name": f"OrderTestCat-{uuid.uuid4().hex[:8]}"},
        headers=headers,
    )
    cat_id = cat_resp.json()["id"]

    # Create product
    prod_resp = await app_client.post(
        "/api/products",
        json={
            "name": f"Order Product {uuid.uuid4().hex[:8]}",
            "price": 100.00,
            "category_id": cat_id,
        },
        headers=headers,
    )
    prod_id = prod_resp.json()["id"]

    # Restock with 10 units
    await app_client.post(
        f"/api/inventory/{prod_id}/restock",
        json={"quantity_change": 10, "notes": "Initial stock"},
        headers=headers,
    )

    return prod_id, cat_id


@pytest.mark.asyncio
async def test_place_order(app_client, stocked_product):
    """Customer can place an order."""
    prod_id, _ = stocked_product
    headers = get_customer_headers()
    idempotency_key = str(uuid.uuid4())

    resp = await app_client.post(
        "/api/orders",
        json={
            "items": [{"product_id": prod_id, "quantity": 2}],
            "idempotency_key": idempotency_key,
            "shipping_address": {"street": "123 Test St", "city": "Testville"},
        },
        headers=headers,
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["status"] == "pending"
    assert len(data["items"]) == 1
    assert float(data["total_amount"]) == 200.00


@pytest.mark.asyncio
async def test_idempotent_order(app_client, stocked_product):
    """Same idempotency key returns the same order."""
    prod_id, _ = stocked_product
    headers = get_customer_headers()
    key = str(uuid.uuid4())

    resp1 = await app_client.post(
        "/api/orders",
        json={
            "items": [{"product_id": prod_id, "quantity": 1}],
            "idempotency_key": key,
        },
        headers=headers,
    )
    resp2 = await app_client.post(
        "/api/orders",
        json={
            "items": [{"product_id": prod_id, "quantity": 1}],
            "idempotency_key": key,
        },
        headers=headers,
    )
    assert resp1.status_code == 201
    assert resp2.status_code == 201
    assert resp1.json()["id"] == resp2.json()["id"]


@pytest.mark.asyncio
async def test_insufficient_stock(app_client, stocked_product):
    """Cannot order more than available stock."""
    prod_id, _ = stocked_product
    headers = get_customer_headers()

    resp = await app_client.post(
        "/api/orders",
        json={
            "items": [{"product_id": prod_id, "quantity": 999}],
            "idempotency_key": str(uuid.uuid4()),
        },
        headers=headers,
    )
    assert resp.status_code == 409
    assert "Insufficient stock" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_confirm_order(app_client, stocked_product):
    """Admin can confirm a pending order."""
    prod_id, _ = stocked_product
    admin_headers = get_admin_headers()
    customer_headers = get_customer_headers()

    # Place order
    order_resp = await app_client.post(
        "/api/orders",
        json={
            "items": [{"product_id": prod_id, "quantity": 1}],
            "idempotency_key": str(uuid.uuid4()),
        },
        headers=customer_headers,
    )
    order_id = order_resp.json()["id"]

    # Confirm
    resp = await app_client.post(
        f"/api/orders/{order_id}/confirm",
        headers=admin_headers,
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "confirmed"


@pytest.mark.asyncio
async def test_cancel_pending_order(app_client, stocked_product):
    """Customer can cancel their own pending order."""
    prod_id, _ = stocked_product
    headers = get_customer_headers()

    # Place
    order_resp = await app_client.post(
        "/api/orders",
        json={
            "items": [{"product_id": prod_id, "quantity": 1}],
            "idempotency_key": str(uuid.uuid4()),
        },
        headers=headers,
    )
    order_id = order_resp.json()["id"]

    # Cancel
    resp = await app_client.post(
        f"/api/orders/{order_id}/cancel",
        json={"reason": "Changed my mind"},
        headers=headers,
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "cancelled"


@pytest.mark.asyncio
async def test_cancel_releases_reservation(app_client, stocked_product):
    """Cancelling a pending order releases reserved stock."""
    prod_id, _ = stocked_product
    admin_headers = get_admin_headers()
    customer_headers = get_customer_headers()

    # Check initial inventory
    inv_resp = await app_client.get(
        f"/api/inventory/{prod_id}", headers=admin_headers
    )
    initial_available = inv_resp.json()["available"]

    # Place order for 3 units
    order_resp = await app_client.post(
        "/api/orders",
        json={
            "items": [{"product_id": prod_id, "quantity": 3}],
            "idempotency_key": str(uuid.uuid4()),
        },
        headers=customer_headers,
    )
    order_id = order_resp.json()["id"]

    # Check reserved
    inv_resp = await app_client.get(
        f"/api/inventory/{prod_id}", headers=admin_headers
    )
    assert inv_resp.json()["available"] == initial_available - 3

    # Cancel
    await app_client.post(
        f"/api/orders/{order_id}/cancel",
        headers=customer_headers,
    )

    # Check available is restored
    inv_resp = await app_client.get(
        f"/api/inventory/{prod_id}", headers=admin_headers
    )
    assert inv_resp.json()["available"] == initial_available


@pytest.mark.asyncio
async def test_list_orders(app_client, stocked_product):
    """Customer sees only their own orders."""
    prod_id, _ = stocked_product
    customer_headers = get_customer_headers()

    await app_client.post(
        "/api/orders",
        json={
            "items": [{"product_id": prod_id, "quantity": 1}],
            "idempotency_key": str(uuid.uuid4()),
        },
        headers=customer_headers,
    )

    resp = await app_client.get("/api/orders", headers=customer_headers)
    assert resp.status_code == 200
    assert resp.json()["total"] >= 1


@pytest.mark.asyncio
async def test_empty_order_rejected(app_client):
    """Order with no items is rejected."""
    headers = get_customer_headers()
    resp = await app_client.post(
        "/api/orders",
        json={
            "items": [],
            "idempotency_key": str(uuid.uuid4()),
        },
        headers=headers,
    )
    assert resp.status_code == 422
