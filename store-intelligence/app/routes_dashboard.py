"""Aggregated dashboard payload for the React UI."""

from __future__ import annotations

from fastapi import APIRouter

from app.behavior_analytics import compute_behavior_analytics
from app.dashboard_cache import get_cached, set_cached
from app.funnel import compute_funnel
from app.metrics import compute_metrics
from app.pos_summary import compute_pos_summary
from app.store_data import load_store_bundle
from app.provider_data import load_provider_dashboard_data
from app.zone_analytics import compute_zone_visit_counts
from app.supabase_client import get_supabase

router = APIRouter(prefix="/live", tags=["live"])


def _supabase_counts(store_id: str) -> dict:
    sb = get_supabase()
    if not sb:
        return {"connected": False, "configured": False, "tables": {}}

    tables: dict[str, int | None] = {}
    for table, col in [
        ("events", "store_id"),
        ("visitor_sessions", "store_id"),
        ("queue_snapshots", "store_id"),
        ("visitor_profiles", "store_id"),
        ("transactions", "store_id"),
    ]:
        try:
            resp = (
                sb.table(table)
                .select("*", count="exact")
                .eq(col, store_id)
                .limit(0)
                .execute()
            )
            tables[table] = int(resp.count) if resp.count is not None else 0
        except Exception:
            try:
                resp = sb.table(table).select("*").eq(col, store_id).limit(500).execute()
                tables[table] = len(resp.data or [])
            except Exception:
                tables[table] = None

    store_name = None
    try:
        s = sb.table("stores").select("id,name,city").eq("id", store_id).limit(1).execute()
        if s.data:
            store_name = s.data[0].get("name")
    except Exception:
        pass

    return {
        "connected": True,
        "configured": True,
        "store_name": store_name,
        "tables": tables,
        "realtime": ["events", "visitor_sessions", "queue_snapshots", "live_tracks"],
    }


def _build_analytics(store_id: str) -> dict:
    cache_key = f"dashboard:analytics:{store_id}"
    cached = get_cached(cache_key)
    if cached is not None:
        # Refresh POS if cache was built before transactions were seeded
        if cached.get("pos", {}).get("orders", 0) == 0:
            from app import supabase_repository as repo
            if repo.count_transactions(store_id) > 0:
                cached = None
        if cached is not None:
            return cached

    bundle = load_store_bundle(store_id)
    payload = {
        "metrics": compute_metrics(
            store_id, events=bundle.events, sessions=bundle.sessions
        ).model_dump(),
        "funnel": compute_funnel(
            store_id, events=bundle.events, sessions=bundle.sessions
        ).model_dump(),
        "zone_visits": compute_zone_visit_counts(bundle.events, store_id),
        "behavior": compute_behavior_analytics(
            store_id,
            events=bundle.events,
            sessions=bundle.sessions,
            transactions=bundle.transactions,
        ),
        "pos": compute_pos_summary(store_id, transactions=bundle.transactions),
    }
    set_cached(cache_key, payload)
    return payload


@router.get("/dashboard")
def live_dashboard(store_id: str = "ST1008"):
    from app.streaming import StreamManager

    analytics = _build_analytics(store_id)
    stats = StreamManager.get().aggregate_stats()

    return {
        "store_id": store_id,
        "supabase": _supabase_counts(store_id),
        "analytics": {
            "metrics": analytics["metrics"],
            "funnel": analytics["funnel"],
            "zone_visits": analytics.get("zone_visits", {}),
        },
        "behavior": analytics["behavior"],
        "pos": analytics["pos"],
        "provider": load_provider_dashboard_data(store_id),
        "streams": stats,
    }
