"""Tests for funnel analytics."""

from datetime import datetime, timezone

from app.funnel import compute_funnel
from app.ingestion import ingest_events
from app.schemas import EventIn


def test_funnel_counts():
    events = [
        EventIn(event_id="f1", store_id="STORE_BLR_001", camera_id="CAM_ENTRY_01",
                visitor_id="VIS_A", event_type="ENTRY",
                timestamp=datetime(2026, 5, 31, 9, 0, tzinfo=timezone.utc)),
        EventIn(event_id="f2", store_id="STORE_BLR_001", camera_id="CAM_FLOOR_01",
                visitor_id="VIS_A", event_type="ZONE_ENTER", zone_id="SKINCARE",
                timestamp=datetime(2026, 5, 31, 9, 1, tzinfo=timezone.utc)),
        EventIn(event_id="f3", store_id="STORE_BLR_001", camera_id="CAM_BILLING_01",
                visitor_id="VIS_A", event_type="ZONE_ENTER", zone_id="BILLING",
                timestamp=datetime(2026, 5, 31, 9, 5, tzinfo=timezone.utc)),
    ]
    ingest_events(events)
    funnel = compute_funnel("STORE_BLR_001")
    assert funnel.entry == 1
    assert funnel.zone_visit == 1
    assert funnel.billing == 1


def test_funnel_empty_store():
    funnel = compute_funnel("STORE_BLR_001")
    assert funnel.entry == 0
