"""Seed Supabase with sample events and POS when tables are empty."""

from __future__ import annotations

import logging
from pathlib import Path

from app.config import settings
from app.ingestion import ingest_events
from app.metrics import correlate_pos
from app.sample_data import load_pos_transactions, load_provider_events_jsonl
from app import supabase_repository as repo

logger = logging.getLogger(__name__)


def _has_zone_events(store_id: str) -> bool:
    zone_events = repo.fetch_events(store_id, event_types=["ZONE_ENTER"])
    return len(zone_events) > 0


def _ingest_provider_file(store_id: str, events_path: Path) -> int:
    events = load_provider_events_jsonl(events_path, store_id)
    if not events:
        return 0
    result = ingest_events(events)
    logger.info(
        "Provider ingest %s: accepted=%s dup=%s",
        events_path.name,
        result.accepted,
        result.duplicates,
    )
    return result.accepted


def load_seed_data_if_empty() -> None:
    store_id = settings.default_store_id

    try:
        from app.store_manifest import data_provided_path

        if repo.count_events(store_id) == 0:
            events_path = data_provided_path("events_jsonl")
            if not events_path:
                events_path = Path(settings.sample_events_path)
            if not events_path.exists():
                events_path = Path(settings.events_jsonl_path)
            if events_path.exists():
                events = load_provider_events_jsonl(events_path, store_id)
                if events:
                    result = ingest_events(events)
                    logger.info(
                        "Seeded %s events (dup=%s err=%s)",
                        result.accepted,
                        result.duplicates,
                        len(result.errors),
                    )
                    correlate_pos(store_id)

        # Zone / queue sample rows — load when missing (common if CCTV filled events first)
        events_path = data_provided_path("events_jsonl")
        if not events_path:
            events_path = Path(settings.sample_events_path)
        if events_path.exists() and not _has_zone_events(store_id):
            _ingest_provider_file(store_id, events_path)

        if repo.count_transactions(store_id) == 0:
            pos_path = data_provided_path("pos_csv")
            if not pos_path:
                pos_path = Path(settings.pos_sample_path)
            if not pos_path.exists():
                pos_path = Path(settings.pos_csv_path)
            if pos_path.exists():
                for row in load_pos_transactions(pos_path, store_id):
                    meta = {}
                    if row.get("brands"):
                        meta["brands"] = row["brands"]
                    if row.get("line_items"):
                        meta["line_items"] = row["line_items"]
                    repo.upsert_transaction(
                        {
                            "transaction_id": row["transaction_id"],
                            "store_id": row["store_id"],
                            "timestamp": row["timestamp"],
                            "basket_value": row["basket_value"],
                            "order_id": row["transaction_id"],
                            "metadata": meta,
                        }
                    )
                correlate_pos(store_id)
                logger.info("Seeded POS transactions for %s", store_id)

        from app.dashboard_cache import invalidate_store

        invalidate_store(store_id)
    except Exception as exc:
        logger.warning("Seed data skipped: %s", exc)
