from __future__ import annotations

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel

from app.db.models import DeliveryStatus


class DeliveryOut(BaseModel):
    id: UUID
    endpoint_id: UUID
    event_id: UUID
    status: DeliveryStatus
    tries: int
    next_retry_at: Optional[datetime]
    response_code: Optional[int]
    last_error: Optional[str]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class PaginatedDeliveries(BaseModel):
    items: list[DeliveryOut]
    page: int
    size: int
    total: int
