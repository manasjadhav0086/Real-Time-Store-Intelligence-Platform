"""Health check using Supabase."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.config import settings
from app.schemas import HealthResponse
from app import supabase_repository as repo


def get_health() -> HealthResponse:
    try:
        last_ts = repo.max_event_timestamp()
    except Exception:
        return HealthResponse(status="degraded", last_event_timestamp=None, stale_feed=True)

    stale = False
    if last_ts is None:
        stale = True
        last_str = None
    else:
        threshold = datetime.now(timezone.utc) - timedelta(
            seconds=settings.stale_feed_threshold_seconds
        )
        if last_ts.tzinfo is None:
            last_ts = last_ts.replace(tzinfo=timezone.utc)
        stale = last_ts < threshold
        last_str = last_ts.isoformat()

    return HealthResponse(
        status="healthy" if not stale else "degraded",
        last_event_timestamp=last_str,
        stale_feed=stale,
    )
