"""All persistent storage via Supabase PostgreSQL."""

from __future__ import annotations

import logging
import os
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException

from app.schemas import EventIn

logger = logging.getLogger(__name__)

_MEMORY_STORE: dict[str, list[dict]] | None = None


def enable_memory_store() -> dict[str, list[dict]]:
    """Test-only in-memory backend."""
    global _MEMORY_STORE
    _MEMORY_STORE = {
        "events": [],
        "visitor_sessions": [],
        "transactions": [],
        "visitor_profiles": [],
        "queue_snapshots": [],
        "stores": [{"id": "ST1008", "name": "Brigade Road", "city": "Bangalore"}],
    }
    return _MEMORY_STORE


def disable_memory_store() -> None:
    global _MEMORY_STORE
    _MEMORY_STORE = None


def client():
    if _MEMORY_STORE is not None:
        from app.memory_client import MemoryClient
        return MemoryClient(_MEMORY_STORE)
    from app.supabase_client import get_supabase
    sb = get_supabase()
    if not sb:
        raise HTTPException(
            status_code=503,
            detail="Supabase not configured. Set SI_SUPABASE_URL and SI_SUPABASE_KEY in .env",
        )
    return sb


def _iso(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.isoformat()


def event_to_row(event: EventIn) -> dict[str, Any]:
    meta = event.metadata or {}
    queue_depth = meta.get("queue_depth")
    return {
        "event_id": event.event_id,
        "store_id": event.store_id,
        "camera_id": event.camera_id,
        "visitor_id": event.visitor_id,
        "event_type": event.event_type,
        "timestamp": _iso(event.timestamp),
        "zone_id": event.zone_id,
        "dwell_ms": event.dwell_ms,
        "is_staff": event.is_staff,
        "confidence": event.confidence,
        "metadata": meta,
        "queue_depth": queue_depth,
    }


def fetch_events(
    store_id: str,
    since: datetime | None = None,
    event_types: list[str] | None = None,
) -> list[dict]:
    q = client().table("events").select("*").eq("store_id", store_id)
    if since:
        q = q.gte("timestamp", _iso(since))
    if event_types:
        q = q.in_("event_type", event_types)
    resp = q.order("timestamp", desc=True).limit(5000).execute()
    return resp.data or []


def fetch_sessions(store_id: str, since: datetime | None = None) -> list[dict]:
    q = client().table("visitor_sessions").select("*").eq("store_id", store_id)
    if since:
        q = q.gte("entry_time", _iso(since))
    resp = q.order("entry_time", desc=True).limit(2000).execute()
    return resp.data or []


def fetch_transactions(store_id: str, since: datetime | None = None) -> list[dict]:
    q = client().table("transactions").select("*").eq("store_id", store_id)
    if since:
        q = q.gte("timestamp", _iso(since))
    resp = q.order("timestamp", desc=True).limit(5000).execute()
    return resp.data or []


def event_exists(event_id: str) -> bool:
    resp = client().table("events").select("event_id").eq("event_id", event_id).limit(1).execute()
    return bool(resp.data)


def count_events(store_id: str | None = None) -> int:
    q = client().table("events").select("*", count="exact")
    if store_id:
        q = q.eq("store_id", store_id)
    resp = q.limit(0).execute()
    return int(resp.count or 0)


def count_transactions(store_id: str | None = None) -> int:
    q = client().table("transactions").select("*", count="exact")
    if store_id:
        q = q.eq("store_id", store_id)
    resp = q.limit(0).execute()
    return int(resp.count or 0)


def max_event_timestamp(store_id: str | None = None) -> datetime | None:
    q = client().table("events").select("timestamp")
    if store_id:
        q = q.eq("store_id", store_id)
    resp = q.order("timestamp", desc=True).limit(1).execute()
    if not resp.data:
        return None
    ts = resp.data[0]["timestamp"]
    if isinstance(ts, str):
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    return ts


def upsert_event_row(event: EventIn) -> None:
    client().table("events").upsert(event_to_row(event), on_conflict="event_id").execute()
    sync_session_from_event(event)


def upsert_transaction(row: dict[str, Any]) -> None:
    payload = {
        "transaction_id": row["transaction_id"],
        "store_id": row["store_id"],
        "timestamp": _iso(row["timestamp"]) if isinstance(row["timestamp"], datetime) else row["timestamp"],
        "basket_value": float(row["basket_value"]),
        "order_id": row.get("order_id"),
        "visitor_id": row.get("visitor_id"),
        "metadata": row.get("metadata") or {},
    }
    client().table("transactions").upsert(payload, on_conflict="transaction_id").execute()


def sync_session_from_event(event: EventIn) -> None:
    if not event.visitor_id or event.is_staff:
        return
    if event.event_type == "ENTRY":
        client().table("visitor_sessions").upsert(
            {
                "session_id": event.event_id,
                "store_id": event.store_id,
                "visitor_id": event.visitor_id,
                "entry_time": _iso(event.timestamp),
                "is_staff": False,
                "status": "active",
                "purchase_flag": False,
            },
            on_conflict="session_id",
        ).execute()
    elif event.event_type == "EXIT":
        resp = (
            client()
            .table("visitor_sessions")
            .select("*")
            .eq("visitor_id", event.visitor_id)
            .eq("store_id", event.store_id)
            .is_("exit_time", "null")
            .order("entry_time", desc=True)
            .limit(1)
            .execute()
        )
        if resp.data:
            sid = resp.data[0]["session_id"]
            client().table("visitor_sessions").update(
                {"exit_time": _iso(event.timestamp), "status": "completed"}
            ).eq("session_id", sid).execute()


def update_session_purchase(session_id: str, visitor_id: str | None = None) -> None:
    patch: dict[str, Any] = {"purchase_flag": True, "status": "completed"}
    if visitor_id:
        patch["visitor_id"] = visitor_id
    client().table("visitor_sessions").update(patch).eq("session_id", session_id).execute()


def update_transaction_visitor(transaction_id: str, visitor_id: str) -> None:
    client().table("transactions").update({"visitor_id": visitor_id}).eq(
        "transaction_id", transaction_id
    ).execute()


def find_open_session(visitor_id: str, store_id: str) -> dict | None:
    resp = (
        client()
        .table("visitor_sessions")
        .select("*")
        .eq("visitor_id", visitor_id)
        .eq("store_id", store_id)
        .is_("exit_time", "null")
        .order("entry_time", desc=True)
        .limit(1)
        .execute()
    )
    return resp.data[0] if resp.data else None
