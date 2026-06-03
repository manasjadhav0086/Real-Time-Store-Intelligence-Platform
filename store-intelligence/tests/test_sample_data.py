"""Tests for provider sample data normalization."""

from pathlib import Path

from app.sample_data import load_pos_transactions, load_provider_events_jsonl, normalize_provider_event


def test_normalize_entry_event():
    raw = {
        "event_type": "entry",
        "id_token": "ID_60001",
        "store_code": "store_1076",
        "camera_id": "cam1",
        "event_timestamp": "2026-03-08T18:10:05.120000",
        "is_staff": False,
    }
    ev = normalize_provider_event(raw)
    assert ev is not None
    assert ev.event_type == "ENTRY"
    assert ev.visitor_id == "ID_60001"
    assert ev.store_id == "ST1076"


def test_normalize_zone_event():
    raw = {
        "event_type": "zone_entered",
        "track_id": 101,
        "store_id": "ST1076",
        "camera_id": "CAM2",
        "zone_id": "Z01",
        "zone_name": "Left Shelf",
        "zone_type": "SHELF",
        "event_time": "2026-03-08T18:10:45.280000",
    }
    ev = normalize_provider_event(raw)
    assert ev is not None
    assert ev.event_type == "ZONE_ENTER"
    assert ev.zone_id == "Left Shelf"


def test_normalize_queue_billing_zone():
    raw = {
        "event_type": "queue_abandoned",
        "queue_event_id": "q1",
        "track_id": 101,
        "store_id": "ST1076",
        "zone_type": "BILLING",
        "zone_name": "Billing Counter Queue",
        "queue_join_ts": "2026-03-08T18:12:58.240000",
        "queue_exit_ts": "2026-03-08T18:14:02.880000",
        "abandoned": True,
        "queue_position_at_join": 4,
        "wait_seconds": 65,
    }
    ev = normalize_provider_event(raw)
    assert ev is not None
    assert ev.zone_id == "BILLING"
    assert ev.metadata["abandoned"] is True


def test_load_sample_events_file():
    path = Path(__file__).resolve().parent.parent / "data" / "sample_events.jsonl"
    if not path.exists():
        return
    events = load_provider_events_jsonl(path, "ST1008")
    assert len(events) >= 10
    assert all(e.store_id == "ST1008" for e in events)


def test_load_pos_sample_csv():
    path = Path(__file__).resolve().parent.parent / "data" / "pos_sample.csv"
    if not path.exists():
        return
    txs = load_pos_transactions(path)
    assert len(txs) > 0
    assert txs[0]["basket_value"] > 0
    assert "brands" in txs[0]
