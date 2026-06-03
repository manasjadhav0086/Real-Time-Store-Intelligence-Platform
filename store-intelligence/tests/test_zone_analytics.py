from datetime import datetime, timezone

from app.ingestion import ingest_events
from app.schemas import EventIn
from app.zone_analytics import compute_zone_visit_counts, is_billing_zone_event


def test_zone_visit_counts_provider_labels():
    base = datetime(2026, 3, 8, 18, 10, tzinfo=timezone.utc)
    ingest_events(
        [
            EventIn(
                event_id="z1",
                store_id="ST1008",
                visitor_id="TRK_1",
                event_type="ZONE_ENTER",
                timestamp=base,
                zone_id="Left Shelf",
                metadata={"zone_name": "Left Shelf"},
            ),
            EventIn(
                event_id="z2",
                store_id="ST1008",
                visitor_id="TRK_2",
                event_type="ZONE_ENTER",
                timestamp=base,
                zone_id="Center Display",
                metadata={"zone_name": "Center Display"},
            ),
        ]
    )
    from app import supabase_repository as repo

    events = repo.fetch_events("ST1008")
    counts = compute_zone_visit_counts(events, "ST1008")
    assert counts.get("Left Shelf", 0) >= 1
    assert counts.get("Center Display", 0) >= 1


def test_billing_zone_detection():
    e = {
        "event_type": "ZONE_ENTER",
        "zone_id": "Billing Counter Queue",
        "metadata": {"zone_name": "Billing Counter Queue"},
    }
    assert is_billing_zone_event(e)
