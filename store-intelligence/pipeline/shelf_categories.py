"""Shelf zone categories mapped to store layout."""

from __future__ import annotations

import json
from pathlib import Path

SHELF_CATEGORIES = {
    "ENTRANCE": {"category": "entry", "label": "Entrance", "color": "#94a3b8"},
    "SKINCARE": {"category": "skincare", "label": "Skincare / K-Beauty", "color": "#22c55e"},
    "MAKEUP": {"category": "makeup", "label": "Makeup Wall", "color": "#f97316"},
    "HAIRCARE": {"category": "haircare", "label": "Haircare", "color": "#eab308"},
    "BILLING": {"category": "billing", "label": "Billing Counter", "color": "#3b82f6"},
    "BACK_OFFICE": {"category": "staff", "label": "Back Office", "color": "#64748b"},
}


def shelf_category(zone_id: str | None) -> str | None:
    if not zone_id:
        return None
    return SHELF_CATEGORIES.get(zone_id, {}).get("category")


def shelf_label(zone_id: str | None) -> str | None:
    if not zone_id:
        return None
    return SHELF_CATEGORIES.get(zone_id, {}).get("label")


def load_shelf_zones(zones_path: str, store_id: str = "ST1008") -> list[dict]:
    path = Path(zones_path)
    if not path.exists():
        return [
            {"zone_id": k, **v, "brands": []}
            for k, v in SHELF_CATEGORIES.items()
        ]
    data = json.loads(path.read_text())
    store_zones = data.get(store_id) or data.get("STORE_BLR_001") or {}
    result = []
    for zone_id, zd in store_zones.items():
        meta = SHELF_CATEGORIES.get(zone_id, {})
        result.append({
            "zone_id": zone_id,
            "label": zd.get("label", meta.get("label", zone_id)),
            "category": meta.get("category", "other"),
            "brands": zd.get("brands", []),
            "color": meta.get("color", "#6366f1"),
            "polygon": zd.get("polygon"),
        })
    return result
