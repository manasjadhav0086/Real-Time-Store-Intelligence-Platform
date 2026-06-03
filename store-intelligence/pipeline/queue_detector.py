"""Billing queue depth detection."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass
class QueueState:
    queue_depth: int
    track_ids: list[int]


class QueueDetector:
    """Count people currently in the billing zone."""

    def __init__(self, billing_zone_id: str = "BILLING"):
        self.billing_zone_id = billing_zone_id
        self._in_queue: set[int] = set()

    def update(self, track_id: int, zone_id: Optional[str]) -> Optional[QueueState]:
        was_in = track_id in self._in_queue
        is_in = zone_id == self.billing_zone_id

        if is_in and not was_in:
            self._in_queue.add(track_id)
            return QueueState(queue_depth=len(self._in_queue), track_ids=list(self._in_queue))
        if was_in and not is_in:
            self._in_queue.discard(track_id)
            return QueueState(queue_depth=len(self._in_queue), track_ids=list(self._in_queue))
        return None

    @property
    def depth(self) -> int:
        return len(self._in_queue)
