"""Proxy live data from Supabase for the React dashboard (no anon key in browser)."""

from __future__ import annotations

from fastapi import APIRouter

from app.supabase_client import get_supabase

router = APIRouter(prefix="/live", tags=["live"])


@router.get("/events")
def live_events(limit: int = 50):
    sb = get_supabase()
    if not sb:
        return []
    resp = sb.table("events").select("*").order("timestamp", desc=True).limit(limit).execute()
    return resp.data or []


@router.get("/sessions")
def live_sessions(limit: int = 30):
    sb = get_supabase()
    if not sb:
        return []
    resp = (
        sb.table("visitor_sessions")
        .select("*")
        .order("entry_time", desc=True)
        .limit(limit)
        .execute()
    )
    return resp.data or []


@router.get("/queue")
def live_queue(limit: int = 30):
    sb = get_supabase()
    if not sb:
        return []
    resp = (
        sb.table("queue_snapshots")
        .select("*")
        .order("timestamp", desc=True)
        .limit(limit)
        .execute()
    )
    return resp.data or []


@router.get("/returning-customers")
def returning_customers(store_id: str = "ST1008", limit: int = 30):
    from app.supabase_client import fetch_returning_customers
    from app.streaming import StreamManager

    live = StreamManager.get().identity.list_returning(limit)
    if live:
        return live
    return fetch_returning_customers(store_id, limit)


@router.post("/refresh-sample-data")
def refresh_sample_data(store_id: str = "ST1008"):
    """Load provider JSONL zone/queue events if missing (safe to call repeatedly)."""
    from pathlib import Path

    from app.config import settings
    from app.dashboard_cache import invalidate_store
    from app.seed import _has_zone_events, _ingest_provider_file
    from app.store_manifest import data_provided_path

    events_path = data_provided_path("events_jsonl")
    if not events_path:
        events_path = Path(settings.sample_events_path)
    accepted = 0
    if events_path.exists():
        accepted = _ingest_provider_file(store_id, events_path)
    invalidate_store(store_id)
    return {
        "store_id": store_id,
        "accepted": accepted,
        "has_zone_events": _has_zone_events(store_id),
    }


@router.get("/status")
def supabase_status():
    sb = get_supabase()
    if not sb:
        return {"connected": False, "configured": False, "error": "Supabase not configured"}
    try:
        resp = sb.table("stores").select("id,name,city").limit(5).execute()
        return {"connected": True, "configured": True, "stores": resp.data or []}
    except Exception as exc:
        return {"connected": False, "configured": True, "error": str(exc)}
