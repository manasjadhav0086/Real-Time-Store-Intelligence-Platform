"""Store metrics from Supabase."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.schemas import MetricsResponse
from app import supabase_repository as repo
from app.visitor_resolve import resolve_visitor_id
from app.zone_analytics import is_billing_zone_event


def _parse_ts(value: str | datetime) -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))


def compute_metrics(
    store_id: str,
    since: datetime | None = None,
    window_hours: int | None = None,
    *,
    events: list[dict] | None = None,
    sessions: list[dict] | None = None,
) -> MetricsResponse:
    if since is None and window_hours is not None:
        since = datetime.now(timezone.utc) - timedelta(hours=window_hours)

    if events is None:
        events = repo.fetch_events(store_id, since=since)
    if sessions is None:
        sessions = repo.fetch_sessions(store_id, since=since)

    entry_visitors = {
        vid
        for e in events
        if e.get("event_type") == "ENTRY" and not e.get("is_staff") and (vid := resolve_visitor_id(e))
    }
    unique_visitors = len(entry_visitors)

    purchased = sum(
        1
        for s in sessions
        if s.get("purchase_flag") and not s.get("is_staff")
    )

    conversion_rate = (purchased / unique_visitors * 100) if unique_visitors else 0.0

    dwell_ms = [
        e.get("dwell_ms", 0)
        for e in events
        if e.get("event_type") == "ZONE_DWELL" and e.get("dwell_ms")
    ]
    avg_dwell_time = (sum(dwell_ms) / len(dwell_ms) / 1000.0) if dwell_ms else 0.0

    queue_depth = 0
    queue_events = [e for e in events if e.get("event_type") == "BILLING_QUEUE_JOIN"]
    if queue_events:
        latest = max(queue_events, key=lambda e: e.get("timestamp", ""))
        meta = latest.get("metadata") or {}
        queue_depth = meta.get("queue_depth") or latest.get("queue_depth") or 0

    billing_visitors = {
        vid
        for e in events
        if not e.get("is_staff")
        and (vid := resolve_visitor_id(e))
        and e.get("event_type") == "ZONE_ENTER"
        and is_billing_zone_event(e)
    }
    abandoned = max(len(billing_visitors) - purchased, 0)
    abandonment_rate = (abandoned / len(billing_visitors) * 100) if billing_visitors else 0.0

    return MetricsResponse(
        unique_visitors=unique_visitors,
        conversion_rate=round(conversion_rate, 2),
        avg_dwell_time=round(avg_dwell_time, 2),
        queue_depth=int(queue_depth),
        abandonment_rate=round(abandonment_rate, 2),
    )


def correlate_pos(store_id: str, window_minutes: int | None = None) -> int:
    from app.config import settings

    window_minutes = window_minutes or settings.pos_correlation_window_minutes
    window = timedelta(minutes=window_minutes)

    billing_events = [
        e
        for e in repo.fetch_events(store_id)
        if e.get("event_type") == "ZONE_ENTER"
        and e.get("zone_id") == "BILLING"
        and e.get("visitor_id")
    ]
    transactions = repo.fetch_transactions(store_id)
    converted = 0

    for be in billing_events:
        be_ts = _parse_ts(be["timestamp"])
        visitor_id = be["visitor_id"]
        for tx in transactions:
            tx_ts = _parse_ts(tx["timestamp"])
            if be_ts <= tx_ts <= be_ts + window:
                session = repo.find_open_session(visitor_id, store_id)
                if session and not session.get("purchase_flag"):
                    repo.update_session_purchase(session["session_id"])
                    repo.update_transaction_visitor(tx["transaction_id"], visitor_id)
                    converted += 1
                break

    return converted
