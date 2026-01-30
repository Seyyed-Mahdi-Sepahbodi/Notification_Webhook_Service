from __future__ import annotations

from typing import Any, Dict

import structlog
from fastapi import APIRouter, BackgroundTasks, Body, Depends, Header, HTTPException, status, Query
from app.core.security import verify_api_key
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db, SessionLocal
from app.schemas.event import EventCreateResponse
from app.services.delivery_service import create_event_and_deliveries, process_event_deliveries
from app.db.models import DeliveryAttempt
from app.schemas.delivery import DeliveryOut, PaginatedDeliveries
from uuid import UUID


router = APIRouter(prefix="/events", tags=["events"], dependencies=[Depends(verify_api_key)])

log = structlog.get_logger("events")


async def process_event_in_background(event_id: UUID) -> None:
    async with SessionLocal() as db:
        await process_event_deliveries(db=db, event_id=event_id)


@router.post("/{event_name}", response_model=EventCreateResponse, status_code=status.HTTP_201_CREATED)
async def ingest_event(
    event_name: str,
    background_tasks: BackgroundTasks,
    payload: Dict[str, Any] = Body(..., description="Event payload (any JSON object)"),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
):
    # event_name basic guard (optional but good)
    if len(event_name) > 200:
        raise HTTPException(status_code=422, detail="event_name too long (max 200 chars)")

    event, deliveries_created = await create_event_and_deliveries(
        db=db,
        event_name=event_name,
        payload=payload,
        idempotency_key=idempotency_key,
    )

    # Trigger background processing (stub for now)
    background_tasks.add_task(process_event_in_background, event.id)

    return EventCreateResponse(event_id=event.id, deliveries_created=deliveries_created)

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
