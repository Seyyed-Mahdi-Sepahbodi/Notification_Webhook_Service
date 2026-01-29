from __future__ import annotations

from typing import Any, Dict, Optional, Tuple

import httpx

from app.core.config import settings


class WebhookSendError(Exception):
    def __init__(self, message: str, response_code: int | None = None):
        super().__init__(message)
        self.response_code = response_code


async def send_webhook(
    *,
    url: str,
    headers: Optional[Dict[str, str]],
    payload: Dict[str, Any],
) -> Tuple[int, str]:
    """
    Sends webhook as HTTP POST with JSON body.
    Returns: (status_code, response_text_snippet)
    Raises: WebhookSendError on network error or non-2xx response.
    """
    timeout = httpx.Timeout(settings.request_timeout_seconds)

    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        try:
            resp = await client.post(url, json=payload, headers=headers or {})
        except httpx.TimeoutException:
            raise WebhookSendError("timeout")
        except httpx.RequestError as e:
            # DNS/connection/etc
            raise WebhookSendError(f"request_error: {str(e)}")

    status_code = resp.status_code
    # یک snippet کوتاه برای ذخیره در DB
    text_snippet = (resp.text or "")[:500]

    if 200 <= status_code < 300:
        return status_code, text_snippet

    # Non-2xx -> FAILED
    raise WebhookSendError(
        message=f"non_2xx_response: {status_code} body={text_snippet}",
        response_code=status_code,
    )
