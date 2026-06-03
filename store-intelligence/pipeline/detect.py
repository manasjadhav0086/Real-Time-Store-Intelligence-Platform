"""YOLOv8n person detection."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import cv2
import numpy as np

from app.config import settings

_detector_singleton: "PersonDetector | None" = None


def get_person_detector() -> "PersonDetector":
    global _detector_singleton
    if _detector_singleton is None:
        _detector_singleton = PersonDetector(
            min_confidence=settings.yolo_min_confidence,
            imgsz=settings.yolo_imgsz,
            max_width=settings.stream_inference_width,
        )
    return _detector_singleton


@dataclass
class Detection:
    frame: int
    bbox: list[float]
    confidence: float
    class_id: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "frame": self.frame,
            "bbox": self.bbox,
            "confidence": self.confidence,
            "class_id": self.class_id,
        }


class PersonDetector:
    """Detect people using YOLOv8n. Keeps all person detections above min_confidence."""

    PERSON_CLASS_ID = 0

    def __init__(
        self,
        model_name: str = "yolov8n.pt",
        min_confidence: float = 0.15,
        imgsz: int = 416,
        max_width: int = 640,
    ):
        self.model_name = model_name
        self.min_confidence = min_confidence
        self.imgsz = imgsz
        self.max_width = max_width
        self._model = None

    def _load_model(self):
        if self._model is None:
            from ultralytics import YOLO

            self._model = YOLO(self.model_name)
        return self._model

    def detect_frame(self, frame: np.ndarray, frame_idx: int) -> list[Detection]:
        model = self._load_model()
        h, w = frame.shape[:2]
        scale = 1.0
        infer = frame
        if w > self.max_width:
            scale = self.max_width / w
            infer = cv2.resize(frame, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_LINEAR)

        results = model(
            infer,
            verbose=False,
            classes=[self.PERSON_CLASS_ID],
            imgsz=self.imgsz,
        )
        detections: list[Detection] = []
        inv = 1.0 / scale

        for result in results:
            if result.boxes is None:
                continue
            for box in result.boxes:
                conf = float(box.conf[0])
                if conf < self.min_confidence:
                    continue
                x1, y1, x2, y2 = box.xyxy[0].tolist()
                detections.append(
                    Detection(
                        frame=frame_idx,
                        bbox=[x1 * inv, y1 * inv, x2 * inv, y2 * inv],
                        confidence=conf,
                    )
                )
        return detections
