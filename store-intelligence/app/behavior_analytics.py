"""Human behaviour analytics from Supabase events + sessions."""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timezone
from typing import Any

from app import supabase_repository as repo
from app.visitor_resolve import entry_group_info, event_metadata, resolve_visitor_id
from app.zone_analytics import is_billing_zone_event, zone_label_for_event


def _parse_ts(value: str | datetime) -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))


def _meta(event: dict) -> dict:
    return event_metadata(event)


def _zone_label(event: dict) -> str:
    return zone_label_for_event(event) or "Unknown"


def _queue_kind(event: dict) -> str:
    et = event.get("event_type", "")
    meta = _meta(event)
    if et in ("BILLING_QUEUE_COMPLETED", "QUEUE_COMPLETED"):
        return "completed"
    if et in ("BILLING_QUEUE_ABANDONED", "QUEUE_ABANDONED"):
        return "abandoned"
    if meta.get("abandoned"):
        return "abandoned"
    if meta.get("abandoned") is False and meta.get("wait_seconds") is not None:
        return "completed"
    return "join"


def compute_behavior_analytics(
    store_id: str,
    *,
    events: list[dict] | None = None,
    sessions: list[dict] | None = None,
    transactions: list[dict] | None = None,
) -> dict[str, Any]:
    if events is None:
        events = repo.fetch_events(store_id)
    if sessions is None:
        sessions = repo.fetch_sessions(store_id)
    if transactions is None:
        transactions = repo.fetch_transactions(store_id)
    events = sorted(events, key=lambda e: e.get("timestamp", ""))

    customer_events = [e for e in events if not e.get("is_staff")]
    entry_events = [e for e in customer_events if e.get("event_type") == "ENTRY"]

    # —— Visitor identity from entries ——
    entry_visitors: dict[str, dict] = {}
    for e in entry_events:
        vid = resolve_visitor_id(e)
        if not vid:
            continue
        meta = _meta(e)
        visit_type, gs = entry_group_info(meta)
        gid = meta.get("group_id")
        entry_visitors[vid] = {
            "visitor_id": vid,
            "visit_type": visit_type,
            "group_id": gid,
            "group_size": gs,
            "gender": meta.get("gender_pred") or meta.get("gender"),
            "age_bucket": meta.get("age_bucket"),
            "entry_time": e.get("timestamp"),
        }

    solo_count = sum(1 for v in entry_visitors.values() if v["visit_type"] == "solo")
    group_count = sum(1 for v in entry_visitors.values() if v["visit_type"] == "group")
    group_sizes = [v["group_size"] for v in entry_visitors.values() if v["visit_type"] == "group"]

    # —— Event breakdown (every event type + queue subtypes) ——
    event_counts: Counter[str] = Counter()
    event_labels = {
        "ENTRY": "Store entry",
        "EXIT": "Store exit",
        "ZONE_ENTER": "Zone entered",
        "ZONE_EXIT": "Zone exited",
        "ZONE_DWELL": "Zone dwell",
        "BILLING_QUEUE_JOIN": "Billing queue",
        "BILLING_QUEUE_COMPLETED": "Queue served",
        "BILLING_QUEUE_ABANDONED": "Queue abandoned",
        "RETURNING_CUSTOMER": "Returning customer",
        "REENTRY": "Re-entry",
        "STAFF_FLAG": "Staff detected",
    }
    for e in customer_events:
        et = e.get("event_type", "UNKNOWN")
        if et == "BILLING_QUEUE_JOIN":
            qk = _queue_kind(e)
            if qk == "completed":
                event_counts["BILLING_QUEUE_COMPLETED"] += 1
            elif qk == "abandoned":
                event_counts["BILLING_QUEUE_ABANDONED"] += 1
            else:
                event_counts["BILLING_QUEUE_JOIN"] += 1
        else:
            event_counts[et] += 1

    event_breakdown = [
        {
            "event_type": et,
            "label": event_labels.get(et, et.replace("_", " ").title()),
            "count": count,
        }
        for et, count in event_counts.most_common()
    ]

    # —— Zone behaviour + dwell ——
    zone_enters: dict[str, list[datetime]] = defaultdict(list)
    zone_exits: dict[str, list[datetime]] = defaultdict(list)
    zone_visit_count: Counter[str] = Counter()

    for e in customer_events:
        zl = _zone_label(e)
        ts = _parse_ts(e["timestamp"])
        if e.get("event_type") == "ZONE_ENTER":
            zone_enters[zl].append(ts)
            zone_visit_count[zl] += 1
        elif e.get("event_type") == "ZONE_EXIT":
            zone_exits[zl].append(ts)

    zone_stats = []
    for zone in sorted(set(list(zone_enters.keys()) + list(zone_visit_count.keys()))):
        enters = zone_visit_count[zone]
        dwells: list[float] = []
        enter_ts = sorted(zone_enters.get(zone, []))
        exit_ts = sorted(zone_exits.get(zone, []))
        for i, ent in enumerate(enter_ts):
            if i < len(exit_ts):
                dwells.append((exit_ts[i] - ent).total_seconds())
        avg_dwell = sum(dwells) / len(dwells) if dwells else 0
        zone_stats.append(
            {
                "zone": zone,
                "visits": enters,
                "avg_dwell_seconds": round(avg_dwell, 1),
                "total_dwell_seconds": round(sum(dwells), 1),
            }
        )

    # —— Queue behaviour ——
    queue_events = [
        e for e in customer_events
        if "QUEUE" in (e.get("event_type") or "") or e.get("zone_id") == "BILLING"
    ]
    completed = 0
    abandoned = 0
    wait_times: list[float] = []
    for e in queue_events:
        if "ZONE_ENTER" == e.get("event_type"):
            continue
        qk = _queue_kind(e)
        meta = _meta(e)
        if qk == "completed":
            completed += 1
            if meta.get("wait_seconds") is not None:
                wait_times.append(float(meta["wait_seconds"]))
        elif qk == "abandoned":
            abandoned += 1
            if meta.get("wait_seconds") is not None:
                wait_times.append(float(meta["wait_seconds"]))

    queue_total = completed + abandoned
    queue_abandon_rate = (abandoned / queue_total * 100) if queue_total else 0

    # —— Journey funnel (unique visitors per stage) ——
    visitors_with_entry = {vid for e in entry_events if (vid := resolve_visitor_id(e))}
    visitors_zone = {
        vid
        for e in customer_events
        if e.get("event_type") == "ZONE_ENTER" and (vid := resolve_visitor_id(e))
    }
    visitors_billing = {
        vid
        for e in customer_events
        if (vid := resolve_visitor_id(e))
        and (
            (e.get("event_type") == "ZONE_ENTER" and is_billing_zone_event(e))
            or e.get("event_type") in (
                "BILLING_QUEUE_JOIN",
                "BILLING_QUEUE_COMPLETED",
                "BILLING_QUEUE_ABANDONED",
            )
        )
    }
    visitors_queue_served = {
        vid
        for e in customer_events
        if _queue_kind(e) == "completed" and (vid := resolve_visitor_id(e))
    }
    visitors_exit = {
        vid
        for e in customer_events
        if e.get("event_type") == "EXIT" and (vid := resolve_visitor_id(e))
    }
    purchased_sessions = [
        s for s in sessions
        if s.get("purchase_flag") and not s.get("is_staff")
    ]
    purchase_count = len(purchased_sessions)
    unique_purchasers = len({s.get("visitor_id") for s in purchased_sessions if s.get("visitor_id")})

    entry_n = len(entry_visitors) or len(visitors_with_entry)
    journey = {
        "entry": entry_n,
        "solo": solo_count,
        "group": group_count,
        "zone_browse": len(visitors_zone),
        "billing": len(visitors_billing),
        "queue_served": len(visitors_queue_served),
        "queue_abandoned": abandoned,
        "purchase": unique_purchasers or purchase_count,
        "exit": len(visitors_exit),
        "entry_to_zone_rate": round(len(visitors_zone) / entry_n * 100, 1) if entry_n else 0,
        "zone_to_billing_rate": round(len(visitors_billing) / len(visitors_zone) * 100, 1) if visitors_zone else 0,
        "billing_to_purchase_rate": round((unique_purchasers or purchase_count) / len(visitors_billing) * 100, 1) if visitors_billing else 0,
        "overall_conversion_rate": round((unique_purchasers or purchase_count) / entry_n * 100, 1) if entry_n else 0,
    }

    # —— Entry → purchase timing ——
    e2p_times: list[int] = []
    for s in purchased_sessions:
        sec = s.get("entry_to_purchase_seconds")
        if sec is not None:
            e2p_times.append(int(sec))
        elif s.get("entry_time") and s.get("purchase_time"):
            e2p_times.append(
                int((_parse_ts(s["purchase_time"]) - _parse_ts(s["entry_time"])).total_seconds())
            )
    entry_to_purchase = {
        "avg_seconds": round(sum(e2p_times) / len(e2p_times), 1) if e2p_times else None,
        "min_seconds": min(e2p_times) if e2p_times else None,
        "max_seconds": max(e2p_times) if e2p_times else None,
        "samples": len(e2p_times),
    }

    # —— Demographics from entry metadata ——
    gender_ctr: Counter[str] = Counter()
    age_ctr: Counter[str] = Counter()
    for v in entry_visitors.values():
        if v.get("gender"):
            gender_ctr[str(v["gender"])] += 1
        if v.get("age_bucket"):
            age_ctr[str(v["age_bucket"])] += 1

    # —— Per-visitor journey paths ——
    by_visitor: dict[str, list[dict]] = defaultdict(list)
    for e in customer_events:
        vid = resolve_visitor_id(e)
        if vid:
            by_visitor[vid].append(e)

    visitor_journeys = []
    for vid, evs in sorted(by_visitor.items(), key=lambda x: x[1][0].get("timestamp", "")):
        evs_sorted = sorted(evs, key=lambda x: x.get("timestamp", ""))
        steps = []
        zones_seen: list[str] = []
        for e in evs_sorted:
            et = e.get("event_type", "")
            meta = _meta(e)
            if et == "ZONE_ENTER":
                zl = _zone_label(e)
                zones_seen.append(zl)
                steps.append(f"Browse: {zl}")
            elif et == "ZONE_EXIT":
                steps.append(f"Leave: {_zone_label(e)}")
            elif "QUEUE" in et or (et == "BILLING_QUEUE_JOIN"):
                qk = _queue_kind(e)
                if qk == "completed":
                    steps.append(f"Queue served ({meta.get('wait_seconds', '?')}s wait)")
                elif qk == "abandoned":
                    steps.append(f"Queue abandoned ({meta.get('wait_seconds', '?')}s wait)")
                else:
                    steps.append("Joined billing queue")
            else:
                label = event_labels.get(et, et)
                if et == "ENTRY" and meta.get("group_size", 1) > 1:
                    steps.append(f"{label} (group ×{meta.get('group_size')})")
                else:
                    steps.append(label)

        info = entry_visitors.get(vid, {})
        purchased = any(
            s.get("purchase_flag") and s.get("visitor_id") == vid for s in sessions
        )
        visitor_journeys.append(
            {
                "visitor_id": vid,
                "visit_type": info.get("visit_type", "unknown"),
                "group_size": info.get("group_size", 1),
                "gender": info.get("gender"),
                "age_bucket": info.get("age_bucket"),
                "zones_visited": list(dict.fromkeys(zones_seen)),
                "steps": steps,
                "event_count": len(evs_sorted),
                "purchased": purchased,
            }
        )

    # —— POS linkage ——
    pos_orders = len(transactions)
    pos_revenue = sum(float(t.get("basket_value") or 0) for t in transactions)

    return {
        "store_id": store_id,
        "visitor_kpis": {
            "unique_visitors": len(entry_visitors),
            "total_entries": len(entry_events),
            "total_exits": sum(1 for e in customer_events if e.get("event_type") == "EXIT"),
            "solo_visitors": solo_count,
            "group_visitors": group_count,
            "avg_group_size": round(sum(group_sizes) / len(group_sizes), 1) if group_sizes else 0,
            "returning": sum(1 for s in sessions if s.get("is_returning")),
            "staff_events": sum(1 for e in events if e.get("is_staff")),
        },
        "journey": journey,
        "entry_to_purchase": entry_to_purchase,
        "event_breakdown": event_breakdown,
        "total_events": len(customer_events),
        "queue": {
            "completed": completed,
            "abandoned": abandoned,
            "avg_wait_seconds": round(sum(wait_times) / len(wait_times), 1) if wait_times else 0,
            "abandonment_rate": round(queue_abandon_rate, 1),
        },
        "zones": zone_stats,
        "demographics": {
            "gender": dict(gender_ctr),
            "age_bucket": dict(age_ctr),
        },
        "visitor_journeys": visitor_journeys,
        "pos_link": {
            "orders": pos_orders,
            "revenue": round(pos_revenue, 2),
        },
    }
