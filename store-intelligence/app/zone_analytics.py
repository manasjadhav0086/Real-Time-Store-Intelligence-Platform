"""Zone visit counts aligned with store_manifest provider zones."""

from __future__ import annotations

from collections import Counter

from app.visitor_resolve import event_metadata


def _provider_zone_maps() -> tuple[dict[str, str], set[str]]:
    """Map zone_id / labels → display label for Brigade Road zones."""
    from app.store_manifest import provider_zones

    id_to_label: dict[str, str] = {}
    known_labels: set[str] = set()
    for z in provider_zones() or []:
        label = z.get("label") or z.get("zone_id", "")
        zid = z.get("zone_id", "")
        if zid:
            id_to_label[zid] = label
        if label:
            known_labels.add(label)
            id_to_label[label] = label
    # Legacy internal zone ids → provider labels
    legacy = {
        "SKINCARE": "Left Shelf",
        "MAKEUP": "Center Display",
        "HAIRCARE": "Lipstick Aisle",
        "BILLING": "Billing Counter Queue",
        "ENTRANCE": "Entrance",
    }
    for old, label in legacy.items():
        id_to_label.setdefault(old, label)
        known_labels.add(label)
    return id_to_label, known_labels


def zone_label_for_event(event: dict) -> str | None:
    zid = (event.get("zone_id") or "").strip()
    meta = event_metadata(event)
    name = (meta.get("zone_name") or "").strip()
    id_to_label, _ = _provider_zone_maps()

    if zid in id_to_label:
        return id_to_label[zid]
    if name in id_to_label:
        return id_to_label[name]
    if zid:
        return zid
    if name:
        return name
    return None


def is_billing_zone_event(event: dict) -> bool:
    zid = (event.get("zone_id") or "").upper()
    meta = event_metadata(event)
    name = (meta.get("zone_name") or "").upper()
    et = event.get("event_type") or ""
    if et in ("BILLING_QUEUE_COMPLETED", "BILLING_QUEUE_ABANDONED", "BILLING_QUEUE_JOIN"):
        return True
    return zid == "BILLING" or "BILLING" in zid or "BILLING" in name


def compute_zone_visit_counts(events: list[dict], store_id: str = "ST1008") -> dict[str, int]:
    """Count ZONE_ENTER events per manifest zone label."""
    _ = store_id
    counts: Counter[str] = Counter()
    for e in events:
        if e.get("event_type") != "ZONE_ENTER" or e.get("is_staff"):
            continue
        label = zone_label_for_event(e)
        if label:
            counts[label] += 1
    return dict(counts)
