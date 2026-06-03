"""ByteTrack multi-object tracking."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np


@dataclass
class Track:
    frame: int
    track_id: int
    bbox: list[float]
    confidence: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "frame": self.frame,
            "track_id": self.track_id,
            "bbox": self.bbox,
            "confidence": self.confidence,
        }


class ByteTracker:
    """Wrap supervision ByteTrack for persistent identity assignment."""

    def __init__(self):
        self._tracker = None

    def _load_tracker(self):
        if self._tracker is None:
            import supervision as sv

            self._tracker = sv.ByteTrack()
        return self._tracker

    def update(self, detections: list, frame: np.ndarray, frame_idx: int) -> list[Track]:
        import supervision as sv

        tracker = self._load_tracker()
        if not detections:
            sv_detections = sv.Detections.empty()
        else:
            xyxy = np.array([d.bbox for d in detections])
            confidence = np.array([d.confidence for d in detections])
            class_id = np.zeros(len(detections), dtype=int)
            sv_detections = sv.Detections(
                xyxy=xyxy, confidence=confidence, class_id=class_id
            )

        tracked = tracker.update_with_detections(sv_detections)
        tracks: list[Track] = []

        if len(tracked) == 0:
            return tracks

        for i in range(len(tracked)):
            tid = tracked.tracker_id[i]
            if tid is None:
                continue
            bbox = tracked.xyxy[i].tolist()
            conf = float(tracked.confidence[i]) if tracked.confidence is not None else 0.0
            tracks.append(
                Track(frame=frame_idx, track_id=int(tid), bbox=bbox, confidence=conf)
            )
        return tracks
