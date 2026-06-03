"""Tests for health endpoint."""

from datetime import datetime, timezone

from app.health import get_health
from app.ingestion import ingest_events
from app.schemas import EventIn


def test_health_no_events():
    h = get_health()
    assert h.stale_feed is True


def test_health_with_recent_event():
    ingest_events([
        EventIn(
            event_id="h1",
            store_id="STORE_BLR_001",
            camera_id="CAM_ENTRY_01",
            event_type="ENTRY",
            visitor_id="VIS_H",
            timestamp=datetime.now(timezone.utc),
        ),
    ])
    h = get_health()
    assert h.last_event_timestamp is not None


def test_health_endpoint(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert "status" in resp.json()
