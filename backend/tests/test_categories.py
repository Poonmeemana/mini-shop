"""Tests for category API endpoints."""

import pytest
from tests.conftest import get_admin_headers, get_customer_headers


@pytest.mark.asyncio
async def test_create_category(app_client):
    """Admin can create a category."""
    resp = await app_client.post(
        "/api/categories",
        json={"name": "Electronics", "description": "Electronic devices"},
        headers=get_admin_headers(),
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "Electronics"
    assert data["slug"] == "electronics"
    assert data["is_active"] is True


@pytest.mark.asyncio
async def test_create_category_unauthorized(app_client):
    """Customer cannot create a category."""
    resp = await app_client.post(
        "/api/categories",
        json={"name": "Nope"},
        headers=get_customer_headers(),
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_create_category_no_auth(app_client):
    """Unauthenticated request is rejected."""
    resp = await app_client.post(
        "/api/categories",
        json={"name": "Nope"},
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_list_categories(app_client):
    """List categories returns paginated results."""
    headers = get_admin_headers()
    # Create a category first
    await app_client.post(
        "/api/categories",
        json={"name": "Books"},
        headers=headers,
    )

    resp = await app_client.get("/api/categories")
    assert resp.status_code == 200
    data = resp.json()
    assert "items" in data
    assert "total" in data
    assert "page" in data


@pytest.mark.asyncio
async def test_get_category_by_id(app_client):
    """Get a single category by ID."""
    headers = get_admin_headers()
    create_resp = await app_client.post(
        "/api/categories",
        json={"name": "Clothing"},
        headers=headers,
    )
    cat_id = create_resp.json()["id"]

    resp = await app_client.get(f"/api/categories/{cat_id}")
    assert resp.status_code == 200
    assert resp.json()["name"] == "Clothing"


@pytest.mark.asyncio
async def test_get_category_not_found(app_client):
    """404 for non-existent category."""
    resp = await app_client.get("/api/categories/00000000-0000-0000-0000-000000000099")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_update_category(app_client):
    """Admin can update a category."""
    headers = get_admin_headers()
    create_resp = await app_client.post(
        "/api/categories",
        json={"name": "Sports"},
        headers=headers,
    )
    cat_id = create_resp.json()["id"]

    resp = await app_client.patch(
        f"/api/categories/{cat_id}",
        json={"description": "Sports equipment"},
        headers=headers,
    )
    assert resp.status_code == 200
    assert resp.json()["description"] == "Sports equipment"


@pytest.mark.asyncio
async def test_duplicate_category_slug(app_client):
    """Cannot create category with duplicate slug."""
    headers = get_admin_headers()
    await app_client.post(
        "/api/categories",
        json={"name": "UniqueCategory"},
        headers=headers,
    )
    resp = await app_client.post(
        "/api/categories",
        json={"name": "UniqueCategory"},
        headers=headers,
    )
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_delete_category(app_client):
    """Soft-delete deactivates category."""
    headers = get_admin_headers()
    create_resp = await app_client.post(
        "/api/categories",
        json={"name": "ToDelete"},
        headers=headers,
    )
    cat_id = create_resp.json()["id"]

    resp = await app_client.delete(f"/api/categories/{cat_id}", headers=headers)
    assert resp.status_code == 200

    # Verify it's inactive (won't show in active_only=True list)
    get_resp = await app_client.get(f"/api/categories/{cat_id}")
    assert get_resp.json()["is_active"] is False
