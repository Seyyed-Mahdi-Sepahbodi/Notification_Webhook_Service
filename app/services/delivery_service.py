from __future__ import annotations

from datetime import datetime, timezone, timedelta

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

import structlog

from app.db.models import DeliveryAttempt, DeliveryStatus, Endpoint, Event
from app.services.webhook_sender import WebhookSendError, send_webhook

from app.core.config import settings

log = structlog.get_logger("delivery")

async def create_event_and_deliveries(
    *,
    db: AsyncSession,
    event_name: str,
    payload: dict,
    idempotency_key: str | None = None,
) -> tuple[Event, int, bool]:
    """
    Creates an Event and DeliveryAttempt rows for all active endpoints.

    If idempotency_key is provided and an event already exists for (event_name, idempotency_key),
    returns the existing event and DOES NOT create new deliveries.

    Returns: (event, deliveries_created_count, is_duplicate)
    """
    if idempotency_key:
        existing = (
            await db.execute(
                select(Event).where(
                    Event.name == event_name,
                    Event.idempotency_key == idempotency_key,
                )
            )
        ).scalar_one_or_none()

        if existing:
            # count existing deliveries for response
            total_deliveries = (
                await db.execute(
                    select(func.count(DeliveryAttempt.id)).where(DeliveryAttempt.event_id == existing.id)
                )
            ).scalar_one()
            return existing, int(total_deliveries), True

    # Create new event
    event = Event(name=event_name, payload=payload, idempotency_key=idempotency_key)
    db.add(event)
    await db.flush()  # event.id available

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

    await db.commit()
    await db.refresh(event)

    return event, len(deliveries), False

def compute_next_retry_at(*, tries: int):
    """
    tries is 1-based after increment.
    Example:
      BACKOFF_MINUTES = [1,5,15]
      tries=1 -> now+1m
      tries=2 -> now+5m
    If tries exceeds backoff list, use last value.
    """
    backoffs = settings.backoff_minutes
    if not backoffs:
        return None

    idx = min(tries - 1, len(backoffs) - 1)
    minutes = backoffs[idx]
    return datetime.now(timezone.utc) + timedelta(minutes=minutes)

async def process_event_deliveries(*, db: AsyncSession, event_id) -> int:
    """
    Processes all PENDING deliveries for given event_id.
    Returns: number of processed deliveries.
    """
    # event را بگیر
    event = (await db.execute(select(Event).where(Event.id == event_id))).scalar_one_or_none()
    if not event:
        log.warning("event_not_found", event_id=str(event_id))
        return 0

    # delivery های pending این event
    deliveries = (
        await db.execute(
            select(DeliveryAttempt)
            .where(DeliveryAttempt.event_id == event_id)
            .where(DeliveryAttempt.status == DeliveryStatus.PENDING)
        )
    ).scalars().all()

    if not deliveries:
        return 0

    processed = 0

    for d in deliveries:
        # endpoint مربوطه را بگیر
        endpoint = (await db.execute(select(Endpoint).where(Endpoint.id == d.endpoint_id))).scalar_one()

        # اگر endpoint غیرفعال شد، این delivery را fail کن
        if not endpoint.is_active:
            d.status = DeliveryStatus.FAILED
            d.last_error = "endpoint_inactive"
            d.next_retry_at = None
            d.updated_at = datetime.now(timezone.utc)
            processed += 1
            continue

        # ارسال
        d.tries += 1
        try:
            status_code, _ = await send_webhook(
                url=endpoint.url,
                headers=endpoint.headers,
                payload=event.payload,
            )
            d.status = DeliveryStatus.SUCCESS
            d.response_code = status_code
            d.last_error = None
            d.next_retry_at = None
        except WebhookSendError as e:
            d.status = DeliveryStatus.FAILED
            d.response_code = e.response_code
            d.last_error = str(e)[:1000]

            # Retry schedule
            if d.tries < settings.max_retries:
                d.next_retry_at = compute_next_retry_at(tries=d.tries)
            else:
                d.next_retry_at = None
        finally:
            d.updated_at = datetime.now(timezone.utc)
            processed += 1

    await db.commit()
    return processed
