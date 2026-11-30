"""Tests for product API endpoints."""

import pytest
from tests.conftest import get_admin_headers, get_customer_headers


@pytest.fixture
async def category_id(app_client):
    """Create a category and return its ID."""
    resp = await app_client.post(
        "/api/categories",
        json={"name": "TestProductsCat"},
        headers=get_admin_headers(),
    )
    return resp.json()["id"]


@pytest.mark.asyncio
async def test_create_product(app_client, category_id):
    """Admin can create a product."""
    headers = get_admin_headers()
    resp = await app_client.post(
        "/api/products",
        json={
            "name": "Laptop Pro",
            "description": "A powerful laptop",
            "price": 1299.99,
            "category_id": category_id,
        },
        headers=headers,
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "Laptop Pro"
    assert data["slug"] == "laptop-pro"
    assert float(data["price"]) == 1299.99
    # Inventory should be auto-created
    assert data["inventory"] is not None
    assert data["inventory"]["quantity"] == 0


@pytest.mark.asyncio
async def test_create_product_unauthorized(app_client, category_id):
    """Customer cannot create products."""
    resp = await app_client.post(
        "/api/products",
        json={
            "name": "Nope",
            "price": 10.0,
            "category_id": category_id,
        },
        headers=get_customer_headers(),
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_create_product_invalid_price(app_client, category_id):
    """Cannot create product with zero or negative price."""
    headers = get_admin_headers()
    resp = await app_client.post(
        "/api/products",
        json={
            "name": "Bad Price",
            "price": -10.0,
            "category_id": category_id,
        },
        headers=headers,
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_list_products(app_client, category_id):
    """List products returns paginated results."""
    headers = get_admin_headers()
    await app_client.post(
        "/api/products",
        json={"name": "ListTest Product", "price": 50.0, "category_id": category_id},
        headers=headers,
    )

    resp = await app_client.get("/api/products")
    assert resp.status_code == 200
    data = resp.json()
    assert "items" in data
    assert "total" in data


@pytest.mark.asyncio
async def test_get_product_by_id(app_client, category_id):
    """Get product details by ID."""
    headers = get_admin_headers()
    create_resp = await app_client.post(
        "/api/products",
        json={"name": "Detail Product", "price": 75.0, "category_id": category_id},
        headers=headers,
    )
    prod_id = create_resp.json()["id"]

    resp = await app_client.get(f"/api/products/{prod_id}")
    assert resp.status_code == 200
    assert resp.json()["name"] == "Detail Product"


@pytest.mark.asyncio
async def test_update_product(app_client, category_id):
    """Admin can update a product."""
    headers = get_admin_headers()
    create_resp = await app_client.post(
        "/api/products",
        json={"name": "Update Me", "price": 100.0, "category_id": category_id},
        headers=headers,
    )
    prod_id = create_resp.json()["id"]

    resp = await app_client.patch(
        f"/api/products/{prod_id}",
        json={"price": 150.0},
        headers=headers,
    )
    assert resp.status_code == 200
    assert float(resp.json()["price"]) == 150.0


@pytest.mark.asyncio
async def test_search_products(app_client, category_id):
    """Search products by name."""
    headers = get_admin_headers()
    await app_client.post(
        "/api/products",
        json={"name": "Searchable Widget", "price": 25.0, "category_id": category_id},
        headers=headers,
    )

    resp = await app_client.get("/api/products?search=Searchable")
    assert resp.status_code == 200
    items = resp.json()["items"]
    assert any("Searchable" in item["name"] for item in items)
