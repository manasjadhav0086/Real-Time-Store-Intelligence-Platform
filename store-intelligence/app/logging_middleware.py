"""Request logging middleware."""

from __future__ import annotations

import json
import logging
import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

logger = logging.getLogger("store_intelligence.api")


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        trace_id = str(uuid.uuid4())
        request.state.trace_id = trace_id
        start = time.perf_counter()
        response = await call_next(request)
        latency_ms = (time.perf_counter() - start) * 1000

        log_entry = {
            "trace_id": trace_id,
            "endpoint": request.url.path,
            "latency_ms": round(latency_ms, 2),
            "status_code": response.status_code,
        }
        logger.info(json.dumps(log_entry))
        response.headers["X-Trace-Id"] = trace_id
        return response
