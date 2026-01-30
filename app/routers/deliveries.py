from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, Query, status
from app.core.security import verify_api_key
from app.core.rate_limit import rate_limit_dependency
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import DeliveryAttempt, DeliveryStatus
from app.db.session import get_db
from app.services.delivery_service import process_event_deliveries

# router = APIRouter(prefix="/deliveries", tags=["deliveries"], dependencies=[Depends(verify_api_key), Depends(rate_limit_dependency)])
router = APIRouter(prefix="/deliveries", tags=["deliveries"], dependencies=[Depends(verify_api_key)])
log = structlog.get_logger("retry")


@router.post("/retry-due", status_code=status.HTTP_200_OK)
async def retry_due_deliveries(
    limit: int = Query(100, ge=1, le=1000, description="Max number of due deliveries to retry in this run"),
    db: AsyncSession = Depends(get_db),
):
    """
    Finds FAILED deliveries that are due (next_retry_at <= now) and retries them.

    Designed to be called by cron / scheduler.
    """
    now = datetime.now(timezone.utc)

    due = (
        await db.execute(
            select(DeliveryAttempt)
            .where(DeliveryAttempt.status == DeliveryStatus.FAILED)
            .where(DeliveryAttempt.next_retry_at.is_not(None))
            .where(DeliveryAttempt.next_retry_at <= now)
            .order_by(DeliveryAttempt.next_retry_at.asc())
            .limit(limit)
        )
    ).scalars().all()

    if not due:
        return {"retried": 0}

    # اینجا برای هر event_id جداگانه process کنیم تا دوباره payload رو بخونه
    # (اگر یک event چند delivery due داشته باشه، بهتره یکبار process شه)
    event_ids: set[UUID] = {d.event_id for d in due}

    total_processed = 0
    for eid in event_ids:
        # قبل از پردازش، status due ها رو برگردون PENDING تا process_event_deliveries آنها را بفرستد
        for d in due:
            if d.event_id == eid:
                d.status = DeliveryStatus.PENDING
        await db.commit()

        processed = await process_event_deliveries(db=db, event_id=eid)
        total_processed += processed

    log.info("retry_due_run", retried=total_processed, events=len(event_ids))
    return {"retried": total_processed, "events": len(event_ids)}
