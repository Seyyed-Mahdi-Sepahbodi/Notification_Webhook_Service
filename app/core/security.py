from __future__ import annotations

from fastapi import Depends, Header, HTTPException, status

from app.core.config import settings

async def verify_api_key(x_api_key: str | None = Header(default=None, alias="X-API-Key")) -> None:
    """
    Simple API Key authentication via header: X-API-Key
    """
    if not x_api_key or x_api_key != settings.api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API Key",
        )