"""Supabase client for realtime data sync."""

from __future__ import annotations

import logging
from typing import Any, Optional

from app.config import settings

logger = logging.getLogger(__name__)
_client = None


def get_supabase():
    global _client
    if _client is not None:
        return _client
    if not settings.supabase_url or not settings.supabase_key:
        return None
    try:
        from supabase import create_client
        _client = create_client(settings.supabase_url, settings.supabase_key)
        return _client
    except Exception as exc:
        logger.warning("Supabase unavailable: %s", exc)
        return None


def upsert_event(event: dict[str, Any]) -> bool:
    sb = get_supabase()
    if not sb:
        return False
    try:
        row = {
            "event_id": event["event_id"],
            "store_id": event.get("store_id"),
            "camera_id": event.get("camera_id"),
            "visitor_id": event.get("visitor_id"),
            "event_type": event["event_type"],
            "timestamp": event["timestamp"],
            "zone_id": event.get("zone_id"),
            "shelf_category": event.get("shelf_category"),
            "dwell_ms": event.get("dwell_ms", 0),
            "is_staff": event.get("is_staff", False),
            "visit_type": event.get("visit_type"),
            "group_size": event.get("group_size"),
            "queue_depth": event.get("queue_depth"),
            "confidence": event.get("confidence", 0.0),
            "metadata": event.get("metadata", {}),
        }
        sb.table("events").upsert(row, on_conflict="event_id").execute()
        return True
    except Exception as exc:
        logger.error("Supabase event upsert failed: %s", exc)
        return False


def upsert_session(session: dict[str, Any]) -> bool:
    sb = get_supabase()
    if not sb:
        return False
    try:
        sb.table("visitor_sessions").upsert(session, on_conflict="session_id").execute()
        return True
    except Exception as exc:
        logger.error("Supabase session upsert failed: %s", exc)
        return False


def upsert_live_track(track: dict[str, Any]) -> bool:
    sb = get_supabase()
    if not sb:
        return False
    try:
        sb.table("live_tracks").upsert(track, on_conflict="camera_id,track_id").execute()
        return True
    except Exception as exc:
        logger.error("Supabase live_track upsert failed: %s", exc)
        return False


def insert_queue_snapshot(store_id: str, camera_id: str, depth: int, wait_sec: int = 0) -> bool:
    sb = get_supabase()
    if not sb:
        return False
    try:
        sb.table("queue_snapshots").insert({
            "store_id": store_id,
            "camera_id": camera_id,
            "queue_depth": depth,
            "wait_estimate_seconds": wait_sec,
        }).execute()
        return True
    except Exception as exc:
        logger.error("Supabase queue snapshot failed: %s", exc)
        return False


def delete_stale_tracks(camera_id: str, active_track_ids: list[int]) -> None:
    sb = get_supabase()
    if not sb:
        return
    try:
        resp = sb.table("live_tracks").select("track_id").eq("camera_id", camera_id).execute()
        for row in resp.data or []:
            if row["track_id"] not in active_track_ids:
                sb.table("live_tracks").delete().eq("camera_id", camera_id).eq(
                    "track_id", row["track_id"]
                ).execute()
    except Exception as exc:
        logger.debug("Stale track cleanup: %s", exc)


def upsert_visitor_profile(profile: dict[str, Any]) -> bool:
    sb = get_supabase()
    if not sb:
        return False
    try:
        row = {
            "visitor_id": profile["visitor_id"],
            "store_id": profile.get("store_id"),
            "visit_count": profile.get("visit_count", 1),
            "first_seen": profile.get("first_seen"),
            "last_seen": profile.get("last_seen"),
            "face_embedding": profile.get("face_embedding"),
            "body_signature": profile.get("body_signature"),
            "recognition_method": profile.get("recognition_method"),
            "last_confidence": profile.get("last_confidence", 0.0),
        }
        sb.table("visitor_profiles").upsert(row, on_conflict="visitor_id").execute()
        return True
    except Exception as exc:
        logger.debug("Visitor profile upsert skipped: %s", exc)
        return False


def fetch_visitor_profiles(store_id: str, limit: int = 500) -> list[dict]:
    sb = get_supabase()
    if not sb:
        return []
    try:
        resp = (
            sb.table("visitor_profiles")
            .select("*")
            .eq("store_id", store_id)
            .order("last_seen", desc=True)
            .limit(limit)
            .execute()
        )
        return resp.data or []
    except Exception as exc:
        logger.debug("Fetch visitor profiles: %s", exc)
        return []


def fetch_returning_customers(store_id: str, limit: int = 30) -> list[dict]:
    sb = get_supabase()
    if not sb:
        return []
    try:
        resp = (
            sb.table("visitor_profiles")
            .select("visitor_id,visit_count,first_seen,last_seen,recognition_method,last_confidence")
            .eq("store_id", store_id)
            .gt("visit_count", 1)
            .order("last_seen", desc=True)
            .limit(limit)
            .execute()
        )
        return resp.data or []
    except Exception as exc:
        logger.debug("Fetch returning customers: %s", exc)
        return []
