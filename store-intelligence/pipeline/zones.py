"""Store zone definitions and point-in-polygon mapping."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from app.config import settings


def _point_in_polygon(x: float, y: float, polygon: list[list[float]]) -> bool:
    """Ray casting algorithm for normalized coordinates."""
    inside = False
    n = len(polygon)
    j = n - 1
    for i in range(n):
        xi, yi = polygon[i]
        xj, yj = polygon[j]
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi):
            inside = not inside
        j = i
    return inside


class ZoneMapper:
    """Map bbox foot-point to store zones."""

    def __init__(self, zones_path: Optional[str] = None, store_id: str = "STORE_BLR_001"):
        path = Path(zones_path or settings.zones_path)
        all_zones = json.loads(path.read_text())
        self.store_id = store_id
        self.zones = all_zones.get(store_id, {})

    def bbox_foot_point(self, bbox: list[float], frame_width: int, frame_height: int) -> tuple[float, float]:
        x1, y1, x2, y2 = bbox
        cx = (x1 + x2) / 2.0 / frame_width
        cy = y2 / frame_height
        return cx, cy

    def zone_for_bbox(
        self, bbox: list[float], frame_width: int, frame_height: int
    ) -> Optional[str]:
        x, y = self.bbox_foot_point(bbox, frame_width, frame_height)
        for zone_id, zone_data in self.zones.items():
            if _point_in_polygon(x, y, zone_data["polygon"]):
                return zone_id
        return None

    def all_zone_ids(self) -> list[str]:
        return list(self.zones.keys())
