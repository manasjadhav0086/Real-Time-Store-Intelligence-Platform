"""Tests for behaviour analytics."""

from datetime import datetime, timezone

from app.behavior_analytics import compute_behavior_analytics
from app.ingestion import ingest_events
from app.schemas import EventIn


def _seed_sample_journey():
    base = datetime(2026, 3, 8, 18, 10, tzinfo=timezone.utc)
    events = [
        EventIn(event_id="b1", store_id="ST1008", visitor_id="ID_A", event_type="ENTRY",
                timestamp=base, metadata={"group_size": 1}),
        EventIn(event_id="b2", store_id="ST1008", visitor_id="ID_B", event_type="ENTRY",
                timestamp=base, metadata={"group_id": "G1", "group_size": 2}),
        EventIn(event_id="b3", store_id="ST1008", visitor_id="TRK_1", event_type="ZONE_ENTER",
                timestamp=base, zone_id="Left Shelf",
                metadata={"zone_name": "Left Shelf"}),
        EventIn(event_id="b4", store_id="ST1008", visitor_id="TRK_1", event_type="ZONE_EXIT",
                timestamp=datetime(2026, 3, 8, 18, 11, tzinfo=timezone.utc),
                zone_id="Left Shelf", metadata={"zone_name": "Left Shelf"}),
        EventIn(event_id="b5", store_id="ST1008", visitor_id="TRK_1", event_type="BILLING_QUEUE_COMPLETED",
                timestamp=datetime(2026, 3, 8, 18, 13, tzinfo=timezone.utc), zone_id="BILLING",
                metadata={"wait_seconds": 10, "abandoned": False}),
        EventIn(event_id="b6", store_id="ST1008", visitor_id="ID_A", event_type="EXIT",
                timestamp=datetime(2026, 3, 8, 18, 14, tzinfo=timezone.utc)),
    ]
    ingest_events(events)


def test_behavior_visitor_kpis():
    _seed_sample_journey()
    b = compute_behavior_analytics("ST1008")
    assert b["visitor_kpis"]["unique_visitors"] == 2
    assert b["visitor_kpis"]["solo_visitors"] == 1
    assert b["visitor_kpis"]["group_visitors"] == 1


def test_behavior_event_breakdown():
    _seed_sample_journey()
    b = compute_behavior_analytics("ST1008")
    types = {e["event_type"]: e["count"] for e in b["event_breakdown"]}
    assert types.get("ENTRY", 0) >= 2
    assert types.get("ZONE_ENTER", 0) >= 1


def test_behavior_journey_funnel():
    _seed_sample_journey()
    b = compute_behavior_analytics("ST1008")
    assert b["journey"]["entry"] >= 2
    assert b["journey"]["zone_browse"] >= 1
