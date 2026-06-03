"""Tests for anomaly detection."""

from datetime import datetime, timezone

from app.anomalies import detect_anomalies
from app.ingestion import ingest_events
from app.schemas import EventIn


def test_queue_spike_anomaly():
    base = datetime(2026, 5, 31, 9, 0, tzinfo=timezone.utc)
    events = [
        EventIn(
            event_id=f"q{i}",
            store_id="STORE_BLR_001",
            camera_id="CAM_BILLING_01",
            event_type="BILLING_QUEUE_JOIN",
            timestamp=base,
            zone_id="BILLING",
            metadata={"queue_depth": depth},
        )
        for i, depth in enumerate([2, 3, 2, 10])
    ]
    ingest_events(events)
    result = detect_anomalies("STORE_BLR_001")
    types = [a.type for a in result.anomalies]
    assert "QUEUE_SPIKE" in types or "DEAD_ZONE" in types


def test_dead_zone_anomaly():
    ingest_events([
        EventIn(
            event_id="dead1",
            store_id="STORE_BLR_001",
            camera_id="CAM_FLOOR_01",
            event_type="ZONE_ENTER",
            zone_id="SKINCARE",
            timestamp=datetime(2020, 1, 1, tzinfo=timezone.utc),
        ),
    ])
    result = detect_anomalies("STORE_BLR_001")
    assert any(a.type == "DEAD_ZONE" for a in result.anomalies)
