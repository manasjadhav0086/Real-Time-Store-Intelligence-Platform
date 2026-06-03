"""Detect solo vs group visitors via spatial clustering at entry."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional
from uuid import uuid4

import numpy as np


@dataclass
class GroupInfo:
    group_id: str
    size: int
    visit_type: str  # solo | group
    track_ids: list[int] = field(default_factory=list)


class GroupDetector:
    """Cluster nearby tracks within proximity threshold to detect group entry."""

    def __init__(self, proximity_px: float = 120.0, min_group_size: int = 2):
        self.proximity_px = proximity_px
        self.min_group_size = min_group_size
        self._active_groups: dict[str, GroupInfo] = {}
        self._track_to_group: dict[int, str] = {}

    @staticmethod
    def _bbox_center(bbox: list[float]) -> tuple[float, float]:
        x1, y1, x2, y2 = bbox
        return (x1 + x2) / 2, (y1 + y2) / 2

    def classify_entry_batch(
        self, track_bboxes: dict[int, list[float]]
    ) -> dict[int, GroupInfo]:
        """When multiple tracks cross entry line in same frame window."""
        if not track_bboxes:
            return {}

        track_ids = list(track_bboxes.keys())
        centers = np.array([self._bbox_center(track_bboxes[tid]) for tid in track_ids])

        assigned: dict[int, GroupInfo] = {}
        used = set()

        for i, tid in enumerate(track_ids):
            if tid in used:
                continue
            cluster = [tid]
            for j, other in enumerate(track_ids):
                if i == j or other in used:
                    continue
                dist = np.linalg.norm(centers[i] - centers[j])
                if dist <= self.proximity_px:
                    cluster.append(other)
            used.update(cluster)

            group_id = f"GRP_{uuid4().hex[:8]}"
            size = len(cluster)
            visit_type = "group" if size >= self.min_group_size else "solo"
            info = GroupInfo(group_id=group_id, size=size, visit_type=visit_type, track_ids=cluster)
            self._active_groups[group_id] = info
            for t in cluster:
                self._track_to_group[t] = group_id
                assigned[t] = info

        return assigned

    def get_group_for_track(self, track_id: int) -> Optional[GroupInfo]:
        gid = self._track_to_group.get(track_id)
        if gid:
            return self._active_groups.get(gid)
        return None
