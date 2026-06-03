"""Tests for event ingestion."""

from datetime import datetime, timezone

from app.ingestion import ingest_events
from app.schemas import EventIn


def _event(eid: str, etype: str = "ENTRY", vid: str = "VIS_001") -> EventIn:
    return EventIn(
        event_id=eid,
        store_id="STORE_BLR_001",
        camera_id="CAM_ENTRY_01",
        visitor_id=vid,
        event_type=etype,
        timestamp=datetime(2026, 5, 31, 9, 0, tzinfo=timezone.utc),
    )


def test_ingest_accepts_events(client):
    payload = {"events": [_event("test-001").model_dump(mode="json")]}
    resp = client.post("/events/ingest", json=payload)
    assert resp.status_code == 200
    assert resp.json()["accepted"] == 1


def test_duplicate_events_deduplicated(client):
    ev = _event("dup-001").model_dump(mode="json")
    client.post("/events/ingest", json={"events": [ev]})
    resp = client.post("/events/ingest", json={"events": [ev]})
    assert resp.json()["duplicates"] == 1
    assert resp.json()["accepted"] == 0


def test_partial_success(client):
    good = _event("good-001").model_dump(mode="json")
    bad = _event("good-001").model_dump(mode="json")
    resp = client.post("/events/ingest", json={"events": [good, bad]})
    data = resp.json()
    assert data["accepted"] == 1
    assert data["duplicates"] == 1


def test_empty_ingest_rejected(client):
    resp = client.post("/events/ingest", json={"events": []})
    assert resp.status_code == 400
