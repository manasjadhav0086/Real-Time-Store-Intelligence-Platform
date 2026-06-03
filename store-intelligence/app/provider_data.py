"""POC metrics read directly from data-provided files — never from CCTV / live streams."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from app.config import settings
from app.pos_summary import compute_pos_summary
from app.sample_data import load_pos_transactions, load_provider_events_jsonl
from app.store_manifest import data_provided_path


def _events_jsonl_path() -> Path | None:
    path = data_provided_path("events_jsonl")
    if path and path.exists():
        return path
    for candidate in (
        Path(settings.sample_events_path),
        Path(settings.events_jsonl_path),
    ):
        if candidate.exists():
            return candidate
    return None


def _pos_csv_path() -> Path | None:
    path = data_provided_path("pos_csv")
    if path and path.exists():
        return path
    for candidate in (
        Path(settings.pos_sample_path),
        Path(settings.pos_csv_path),
    ):
        if candidate.exists():
            return candidate
    return None


def compute_provider_jsonl_summary(store_id: str) -> dict:
    """Event counts from sample JSONL on disk only."""
    path = _events_jsonl_path()
    if not path:
        return {
            "linked": False,
            "source": "data-provided",
            "camera_independent": True,
            "path": None,
            "event_count": 0,
            "entry_count": 0,
            "exit_count": 0,
            "zone_enter_count": 0,
            "queue_event_count": 0,
        }

    events = load_provider_events_jsonl(path, store_id)
    types = Counter(e.event_type for e in events)
    queue_types = {
        "BILLING_QUEUE_COMPLETED",
        "BILLING_QUEUE_ABANDONED",
        "BILLING_QUEUE_JOIN",
    }
    queue_count = sum(types.get(t, 0) for t in queue_types)

    return {
        "linked": True,
        "source": "data-provided",
        "camera_independent": True,
        "path": path.name,
        "event_count": len(events),
        "entry_count": types.get("ENTRY", 0),
        "exit_count": types.get("EXIT", 0),
        "zone_enter_count": types.get("ZONE_ENTER", 0),
        "zone_exit_count": types.get("ZONE_EXIT", 0),
        "queue_event_count": queue_count,
    }


def compute_provider_pos_summary(store_id: str) -> dict:
    """Revenue and orders from POS CSV on disk only."""
    path = _pos_csv_path()
    if not path:
        summary = compute_pos_summary(store_id, transactions=[])
        summary["linked"] = False
        summary["source"] = "data-provided"
        summary["camera_independent"] = True
        summary["path"] = None
        return summary

    rows = load_pos_transactions(path, store_id)
    txs = []
    for row in rows:
        meta: dict = {}
        if row.get("brands"):
            meta["brands"] = row["brands"]
        if row.get("line_items"):
            meta["line_items"] = row["line_items"]
        ts = row["timestamp"]
        txs.append(
            {
                "transaction_id": row["transaction_id"],
                "store_id": row["store_id"],
                "timestamp": ts.isoformat() if hasattr(ts, "isoformat") else str(ts),
                "basket_value": row["basket_value"],
                "metadata": meta,
            }
        )

    summary = compute_pos_summary(store_id, transactions=txs)
    summary["linked"] = True
    summary["source"] = "data-provided"
    summary["camera_independent"] = True
    summary["path"] = path.name
    return summary


def load_provider_dashboard_data(store_id: str) -> dict:
    return {
        "jsonl": compute_provider_jsonl_summary(store_id),
        "pos": compute_provider_pos_summary(store_id),
    }
