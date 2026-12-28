"""Copernicus Data Space / Sentinel Hub HTTP client.

Credentials are read from environment variables (COPERNICUS_CLIENT_ID,
COPERNICUS_CLIENT_SECRET) via app.core.config.settings and must never be
exposed to the frontend. All Sentinel Hub calls go through `post`, which adds
the bearer token, refreshes it once on 401 and backs off on rate limiting.
"""

import random
import threading
import time
from collections.abc import Callable
from functools import lru_cache
from typing import Any

import httpx

from app.core.config import Settings, settings
from app.services.copernicus.auth import TokenProvider
from app.services.copernicus.errors import (
    CopernicusInvalidResponse,
    CopernicusNotConfigured,
    CopernicusRateLimited,
    CopernicusRequestError,
    CopernicusUnavailable,
)

# Sentinel Hub limits processing units per minute; on a free account a time
# series (dozens of Statistical API requests) runs into it and has to queue.
# A 429 means "wait your turn", so it is retried until the waits Sentinel Hub
# asked for add up to this much per request.
_RATE_LIMIT_BUDGET_SECONDS = 180.0
_MAX_UNAVAILABLE_RETRIES = 2
_MAX_BACKOFF_SECONDS = 15.0


class CopernicusClient:
    def __init__(
        self,
        config: Settings = settings,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.config = config
        self._sleep = sleep
        self._http = httpx.Client(timeout=config.COPERNICUS_TIMEOUT_SECONDS, transport=transport)
        self._tokens: TokenProvider | None = None
        # Shared by all threads: after a 429, every request waits until this
        # moment, instead of each one hitting the limit again on its own.
        self._cooldown_lock = threading.Lock()
        self._not_before = 0.0
        if config.COPERNICUS_CLIENT_ID and config.COPERNICUS_CLIENT_SECRET:
            self._tokens = TokenProvider(
                self._http,
                config.COPERNICUS_TOKEN_URL,
                config.COPERNICUS_CLIENT_ID,
                config.COPERNICUS_CLIENT_SECRET,
            )

    def is_configured(self) -> bool:
        return self._tokens is not None

    def post(
        self, url: str, body: dict[str, Any], accept: str = "application/json"
    ) -> httpx.Response:
        if self._tokens is None:
            raise CopernicusNotConfigured(
                "Copernicus Data Space credentials are not configured on the server."
            )

        refreshed = False
        rate_limit_retries = 0
        waited = 0.0
        while True:
            delay = self._not_before - time.monotonic()
            if delay > 0:
                self._sleep(delay)
            headers = {"Authorization": f"Bearer {self._tokens.get_token()}", "Accept": accept}
            try:
                response = self._http.post(url, json=body, headers=headers)
            except httpx.HTTPError as exc:
                raise CopernicusUnavailable(
                    f"Request to Sentinel Hub failed: {type(exc).__name__}"
                ) from exc

            if response.status_code == 401 and not refreshed:
                self._tokens.invalidate()
                refreshed = True
                continue
            if response.status_code in (429, 503):
                retry_after = _retry_after(response)
                # A rate limit clears within the minute; an outage does not, so
                # 503 gives up sooner.
                if response.status_code == 429:
                    give_up = waited >= _RATE_LIMIT_BUDGET_SECONDS
                else:
                    give_up = rate_limit_retries >= _MAX_UNAVAILABLE_RETRIES
                if give_up:
                    if response.status_code == 503:
                        raise CopernicusUnavailable("Sentinel Hub is temporarily unavailable.")
                    raise CopernicusRateLimited(
                        "Sentinel Hub rate limit or processing quota reached.", retry_after
                    )
                rate_limit_retries += 1
                wait = retry_after if retry_after is not None else 2.0 ** min(rate_limit_retries, 4)
                # Jitter, so parallel requests do not all retry at the same moment.
                wait = min(wait, _MAX_BACKOFF_SECONDS) + random.uniform(0, 0.5)
                waited += wait
                with self._cooldown_lock:
                    self._not_before = max(self._not_before, time.monotonic() + wait)
                continue
            if response.status_code >= 400:
                raise CopernicusRequestError(response.status_code, _error_message(response))
            return response

    def post_json(
        self, url: str, body: dict[str, Any], accept: str = "application/json"
    ) -> dict[str, Any]:
        response = self.post(url, body, accept=accept)
        try:
            data = response.json()
        except ValueError as exc:
            raise CopernicusInvalidResponse("Sentinel Hub returned a non-JSON response.") from exc
        if not isinstance(data, dict):
            raise CopernicusInvalidResponse("Sentinel Hub returned an unexpected JSON document.")
        return data


def _retry_after(response: httpx.Response) -> float | None:
    """Seconds to wait. Sentinel Hub sends Retry-After in milliseconds (e.g.
    "2788"), unlike the HTTP standard's seconds."""
    value = response.headers.get("Retry-After")
    try:
        return float(value) / 1000.0 if value is not None else None
    except ValueError:
        return None


def _error_message(response: httpx.Response) -> str:
    try:
        body = response.json()
    except ValueError:
        return response.text[:500] or "no details"
    error = body.get("error") if isinstance(body, dict) else None
    if isinstance(error, dict):
        return str(error.get("message") or error.get("reason") or error)[:500]
    return str(body)[:500]


@lru_cache
def get_copernicus_client() -> CopernicusClient:
    return CopernicusClient()
