"""Event ingestion into Supabase."""

from __future__ import annotations

from app.schemas import EventIn, IngestResult
from app import supabase_repository as repo


def ingest_events(events: list[EventIn]) -> IngestResult:
    accepted = 0
    duplicates = 0
    errors: list[dict] = []

    for event in events:
        try:
            if repo.event_exists(event.event_id):
                duplicates += 1
                continue
            repo.upsert_event_row(event)
            accepted += 1
        except Exception as exc:
            errors.append({"event_id": event.event_id, "error": str(exc)})

    return IngestResult(accepted=accepted, duplicates=duplicates, errors=errors)
