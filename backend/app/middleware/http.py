from __future__ import annotations

import logging
import threading
import time
import uuid
from collections import defaultdict, deque
from typing import Deque, Dict

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger("arac_ustasi.http")


class SlidingWindowRateLimiter:
    """Bellek içi kayan pencereli IP hız sınırlayıcı (dakikada N istek)."""

    def __init__(self, max_requests: int, window_seconds: float = 60.0):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str) -> tuple[bool, int]:
        if self.max_requests <= 0:
            return True, 0
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            q = self._hits[key]
            while q and q[0] <= cutoff:
                q.popleft()
            if len(q) >= self.max_requests:
                retry_after = max(1, int(self.window_seconds - (now - q[0])))
                return False, retry_after
            q.append(now)
            return True, 0


class ObservabilityAndRateLimitMiddleware(BaseHTTPMiddleware):
    """Her isteğe X-Request-ID ve X-Process-Time-Ms ekler, hız sınırı uygular."""

    def __init__(self, app, rate_limit_per_minute: int = 60):
        super().__init__(app)
        self.limiter = SlidingWindowRateLimiter(max_requests=rate_limit_per_minute)

    async def dispatch(self, request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        request.state.request_id = request_id
        start = time.perf_counter()

        path = request.url.path
        if path.startswith("/api/") and not path.endswith("/health"):
            client_ip = request.client.host if request.client else "unknown"
            allowed, retry_after = self.limiter.allow(client_ip)
            if not allowed:
                return JSONResponse(
                    status_code=429,
                    content={
                        "detail": "İstek hız sınırı aşıldı. Lütfen kısa bir süre sonra tekrar deneyin.",
                        "request_id": request_id,
                    },
                    headers={
                        "Retry-After": str(retry_after),
                        "X-Request-ID": request_id,
                    },
                )

        response = await call_next(request)
        elapsed_ms = round((time.perf_counter() - start) * 1000, 1)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Process-Time-Ms"] = str(elapsed_ms)
        logger.info(
            "%s %s -> %s (%.1f ms) [req=%s]",
            request.method,
            path,
            response.status_code,
            elapsed_ms,
            request_id[:8],
        )
        return response
