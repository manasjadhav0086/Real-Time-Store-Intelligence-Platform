"""Resolve a stable visitor id from event rows (DB column or metadata)."""

from __future__ import annotations

import json
from typing import Any


def event_metadata(event: dict) -> dict:
    m = event.get("metadata") or {}
    if isinstance(m, str):
        try:
            return json.loads(m)
        except Exception:
            return {}
    return m if isinstance(m, dict) else {}


def resolve_visitor_id(event: dict) -> str | None:
    """Best-effort visitor id for analytics (never returns SYSTEM)."""
    vid = event.get("visitor_id")
    if vid is not None:
        s = str(vid).strip()
        if s and s.upper() != "SYSTEM":
            return s

    meta = event_metadata(event)
    for key in ("id_token", "visitor_id"):
        token = meta.get(key)
        if token is not None:
            s = str(token).strip()
            if s and s.upper() != "SYSTEM":
                return s

    track = meta.get("track_id")
    if track is not None:
        return f"TRK_{track}"

    if event.get("event_type") == "ENTRY":
        eid = event.get("event_id")
        if eid:
            return f"ENTRY_{str(eid)[:16]}"

    return None


def entry_group_info(meta: dict) -> tuple[str, int]:
    """Return (visit_type, group_size) for an entry event."""
    gid = meta.get("group_id")
    gs = meta.get("group_size")
    if gs is None and gid:
        gs = 2
    try:
        size = int(gs) if gs is not None else 1
    except (TypeError, ValueError):
        size = 1
    if gid or size > 1:
        return "group", max(size, 2)
    return "solo", 1
