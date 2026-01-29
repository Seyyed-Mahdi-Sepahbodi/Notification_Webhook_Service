from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class EventCreateResponse(BaseModel):
    event_id: UUID = Field(..., description="Created event id")
    deliveries_created: int = Field(..., description="Number of delivery attempts created")


class EventOut(BaseModel):
    id: UUID
    name: str
    payload: Dict[str, Any]
    idempotency_key: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True
