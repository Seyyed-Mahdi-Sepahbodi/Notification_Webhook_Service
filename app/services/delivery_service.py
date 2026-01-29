from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import DeliveryAttempt, DeliveryStatus, Endpoint, Event


async def create_event_and_deliveries(
    *,
    db: AsyncSession,
    event_name: str,
    payload: dict,
    idempotency_key: str | None = None,
) -> tuple[Event, int]:
    """
    Creates an Event and DeliveryAttempt rows for all active endpoints.

    Returns: (event, deliveries_created_count)
    """
    event = Event(name=event_name, payload=payload, idempotency_key=idempotency_key)
    db.add(event)
    await db.flush()  # event.id available without commit

    # Fetch active endpoints
    endpoints = (await db.execute(select(Endpoint).where(Endpoint.is_active.is_(True)))).scalars().all()

    deliveries = [
        DeliveryAttempt(
            event_id=event.id,
            endpoint_id=ep.id,
            status=DeliveryStatus.PENDING,
            tries=0,
        )
        for ep in endpoints
    ]

    if deliveries:
        db.add_all(deliveries)

    # Commit once
    await db.commit()
    await db.refresh(event)

    return event, len(deliveries)
