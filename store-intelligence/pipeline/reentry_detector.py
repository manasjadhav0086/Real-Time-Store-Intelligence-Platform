"""Reentry detection using appearance signatures and time window."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Optional

import numpy as np


@dataclass
class VisitorSignature:
    visitor_id: str
    exit_time: datetime
    appearance: np.ndarray
    track_id: int


@dataclass
class ReentryResult:
    is_reentry: bool
    visitor_id: Optional[str] = None
    previous_exit_time: Optional[datetime] = None


class ReentryDetector:
    """
    If a returning visitor matches a recent exit signature within the window,
    emit REENTRY instead of creating a new visitor.
    """

    def __init__(self, window_minutes: int = 15, similarity_threshold: float = 0.85):
        self.window = timedelta(minutes=window_minutes)
        self.similarity_threshold = similarity_threshold
        self._recent_exits: list[VisitorSignature] = []

    @staticmethod
    def appearance_from_bbox(frame: np.ndarray, bbox: list[float]) -> np.ndarray:
        x1, y1, x2, y2 = [int(v) for v in bbox]
        h, w = frame.shape[:2]
        x1, y1 = max(0, x1), max(0, y1)
        x2, y2 = min(w, x2), min(h, y2)
        crop = frame[y1:y2, x1:x2]
        if crop.size == 0:
            return np.zeros(64, dtype=np.float32)
        resized = np.array(crop.mean(axis=(0, 1)), dtype=np.float32)
        norm = np.linalg.norm(resized) + 1e-8
        return resized / norm

    @staticmethod
    def _cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
        return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-8))

    def _prune(self, now: datetime) -> None:
        self._recent_exits = [
            s for s in self._recent_exits if now - s.exit_time <= self.window
        ]

    def record_exit(
        self, visitor_id: str, track_id: int, exit_time: datetime, appearance: np.ndarray
    ) -> None:
        self._prune(exit_time)
        self._recent_exits.append(
            VisitorSignature(
                visitor_id=visitor_id,
                exit_time=exit_time,
                appearance=appearance,
                track_id=track_id,
            )
        )

    def check_reentry(
        self, timestamp: datetime, appearance: np.ndarray
    ) -> ReentryResult:
        self._prune(timestamp)
        best_match: Optional[VisitorSignature] = None
        best_score = 0.0

        for sig in self._recent_exits:
            score = self._cosine_similarity(appearance, sig.appearance)
            if score > best_score:
                best_score = score
                best_match = sig

        if best_match and best_score >= self.similarity_threshold:
            return ReentryResult(
                is_reentry=True,
                visitor_id=best_match.visitor_id,
                previous_exit_time=best_match.exit_time,
            )
        return ReentryResult(is_reentry=False)
