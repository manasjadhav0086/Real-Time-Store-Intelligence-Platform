"""Rule-based staff detection."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from pipeline.constants import STAFF_MIN_DURATION_SECONDS, STAFF_MIN_VISITS, STAFF_MIN_ZONES
from pipeline.session_manager import SessionManager


@dataclass
class TrackStats:
    visit_count: int = 0
    zones_seen: set[str] = field(default_factory=set)
    first_seen: Optional[datetime] = None
    last_seen: Optional[datetime] = None
    flagged_staff: bool = False


class StaffDetector:
    """
    Mark tracks as staff if they:
    - appear frequently across sessions
    - visit many zones repeatedly
    - have long cumulative presence
    """

    def __init__(
        self,
        min_visits: int = STAFF_MIN_VISITS,
        min_zones: int = STAFF_MIN_ZONES,
        min_duration_seconds: float = STAFF_MIN_DURATION_SECONDS,
    ):
        self.min_visits = min_visits
        self.min_zones = min_zones
        self.min_duration_seconds = min_duration_seconds
        self._track_stats: dict[int, TrackStats] = {}

    def _stats(self, track_id: int) -> TrackStats:
        if track_id not in self._track_stats:
            self._track_stats[track_id] = TrackStats()
        return self._track_stats[track_id]

    def record_zone_visit(self, track_id: int, zone_id: str, timestamp: datetime) -> None:
        stats = self._stats(track_id)
        stats.zones_seen.add(zone_id)
        if stats.first_seen is None:
            stats.first_seen = timestamp
        stats.last_seen = timestamp

    def record_entry(self, track_id: int, timestamp: datetime) -> None:
        stats = self._stats(track_id)
        stats.visit_count += 1
        if stats.first_seen is None:
            stats.first_seen = timestamp
        stats.last_seen = timestamp

    def is_staff(self, track_id: int) -> bool:
        stats = self._stats(track_id)
        if stats.flagged_staff:
            return True
        duration = 0.0
        if stats.first_seen and stats.last_seen:
            duration = (stats.last_seen - stats.first_seen).total_seconds()
        if (
            stats.visit_count >= self.min_visits
            and len(stats.zones_seen) >= self.min_zones
            and duration >= self.min_duration_seconds
        ):
            stats.flagged_staff = True
            return True
        return False

    def apply_to_session(self, track_id: int, session_manager: SessionManager) -> bool:
        session = session_manager.get_active_session(track_id)
        if session is None:
            return False
        if self.is_staff(track_id):
            session.is_staff = True
            session_manager.mark_staff(session.session_id)
            return True
        return False
