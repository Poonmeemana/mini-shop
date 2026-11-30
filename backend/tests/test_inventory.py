"""Tests for inventory API endpoints."""

import uuid

import pytest
from tests.conftest import get_admin_headers, get_customer_headers


@pytest.fixture
async def product_with_inventory(app_client):
    """Create a category and product, return product_id."""
    headers = get_admin_headers()

    cat_resp = await app_client.post(
        "/api/categories",
        json={"name": f"InvCat-{uuid.uuid4().hex[:8]}"},
        headers=headers,
    )
    cat_id = cat_resp.json()["id"]

    prod_resp = await app_client.post(
        "/api/products",
        json={
            "name": f"InvProduct-{uuid.uuid4().hex[:8]}",
            "price": 50.0,
            "category_id": cat_id,
        },
        headers=headers,
    )
    return prod_resp.json()["id"]


@pytest.mark.asyncio
async def test_get_inventory(app_client, product_with_inventory):
    """Admin can view inventory."""
    headers = get_admin_headers()
    resp = await app_client.get(
        f"/api/inventory/{product_with_inventory}",
        headers=headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["quantity"] == 0
    assert data["reserved"] == 0
    assert data["available"] == 0


@pytest.mark.asyncio
async def test_restock(app_client, product_with_inventory):
    """Admin can restock a product."""
    headers = get_admin_headers()
    resp = await app_client.post(
        f"/api/inventory/{product_with_inventory}/restock",
        json={"quantity_change": 50, "notes": "New shipment"},
        headers=headers,
    )
    assert resp.status_code == 200
    assert resp.json()["quantity"] == 50
    assert resp.json()["available"] == 50


@pytest.mark.asyncio
async def test_restock_negative_rejected(app_client, product_with_inventory):
    """Cannot restock with negative quantity."""
    headers = get_admin_headers()
    resp = await app_client.post(
        f"/api/inventory/{product_with_inventory}/restock",
        json={"quantity_change": -5},
        headers=headers,
    )
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_adjust_stock(app_client, product_with_inventory):
    """Admin can adjust stock up and down."""
    headers = get_admin_headers()

    # First restock
    await app_client.post(
        f"/api/inventory/{product_with_inventory}/restock",
        json={"quantity_change": 20},
        headers=headers,
    )

    # Adjust down
    resp = await app_client.post(
        f"/api/inventory/{product_with_inventory}/adjust",
        json={"quantity_change": -5, "notes": "Damaged goods"},
        headers=headers,
    )
    assert resp.status_code == 200
    assert resp.json()["quantity"] == 15


@pytest.mark.asyncio
async def test_adjust_stock_below_zero_rejected(app_client, product_with_inventory):
    """Cannot adjust stock below zero."""
    headers = get_admin_headers()
    resp = await app_client.post(
        f"/api/inventory/{product_with_inventory}/adjust",
        json={"quantity_change": -100},
        headers=headers,
    )
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_stock_movements_recorded(app_client, product_with_inventory):
    """Stock movements are recorded after restock."""
    headers = get_admin_headers()

    await app_client.post(
        f"/api/inventory/{product_with_inventory}/restock",
        json={"quantity_change": 10, "notes": "Test restock"},
        headers=headers,
    )

    resp = await app_client.get(
        f"/api/inventory/{product_with_inventory}/movements",
        headers=headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] >= 1
    movements = data["items"]
    assert any(m["movement_type"] == "purchase" for m in movements)


@pytest.mark.asyncio
async def test_inventory_customer_access_denied(app_client, product_with_inventory):
    """Customer cannot access inventory endpoints."""
    headers = get_customer_headers()
    resp = await app_client.get(
        f"/api/inventory/{product_with_inventory}",
        headers=headers,
    )
    assert resp.status_code == 403
