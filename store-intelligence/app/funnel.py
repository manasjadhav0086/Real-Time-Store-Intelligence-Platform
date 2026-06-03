"""Conversion funnel from Supabase."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.schemas import FunnelResponse
from app import supabase_repository as repo
from app.visitor_resolve import resolve_visitor_id
from app.zone_analytics import is_billing_zone_event


def compute_funnel(
    store_id: str,
    since: datetime | None = None,
    window_hours: int | None = None,
    *,
    events: list[dict] | None = None,
    sessions: list[dict] | None = None,
) -> FunnelResponse:
    if since is None and window_hours is not None:
        since = datetime.now(timezone.utc) - timedelta(hours=window_hours)

    if events is None:
        events = repo.fetch_events(store_id, since=since)
    if sessions is None:
        sessions = repo.fetch_sessions(store_id, since=since)

    entry = len(
        {
            vid
            for e in events
            if e.get("event_type") == "ENTRY" and not e.get("is_staff") and (vid := resolve_visitor_id(e))
        }
    )
    zone_visit = len(
        {
            vid
            for e in events
            if e.get("event_type") == "ZONE_ENTER" and not e.get("is_staff") and (vid := resolve_visitor_id(e))
        }
    )
    billing = len(
        {
            vid
            for e in events
            if not e.get("is_staff")
            and (vid := resolve_visitor_id(e))
            and (
                (e.get("event_type") == "ZONE_ENTER" and is_billing_zone_event(e))
                or e.get("event_type") in (
                    "BILLING_QUEUE_JOIN",
                    "BILLING_QUEUE_COMPLETED",
                    "BILLING_QUEUE_ABANDONED",
                )
            )
        }
    )
    purchase = sum(
        1 for s in sessions if s.get("purchase_flag") and not s.get("is_staff")
    )

    return FunnelResponse(entry=entry, zone_visit=zone_visit, billing=billing, purchase=purchase)
