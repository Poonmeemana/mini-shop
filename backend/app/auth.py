"""Authentication dependencies for FastAPI.

Better Auth issues JWTs on the frontend. The Next.js route handler
proxies requests to FastAPI, forwarding the JWT in the Authorization header.
FastAPI validates the JWT and extracts user info.
"""

from fastapi import Depends, HTTPException, Request, status
from jose import JWTError, jwt

from app.config import get_settings


async def get_current_user(request: Request) -> dict:
    """Extract and verify JWT from the Authorization header.

    Returns a dict with: id (UUID str), email, role, name.
    """
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid authorization header",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = auth_header.split(" ", 1)[1]
    settings = get_settings()

    try:
        payload = jwt.decode(
            token,
            settings.AUTH_SECRET,
            algorithms=["HS256"],
        )
    except JWTError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid token: {e}",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token missing subject claim",
        )

    # Set user context for audit logging
    from app.database import current_user_id_var
    current_user_id_var.set(user_id)

    return {
        "id": user_id,
        "email": payload.get("email", ""),
        "role": payload.get("role", "customer"),
        "name": payload.get("name", ""),
    }


async def require_admin(user: dict = Depends(get_current_user)) -> dict:
    """Require the current user to have admin role."""
    if user.get("role") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )
    return user


async def optional_user(request: Request) -> dict | None:
    """Optionally extract user from JWT. Returns None if no token."""
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        return None
    try:
        return await get_current_user(request)
    except HTTPException:
        return None
