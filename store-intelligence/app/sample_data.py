"""Normalize provider sample JSONL events and POS CSV into internal schemas."""

from __future__ import annotations

import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.schemas import EventIn


def _parse_ts(value: str) -> datetime:
    ts = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    return ts


def _normalize_store_id(raw: str | None) -> str:
    if not raw:
        return "ST1008"
    s = raw.strip().upper()
    if s.startswith("STORE_"):
        s = "ST" + s[6:]
    elif s.startswith("STORE"):
        s = "ST" + s[5:].lstrip("_")
    return s


def _billing_zone_id(zone_type: str | None, zone_name: str | None) -> str | None:
    zt = (zone_type or "").upper()
    zn = (zone_name or "").upper()
    if zt == "BILLING" or "BILLING" in zn:
        return "BILLING"
    return zone_name or zone_type


def _stable_event_id(*parts: str) -> str:
    key = "|".join(parts)
    return hashlib.sha256(key.encode()).hexdigest()[:32]


def normalize_provider_event(raw: dict[str, Any]) -> EventIn | None:
    """Map provider JSONL row to EventIn. Returns None for unsupported rows."""
    event_type = (raw.get("event_type") or "").lower()

    if event_type in ("entry", "exit"):
        ts = _parse_ts(raw["event_timestamp"])
        visitor = raw.get("id_token") or f"TRK_{raw.get('track_id', 'unknown')}"
        store_id = _normalize_store_id(raw.get("store_code") or raw.get("store_id"))
        et = "ENTRY" if event_type == "entry" else "EXIT"
        meta: dict[str, Any] = {
            "gender_pred": raw.get("gender_pred"),
            "age_pred": raw.get("age_pred"),
            "age_bucket": raw.get("age_bucket"),
            "group_id": raw.get("group_id"),
            "group_size": raw.get("group_size"),
        }
        return EventIn(
            event_id=_stable_event_id(et, visitor, str(ts)),
            store_id=store_id,
            camera_id=raw.get("camera_id"),
            visitor_id=visitor,
            event_type=et,
            timestamp=ts,
            is_staff=bool(raw.get("is_staff")),
            confidence=0.95,
            metadata={k: v for k, v in meta.items() if v is not None},
        )

    if event_type in ("zone_entered", "zone_exited"):
        ts = _parse_ts(raw["event_time"])
        track = raw.get("track_id", "unknown")
        visitor = f"TRK_{track}"
        store_id = _normalize_store_id(raw.get("store_id"))
        zone_id = _billing_zone_id(raw.get("zone_type"), raw.get("zone_name"))
        et = "ZONE_ENTER" if event_type == "zone_entered" else "ZONE_EXIT"
        return EventIn(
            event_id=_stable_event_id(et, str(track), raw.get("zone_id", ""), str(ts)),
            store_id=store_id,
            camera_id=raw.get("camera_id"),
            visitor_id=visitor,
            event_type=et,
            timestamp=ts,
            zone_id=zone_id,
            is_staff=False,
            confidence=0.9,
            metadata={
                "zone_name": raw.get("zone_name"),
                "zone_type": raw.get("zone_type"),
                "is_revenue_zone": raw.get("is_revenue_zone"),
                "gender": raw.get("gender"),
                "age": raw.get("age"),
                "age_bucket": raw.get("age_bucket"),
            },
        )

    if event_type in ("queue_completed", "queue_abandoned"):
        ts = _parse_ts(raw.get("queue_exit_ts") or raw.get("queue_served_ts") or raw["queue_join_ts"])
        track = raw.get("track_id", "unknown")
        visitor = f"TRK_{track}"
        store_id = _normalize_store_id(raw.get("store_id"))
        abandoned = event_type == "queue_abandoned" or bool(raw.get("abandoned"))
        wait = raw.get("wait_seconds") or 0
        q_et = "BILLING_QUEUE_ABANDONED" if abandoned else "BILLING_QUEUE_COMPLETED"
        return EventIn(
            event_id=raw.get("queue_event_id") or _stable_event_id("QUEUE", str(track), str(ts)),
            store_id=store_id,
            camera_id=raw.get("camera_id"),
            visitor_id=visitor,
            event_type=q_et,
            timestamp=ts,
            zone_id="BILLING",
            is_staff=False,
            confidence=0.92,
            metadata={
                "queue_depth": raw.get("queue_position_at_join", 1),
                "wait_seconds": wait,
                "abandoned": abandoned,
                "zone_name": raw.get("zone_name"),
                "queue_join_ts": raw.get("queue_join_ts"),
                "queue_served_ts": raw.get("queue_served_ts"),
                "queue_exit_ts": raw.get("queue_exit_ts"),
            },
        )

    return None


def load_provider_events_jsonl(path: Path, target_store_id: str | None = None) -> list[EventIn]:
    events: list[EventIn] = []
    unify = target_store_id and path.name.startswith("sample")
    for line in path.read_text().strip().splitlines():
        if not line.strip():
            continue
        raw = json.loads(line)
        if "event_id" in raw and "timestamp" in raw:
            ts = _parse_ts(raw["timestamp"])
            ev = EventIn(**{**raw, "timestamp": ts})
            if unify:
                ev = ev.model_copy(update={"store_id": target_store_id})
            events.append(ev)
            continue
        normalized = normalize_provider_event(raw)
        if normalized:
            if unify:
                normalized = normalized.model_copy(update={"store_id": target_store_id})
            events.append(normalized)
    return events


def load_pos_transactions(path: Path, target_store_id: str | None = None) -> list[dict[str, Any]]:
    """Load POS CSV — supports legacy or provider line-item format."""
    rows = list(csv.DictReader(path.open()))
    if not rows:
        return []

    if "transaction_id" in rows[0]:
        out = []
        for row in rows:
            ts = _parse_ts(row["timestamp"])
            out.append(
                {
                    "transaction_id": row["transaction_id"],
                    "store_id": target_store_id or row["store_id"],
                    "timestamp": ts,
                    "basket_value": float(row["basket_value"]),
                }
            )
        return out

    orders: dict[str, dict[str, Any]] = {}
    for row in rows:
        order_id = row["order_id"]
        store_id = row["store_id"]
        date_str = row["order_date"]
        time_str = row["order_time"]
        dt = datetime.strptime(f"{date_str} {time_str}", "%d-%m-%Y %H:%M:%S").replace(tzinfo=timezone.utc)
        key = f"{store_id}:{order_id}"
        amount = float(row.get("total_amount") or 0)
        brand = row.get("brand_name", "").strip()
        if key not in orders:
            orders[key] = {
                "transaction_id": f"ORD_{store_id}_{order_id}",
                "store_id": store_id,
                "timestamp": dt,
                "basket_value": 0.0,
                "brands": {},
                "line_items": 0,
            }
        orders[key]["basket_value"] += amount
        orders[key]["line_items"] += 1
        if brand:
            orders[key]["brands"][brand] = orders[key]["brands"].get(brand, 0) + amount

    out = list(orders.values())
    if target_store_id:
        for row in out:
            row["store_id"] = target_store_id
    return out
