"""Structured event generation with challenge-compliant schema."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional
from uuid import uuid4

from pipeline.constants import EventType


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class EventGenerator:
    """Build and persist events to JSONL."""

    def __init__(
        self,
        store_id: str,
        camera_id: str,
        output_path: str,
    ):
        self.store_id = store_id
        self.camera_id = camera_id
        self.output_path = Path(output_path)
        self.output_path.parent.mkdir(parents=True, exist_ok=True)
        self.events: list[dict[str, Any]] = []

    def create_event(
        self,
        event_type: str,
        visitor_id: Optional[str] = None,
        timestamp: Optional[datetime] = None,
        zone_id: Optional[str] = None,
        dwell_ms: int = 0,
        is_staff: bool = False,
        confidence: float = 0.95,
        metadata: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        event = {
            "event_id": str(uuid4()),
            "store_id": self.store_id,
            "camera_id": self.camera_id,
            "visitor_id": visitor_id,
            "event_type": event_type,
            "timestamp": (timestamp or _utc_now()).isoformat(),
            "zone_id": zone_id,
            "dwell_ms": dwell_ms,
            "is_staff": is_staff,
            "confidence": confidence,
            "metadata": metadata or {},
        }
        self.events.append(event)
        return event

    def flush(self) -> int:
        if not self.events:
            return 0
        with self.output_path.open("a") as f:
            for event in self.events:
                f.write(json.dumps(event) + "\n")
        count = len(self.events)
        self.events.clear()
        return count

    def entry(self, visitor_id: str, confidence: float = 0.95, **kwargs) -> dict:
        return self.create_event(
            EventType.ENTRY.value, visitor_id=visitor_id, confidence=confidence, **kwargs
        )

    def exit(self, visitor_id: str, confidence: float = 0.95, **kwargs) -> dict:
        return self.create_event(
            EventType.EXIT.value, visitor_id=visitor_id, confidence=confidence, **kwargs
        )

    def reentry(self, visitor_id: str, metadata: dict, **kwargs) -> dict:
        return self.create_event(
            EventType.REENTRY.value,
            visitor_id=visitor_id,
            metadata=metadata,
            **kwargs,
        )

    def zone_enter(self, visitor_id: str, zone_id: str, **kwargs) -> dict:
        return self.create_event(
            EventType.ZONE_ENTER.value,
            visitor_id=visitor_id,
            zone_id=zone_id,
            **kwargs,
        )

    def zone_dwell(self, visitor_id: str, zone_id: str, dwell_ms: int, **kwargs) -> dict:
        return self.create_event(
            EventType.ZONE_DWELL.value,
            visitor_id=visitor_id,
            zone_id=zone_id,
            dwell_ms=dwell_ms,
            **kwargs,
        )

    def billing_queue(self, queue_depth: int, visitor_id: Optional[str] = None, **kwargs) -> dict:
        return self.create_event(
            EventType.BILLING_QUEUE_JOIN.value,
            visitor_id=visitor_id,
            zone_id="BILLING",
            metadata={"queue_depth": queue_depth},
            **kwargs,
        )

    def staff_flag(self, visitor_id: str, **kwargs) -> dict:
        return self.create_event(
            EventType.STAFF_FLAG.value,
            visitor_id=visitor_id,
            is_staff=True,
            **kwargs,
        )
