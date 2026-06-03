"""Entry/exit line crossing and visitor session lifecycle."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional
from uuid import uuid4


@dataclass
class VisitorSession:
    session_id: str
    visitor_id: str
    track_id: int
    entry_time: datetime
    exit_time: Optional[datetime] = None
    zones_visited: set[str] = field(default_factory=set)
    purchase_flag: bool = False
    is_staff: bool = False
    is_returning: bool = False
    visit_count: int = 1
    recognition_confidence: float = 0.0
    recognition_method: str = "new"
    total_dwell_ms: int = 0

    @property
    def session_duration_seconds(self) -> Optional[float]:
        if self.exit_time is None:
            return None
        return (self.exit_time - self.entry_time).total_seconds()

    def close(self, exit_time: datetime) -> None:
        self.exit_time = exit_time


class EntryExitDetector:
    """
    Detect entry/exit via threshold line crossing.
    Line is horizontal at y = line_y (normalized 0-1).
    Moving from above to below = ENTRY; below to above = EXIT.
    """

    def __init__(self, line_y: float = 0.35):
        self.line_y = line_y
        self._last_side: dict[int, str] = {}

    def _side(self, y_norm: float) -> str:
        return "INSIDE" if y_norm >= self.line_y else "OUTSIDE"

    def check_crossing(
        self, track_id: int, y_norm: float
    ) -> Optional[str]:
        side = self._side(y_norm)
        prev = self._last_side.get(track_id)
        self._last_side[track_id] = side
        if prev is None:
            return None
        if prev == "OUTSIDE" and side == "INSIDE":
            return "ENTRY"
        if prev == "INSIDE" and side == "OUTSIDE":
            return "EXIT"
        return None


class SessionManager:
    """Create and close visitor sessions on ENTRY/EXIT events."""

    def __init__(self, store_id: str = "STORE_BLR_001"):
        self.store_id = store_id
        self.sessions: dict[str, VisitorSession] = {}
        self.active_by_track: dict[int, str] = {}
        self._visitor_counter = 0

    def _next_visitor_id(self) -> str:
        self._visitor_counter += 1
        return f"VIS_{self._visitor_counter:03d}"

    def on_entry(
        self,
        track_id: int,
        timestamp: datetime,
        visitor_id: Optional[str] = None,
        is_returning: bool = False,
        visit_count: int = 1,
        recognition_confidence: float = 0.0,
        recognition_method: str = "new",
    ) -> VisitorSession:
        if visitor_id is None:
            visitor_id = self._next_visitor_id()
        session = VisitorSession(
            session_id=str(uuid4()),
            visitor_id=visitor_id,
            track_id=track_id,
            entry_time=timestamp,
            is_returning=is_returning,
            visit_count=visit_count,
            recognition_confidence=recognition_confidence,
            recognition_method=recognition_method,
        )
        self.sessions[session.session_id] = session
        self.active_by_track[track_id] = session.session_id
        return session

    def on_exit(self, track_id: int, timestamp: datetime) -> Optional[VisitorSession]:
        session_id = self.active_by_track.pop(track_id, None)
        if session_id is None:
            return None
        session = self.sessions[session_id]
        session.close(timestamp)
        return session

    def get_active_session(self, track_id: int) -> Optional[VisitorSession]:
        session_id = self.active_by_track.get(track_id)
        if session_id is None:
            return None
        return self.sessions.get(session_id)

    def mark_staff(self, session_id: str) -> None:
        if session_id in self.sessions:
            self.sessions[session_id].is_staff = True

    def mark_purchase(self, session_id: str) -> None:
        if session_id in self.sessions:
            self.sessions[session_id].purchase_flag = True
