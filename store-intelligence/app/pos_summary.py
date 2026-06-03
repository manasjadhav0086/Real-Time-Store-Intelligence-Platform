"""POS summaries from Supabase transactions."""

from __future__ import annotations

from collections import Counter
from datetime import datetime

from app import supabase_repository as repo


def _parse_ts(value: str | datetime) -> datetime:
    if isinstance(value, datetime):
        return value
    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))


def compute_pos_summary(
    store_id: str,
    since: datetime | None = None,
    *,
    transactions: list[dict] | None = None,
) -> dict:
    txs = transactions if transactions is not None else repo.fetch_transactions(store_id, since=since)

    revenue = sum(float(t.get("basket_value") or 0) for t in txs)
    orders = len(txs)
    avg_basket = revenue / orders if orders else 0.0

    brand_totals: Counter[str] = Counter()
    for tx in txs:
        meta = tx.get("metadata") or {}
        if isinstance(meta, str):
            import json
            meta = json.loads(meta)
        for brand, amount in (meta.get("brands") or {}).items():
            brand_totals[brand] += float(amount)

    top_brands = [
        {"brand": brand, "revenue": round(amount, 2)}
        for brand, amount in brand_totals.most_common(5)
    ]

    hourly: dict[int, float] = {}
    for tx in txs:
        h = _parse_ts(tx["timestamp"]).hour
        hourly[h] = hourly.get(h, 0) + float(tx.get("basket_value") or 0)

    return {
        "store_id": store_id,
        "orders": orders,
        "revenue": round(revenue, 2),
        "avg_basket": round(avg_basket, 2),
        "top_brands": top_brands,
        "hourly_revenue": {str(k): round(v, 2) for k, v in sorted(hourly.items())},
    }
