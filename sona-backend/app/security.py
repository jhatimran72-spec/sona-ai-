from __future__ import annotations

import hmac
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status


def extract_bearer(request: Request) -> str | None:
    header = request.headers.get("authorization", "")
    scheme, _, value = header.partition(" ")
    if scheme.lower() != "bearer" or not value.strip():
        return None
    return value.strip()


def match_token(candidate: str | None, valid_tokens: tuple[str, ...]) -> str | None:
    """Constant-time comparison against every valid token. Returns the matched token or None."""
    if not candidate:
        return None
    matched: str | None = None
    for token in valid_tokens:
        if hmac.compare_digest(candidate.encode(), token.encode()):
            matched = token
    return matched


class RateLimiter:
    """Sliding one-minute window per token, kept in memory (fine for one server process)."""

    def __init__(self, per_minute: int, clock=time.monotonic):
        self._limit = per_minute
        self._clock = clock
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str) -> None:
        now = self._clock()
        window = self._hits[key]
        while window and now - window[0] >= 60:
            window.popleft()
        if len(window) >= self._limit:
            retry = max(1, int(60 - (now - window[0])))
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests",
                headers={"Retry-After": str(retry)},
            )
        window.append(now)
