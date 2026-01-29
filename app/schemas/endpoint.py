from __future__ import annotations

from datetime import datetime
from typing import Dict, Optional
from uuid import UUID

from pydantic import AnyUrl, BaseModel, Field, field_validator


class EndpointBase(BaseModel):
    url: AnyUrl = Field(..., description="Destination webhook URL")
    headers: Optional[Dict[str, str]] = Field(
        default=None,
        description="Optional custom headers to send with each webhook (e.g. Authorization)",
        examples=[{"Authorization": "Bearer token"}],
    )
    is_active: bool = Field(default=True, description="Whether this endpoint is active")

    @field_validator("headers")
    @classmethod
    def validate_headers(cls, v: Optional[Dict[str, str]]):
        if v is None:
            return v

        # جلوگیری از header های عجیب
        for k, val in v.items():
            if not isinstance(k, str) or not isinstance(val, str):
                raise ValueError("headers must be a dict of string:string")
            if not k.strip():
                raise ValueError("header keys must be non-empty strings")
            if len(k) > 200:
                raise ValueError("header key too long (max 200 chars)")
            if len(val) > 2000:
                raise ValueError("header value too long (max 2000 chars)")
        return v


class EndpointCreate(EndpointBase):
    pass


class EndpointUpdate(BaseModel):
    url: Optional[AnyUrl] = None
    headers: Optional[Dict[str, str]] = None
    is_active: Optional[bool] = None

    @field_validator("headers")
    @classmethod
    def validate_headers(cls, v: Optional[Dict[str, str]]):
        if v is None:
            return v
        for k, val in v.items():
            if not isinstance(k, str) or not isinstance(val, str):
                raise ValueError("headers must be a dict of string:string")
            if not k.strip():
                raise ValueError("header keys must be non-empty strings")
            if len(k) > 200:
                raise ValueError("header key too long (max 200 chars)")
            if len(val) > 2000:
                raise ValueError("header value too long (max 2000 chars)")
        return v


class EndpointOut(BaseModel):
    id: UUID
    url: str
    headers: Optional[Dict[str, str]]
    is_active: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class PaginatedEndpoints(BaseModel):
    items: list[EndpointOut]
    page: int
    size: int
    total: int
