"""Staff detection via uniform color (black) in upper body region."""

from __future__ import annotations

import numpy as np


class UniformStaffDetector:
    """Detect staff wearing black uniforms from bbox crop color analysis."""

    def __init__(self, dark_ratio_threshold: float = 0.55):
        self.dark_ratio_threshold = dark_ratio_threshold

    def is_staff_uniform(self, frame: np.ndarray, bbox: list[float]) -> tuple[bool, float]:
        x1, y1, x2, y2 = [int(v) for v in bbox]
        h, w = frame.shape[:2]
        x1, y1 = max(0, x1), max(0, y1)
        x2, y2 = min(w, x2), min(h, y2)
        if x2 <= x1 or y2 <= y1:
            return False, 0.0

        crop = frame[y1:y2, x1:x2]
        # Upper 60% of bbox = torso (uniform region)
        torso_h = max(1, int(crop.shape[0] * 0.6))
        torso = crop[:torso_h, :]

        gray = np.mean(torso, axis=2) if len(torso.shape) == 3 else torso
        dark_ratio = float(np.mean(gray < 80))
        is_staff = dark_ratio >= self.dark_ratio_threshold
        confidence = min(0.99, dark_ratio + 0.2) if is_staff else 1.0 - dark_ratio
        return is_staff, confidence
