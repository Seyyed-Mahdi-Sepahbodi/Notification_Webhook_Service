from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from app.core.security import verify_api_key
from app.core.rate_limit import rate_limit_dependency
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Endpoint
from app.db.session import get_db
from app.schemas.endpoint import (
    EndpointCreate,
    EndpointOut,
    EndpointUpdate,
    PaginatedEndpoints,
)

# router = APIRouter(prefix="/endpoints", tags=["endpoints"], dependencies=[Depends(verify_api_key), Depends(rate_limit_dependency)])
router = APIRouter(prefix="/endpoints", tags=["endpoints"], dependencies=[Depends(verify_api_key)])


@router.post("", response_model=EndpointOut, status_code=status.HTTP_201_CREATED)
async def create_endpoint(payload: EndpointCreate, db: AsyncSession = Depends(get_db)):
    endpoint = Endpoint(
        url=str(payload.url),
        headers=payload.headers,
        is_active=payload.is_active,
    )
    db.add(endpoint)
    await db.commit()
    await db.refresh(endpoint)
    return endpoint


@router.get("", response_model=PaginatedEndpoints)
async def list_endpoints(
    page: int = Query(1, ge=1, description="Page number (starts from 1)"),
    size: int = Query(20, ge=1, le=100, description="Page size (max 100)"),
    q: str | None = Query(None, description="Search in URL (case-insensitive)"),
    is_active: bool | None = Query(None, description="Filter by is_active"),
    db: AsyncSession = Depends(get_db),
):
    filters = []

    if q:
        filters.append(Endpoint.url.ilike(f"%{q.strip()}%"))

    if is_active is not None:
        filters.append(Endpoint.is_active.is_(is_active))

    # total count
    count_stmt = select(func.count(Endpoint.id))
    if filters:
        count_stmt = count_stmt.where(*filters)

    total = (await db.execute(count_stmt)).scalar_one()

    stmt = select(Endpoint)
    if filters:
        stmt = stmt.where(*filters)

    stmt = stmt.order_by(Endpoint.created_at.desc()).offset((page - 1) * size).limit(size)

    result = await db.execute(stmt)
    items = result.scalars().all()

    return PaginatedEndpoints(items=items, page=page, size=size, total=total)


@router.get("/{endpoint_id}", response_model=EndpointOut)
async def get_endpoint(endpoint_id: UUID, db: AsyncSession = Depends(get_db)):
    stmt = select(Endpoint).where(Endpoint.id == endpoint_id)
    endpoint = (await db.execute(stmt)).scalar_one_or_none()

    if not endpoint:
        raise HTTPException(status_code=404, detail="Endpoint not found")

    return endpoint


@router.put("/{endpoint_id}", response_model=EndpointOut)
async def update_endpoint(endpoint_id: UUID, payload: EndpointUpdate, db: AsyncSession = Depends(get_db)):
    stmt = select(Endpoint).where(Endpoint.id == endpoint_id)
    endpoint = (await db.execute(stmt)).scalar_one_or_none()

    if not endpoint:
        raise HTTPException(status_code=404, detail="Endpoint not found")

    if payload.url is not None:
        endpoint.url = str(payload.url)
    if payload.headers is not None:
        endpoint.headers = payload.headers
    if payload.is_active is not None:
        endpoint.is_active = payload.is_active

    await db.commit()
    await db.refresh(endpoint)
    return endpoint


@router.delete("/{endpoint_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_endpoint(endpoint_id: UUID, db: AsyncSession = Depends(get_db)):
    stmt = select(Endpoint).where(Endpoint.id == endpoint_id)
    endpoint = (await db.execute(stmt)).scalar_one_or_none()

    if not endpoint:
        raise HTTPException(status_code=404, detail="Endpoint not found")

    # Soft delete: فقط غیرفعال کن
    endpoint.is_active = False
    await db.commit()
    return None
