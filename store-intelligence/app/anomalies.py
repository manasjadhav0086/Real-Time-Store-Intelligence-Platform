"""Anomaly detection from Supabase data."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.metrics import compute_metrics
from app import supabase_repository as repo
from app.schemas import AnomaliesResponse, AnomalyItem


def _parse_ts(value: str | datetime) -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))


def detect_anomalies(store_id: str) -> AnomaliesResponse:
    anomalies: list[AnomalyItem] = []
    now = datetime.now(timezone.utc)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    week_ago = now - timedelta(days=7)

    metrics = compute_metrics(store_id)

    queue_events = repo.fetch_events(
        store_id, since=today_start, event_types=["BILLING_QUEUE_JOIN"]
    )
    depths = []
    for ev in queue_events:
        meta = ev.get("metadata") or {}
        depths.append(meta.get("queue_depth") or ev.get("queue_depth") or 0)

    if depths:
        avg_depth = sum(depths) / len(depths)
        current_depth = metrics.queue_depth
        if avg_depth > 0 and current_depth > 2 * avg_depth:
            anomalies.append(
                AnomalyItem(
                    severity="WARN",
                    type="QUEUE_SPIKE",
                    message=f"Queue depth {current_depth} exceeds 2x average ({avg_depth:.1f})",
                    suggested_action="Open additional billing counter",
                    value=float(current_depth),
                )
            )

    today_metrics = compute_metrics(store_id, since=today_start)
    week_metrics = compute_metrics(store_id, since=week_ago)
    if (
        week_metrics.conversion_rate > 0
        and today_metrics.conversion_rate < week_metrics.conversion_rate * 0.7
    ):
        anomalies.append(
            AnomalyItem(
                severity="WARN",
                type="CONVERSION_DROP",
                message=(
                    f"Today's conversion {today_metrics.conversion_rate}% "
                    f"below 7-day avg {week_metrics.conversion_rate}%"
                ),
                suggested_action="Review staffing and in-store promotions",
                value=today_metrics.conversion_rate,
            )
        )

    dead_threshold = now - timedelta(minutes=30)
    all_zone_events = repo.fetch_events(store_id, event_types=["ZONE_ENTER"])
    for zone_id in ["SKINCARE", "MAKEUP", "HAIRCARE", "BILLING"]:
        zone_ts = [
            _parse_ts(e["timestamp"])
            for e in all_zone_events
            if e.get("zone_id") == zone_id
        ]
        last_visit = max(zone_ts) if zone_ts else None
        if last_visit is None or last_visit < dead_threshold:
            anomalies.append(
                AnomalyItem(
                    severity="INFO",
                    type="DEAD_ZONE",
                    message=f"No visits in {zone_id} for 30+ minutes",
                    suggested_action=f"Check {zone_id} zone camera feed and merchandising",
                )
            )

    return AnomaliesResponse(store_id=store_id, anomalies=anomalies)
