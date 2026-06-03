"""Zone heatmap from Supabase events (provider zone labels)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.schemas import HeatmapResponse
from app import supabase_repository as repo
from app.zone_analytics import compute_zone_visit_counts, _provider_zone_maps


def compute_heatmap(
    store_id: str,
    since: datetime | None = None,
    window_hours: int | None = None,
    *,
    events: list[dict] | None = None,
) -> HeatmapResponse:
    if since is None and window_hours is not None:
        since = datetime.now(timezone.utc) - timedelta(hours=window_hours)

    if events is None:
        events = repo.fetch_events(
            store_id,
            since=since,
            event_types=["ZONE_ENTER", "ZONE_DWELL"],
        )

    counts = compute_zone_visit_counts(events, store_id)
    _, known_labels = _provider_zone_maps()
    # Ensure every manifest zone appears (0 if no visits)
    raw = {label: counts.get(label, 0) for label in sorted(known_labels)}
    for label, count in counts.items():
        if label not in raw:
            raw[label] = count

    max_count = max(raw.values()) if raw.values() else 1
    normalized = {
        zone: round((count / max_count) * 100, 1) if max_count else 0.0
        for zone, count in raw.items()
    }
    return HeatmapResponse(zones=normalized)
