"""Tests for metrics engine (Supabase / memory backend)."""

from datetime import datetime, timezone

from app.metrics import compute_metrics, correlate_pos
from app.schemas import EventIn
from app.ingestion import ingest_events
from app import supabase_repository as repo


def _seed_events():
    events = [
        EventIn(event_id="m1", store_id="STORE_BLR_001", camera_id="CAM_ENTRY_01",
                visitor_id="VIS_A", event_type="ENTRY",
                timestamp=datetime(2026, 5, 31, 9, 0, tzinfo=timezone.utc)),
        EventIn(event_id="m2", store_id="STORE_BLR_001", camera_id="CAM_FLOOR_01",
                visitor_id="VIS_A", event_type="ZONE_ENTER", zone_id="SKINCARE",
                timestamp=datetime(2026, 5, 31, 9, 1, tzinfo=timezone.utc)),
        EventIn(event_id="m3", store_id="STORE_BLR_001", camera_id="CAM_FLOOR_01",
                visitor_id="VIS_A", event_type="ZONE_DWELL", zone_id="SKINCARE", dwell_ms=30000,
                timestamp=datetime(2026, 5, 31, 9, 2, tzinfo=timezone.utc)),
        EventIn(event_id="m4", store_id="STORE_BLR_001", camera_id="CAM_BILLING_01",
                visitor_id="VIS_A", event_type="ZONE_ENTER", zone_id="BILLING",
                timestamp=datetime(2026, 5, 31, 9, 5, tzinfo=timezone.utc)),
        EventIn(event_id="m5", store_id="STORE_BLR_001", camera_id="CAM_BILLING_01",
                visitor_id="VIS_A", event_type="BILLING_QUEUE_JOIN", zone_id="BILLING",
                timestamp=datetime(2026, 5, 31, 9, 5, 10, tzinfo=timezone.utc),
                metadata={"queue_depth": 3}),
        EventIn(event_id="m6", store_id="STORE_BLR_001", camera_id="CAM_ENTRY_01",
                visitor_id="VIS_B", event_type="ENTRY",
                timestamp=datetime(2026, 5, 31, 10, 0, tzinfo=timezone.utc)),
    ]
    ingest_events(events)


def test_metrics_unique_visitors():
    _seed_events()
    m = compute_metrics("STORE_BLR_001")
    assert m.unique_visitors == 2


def test_metrics_avg_dwell():
    _seed_events()
    m = compute_metrics("STORE_BLR_001")
    assert m.avg_dwell_time == 30.0


def test_pos_correlation():
    _seed_events()
    repo.upsert_transaction({
        "transaction_id": "TXN_TEST",
        "store_id": "STORE_BLR_001",
        "timestamp": datetime(2026, 5, 31, 9, 6, tzinfo=timezone.utc),
        "basket_value": 1500.0,
        "metadata": {},
    })
    converted = correlate_pos("STORE_BLR_001")
    assert converted >= 1


def test_zero_purchases():
    _seed_events()
    m = compute_metrics("STORE_BLR_001")
    assert m.conversion_rate == 0.0


def test_all_staff_excluded():
    ingest_events([
        EventIn(event_id="s1", store_id="STORE_BLR_001", camera_id="CAM_ENTRY_01",
                visitor_id="VIS_STAFF", event_type="ENTRY", is_staff=True,
                timestamp=datetime(2026, 5, 31, 9, 0, tzinfo=timezone.utc)),
    ])
    m = compute_metrics("STORE_BLR_001")
    assert m.unique_visitors == 0
