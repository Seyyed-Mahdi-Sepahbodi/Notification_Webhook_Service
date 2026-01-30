from __future__ import annotations

from typing import Any, Dict

import structlog
from fastapi import APIRouter, BackgroundTasks, Body, Depends, Header, HTTPException, status, Query, Response
from app.core.security import verify_api_key
from app.core.rate_limit import rate_limit_dependency
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db, SessionLocal
from app.schemas.event import EventCreateResponse
from app.services.delivery_service import create_event_and_deliveries, process_event_deliveries
from app.db.models import DeliveryAttempt
from app.schemas.delivery import DeliveryOut, PaginatedDeliveries
from uuid import UUID


# router = APIRouter(prefix="/events", tags=["events"], dependencies=[Depends(verify_api_key), Depends(rate_limit_dependency)])
router = APIRouter(prefix="/events", tags=["events"], dependencies=[Depends(verify_api_key)])

log = structlog.get_logger("events")


async def process_event_in_background(event_id: UUID) -> None:
    async with SessionLocal() as db:
        await process_event_deliveries(db=db, event_id=event_id)


@router.post("/{event_name}", response_model=EventCreateResponse)
async def ingest_event(
    event_name: str,
    background_tasks: BackgroundTasks,
    response: Response,
    payload: Dict[str, Any] = Body(..., description="Event payload (any JSON object)"),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
):
    if len(event_name) > 200:
        raise HTTPException(status_code=422, detail="event_name too long (max 200 chars)")

    event, deliveries_count, is_duplicate = await create_event_and_deliveries(
        db=db,
        event_name=event_name,
        payload=payload,
        idempotency_key=idempotency_key,
    )

    if is_duplicate:
        # No new background send triggered; already created before
        response.status_code = status.HTTP_200_OK
        return EventCreateResponse(event_id=event.id, deliveries_created=deliveries_count)

    # New event -> send in background
    response.status_code = status.HTTP_201_CREATED
    background_tasks.add_task(process_event_in_background, event.id)

    return EventCreateResponse(event_id=event.id, deliveries_created=deliveries_count)


@router.get("/{event_id}/deliveries", response_model=PaginatedDeliveries)
async def get_event_deliveries(
    event_id: UUID,
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    # total
    count_stmt = select(func.count(DeliveryAttempt.id)).where(DeliveryAttempt.event_id == event_id)
    total = (await db.execute(count_stmt)).scalar_one()

    stmt = (
        select(DeliveryAttempt)
        .where(DeliveryAttempt.event_id == event_id)
        .order_by(DeliveryAttempt.created_at.asc())
        .offset((page - 1) * size)
        .limit(size)
    )
    items = (await db.execute(stmt)).scalars().all()

    return PaginatedDeliveries(items=items, page=page, size=size, total=total)
