"""Store-wide unique staff counting — avoids double-counting across cameras and track IDs."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Optional

import numpy as np

from pipeline.face_recognizer import FaceRecognizer


@dataclass
class _StaffSlot:
    signature: np.ndarray
    last_seen: float
    camera_id: str
    track_id: int


class StaffRegistry:
    """
    Track unique staff currently on the floor.
    Deduplicates by body signature across cameras and ByteTrack ID churn.
    """

    def __init__(self, similarity_threshold: float = 0.88, ttl_seconds: float = 8.0):
        self.similarity_threshold = similarity_threshold
        self.ttl_seconds = ttl_seconds
        self._slots: list[_StaffSlot] = []

    def _prune(self, now: float) -> None:
        self._slots = [s for s in self._slots if now - s.last_seen <= self.ttl_seconds]

    def _match(self, signature: np.ndarray) -> Optional[_StaffSlot]:
        best: Optional[_StaffSlot] = None
        best_score = 0.0
        for slot in self._slots:
            score = FaceRecognizer.body_similarity(signature, slot.signature)
            if score > best_score:
                best_score = score
                best = slot
        if best and best_score >= self.similarity_threshold:
            return best
        return None

    def report_active(
        self,
        camera_id: str,
        staff_tracks: list[tuple[int, np.ndarray]],
    ) -> None:
        """Register staff visible this frame. staff_tracks = [(track_id, body_signature), ...]"""
        now = time.monotonic()
        self._prune(now)

        matched_slots: set[int] = set()
        for track_id, signature in staff_tracks:
            if signature is None or np.linalg.norm(signature) < 1e-6:
                continue
            slot = self._match(signature)
            if slot is not None:
                slot.last_seen = now
                slot.camera_id = camera_id
                slot.track_id = track_id
                # Blend signature for stability
                slot.signature = 0.8 * slot.signature + 0.2 * signature
                norm = np.linalg.norm(slot.signature) + 1e-8
                slot.signature = slot.signature / norm
                matched_slots.add(id(slot))
            else:
                self._slots.append(
                    _StaffSlot(
                        signature=signature.copy(),
                        last_seen=now,
                        camera_id=camera_id,
                        track_id=track_id,
                    )
                )

    @property
    def unique_count(self) -> int:
        self._prune(time.monotonic())
        return len(self._slots)

    def active_by_camera(self) -> dict[str, int]:
        """Per-camera active staff (for debugging), deduped within registry."""
        self._prune(time.monotonic())
        counts: dict[str, int] = {}
        for slot in self._slots:
            counts[slot.camera_id] = counts.get(slot.camera_id, 0) + 1
        return counts
