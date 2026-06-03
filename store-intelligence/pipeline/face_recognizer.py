"""Face detection and embedding for visitor identity (OpenCV YuNet + SFace)."""

from __future__ import annotations

import logging
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import cv2
import numpy as np

logger = logging.getLogger(__name__)

MODEL_DIR = Path(__file__).resolve().parent.parent / "models"
YUNET_URL = (
    "https://github.com/opencv/opencv_zoo/raw/main/models/"
    "face_detection_yunet/face_detection_yunet_2023mar.onnx"
)
SFACE_URL = (
    "https://github.com/opencv/opencv_zoo/raw/main/models/"
    "face_recognition_sface/face_recognition_sface_2021dec.onnx"
)
YUNET_FILE = MODEL_DIR / "face_detection_yunet_2023mar.onnx"
SFACE_FILE = MODEL_DIR / "face_recognition_sface_2021dec.onnx"


def ensure_models() -> bool:
    """Download face models if missing. Returns True if SFace pipeline is ready."""
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    for url, path in [(YUNET_URL, YUNET_FILE), (SFACE_URL, SFACE_FILE)]:
        if path.exists():
            continue
        try:
            logger.info("Downloading %s …", path.name)
            urllib.request.urlretrieve(url, path)
        except Exception as exc:
            logger.warning("Could not download %s: %s", path.name, exc)
            return False
    return YUNET_FILE.exists() and SFACE_FILE.exists()


@dataclass
class FaceDetection:
    bbox: tuple[int, int, int, int]
    confidence: float
    landmarks: Optional[np.ndarray] = None


class FaceRecognizer:
    """
    Extract face embeddings from person bboxes.
    Falls back to Haar cascade + body-region histogram when YuNet/SFace unavailable
    or faces are blurred / not visible.
    """

    def __init__(self):
        self._detector = None
        self._recognizer = None
        self._haar = cv2.CascadeClassifier(
            cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        )
        self._sface_ready = False
        if ensure_models():
            try:
                self._detector = cv2.FaceDetectorYN.create(
                    str(YUNET_FILE), "", (320, 320), 0.6, 0.3, 5000
                )
                self._recognizer = cv2.FaceRecognizerSF.create(str(SFACE_FILE), "")
                self._sface_ready = True
            except Exception as exc:
                logger.warning("SFace init failed, using fallback: %s", exc)

    @property
    def sface_ready(self) -> bool:
        return self._sface_ready

    @staticmethod
    def body_signature(frame: np.ndarray, bbox: list[float]) -> np.ndarray:
        """Torso color histogram — robust when faces are blurred."""
        x1, y1, x2, y2 = [int(v) for v in bbox]
        h, w = frame.shape[:2]
        x1, y1 = max(0, x1), max(0, y1)
        x2, y2 = min(w, x2), min(h, y2)
        bh = y2 - y1
        if bh < 10:
            return np.zeros(48, dtype=np.float32)
        # Upper-mid torso (skip head blur zone, skip legs)
        ty1 = y1 + int(bh * 0.15)
        ty2 = y1 + int(bh * 0.65)
        crop = frame[ty1:ty2, x1:x2]
        if crop.size == 0:
            return np.zeros(48, dtype=np.float32)
        hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
        hist_h = cv2.calcHist([hsv], [0], None, [16], [0, 180]).flatten()
        hist_s = cv2.calcHist([hsv], [1], None, [16], [0, 256]).flatten()
        hist_v = cv2.calcHist([hsv], [2], None, [16], [0, 256]).flatten()
        sig = np.concatenate([hist_h, hist_s, hist_v]).astype(np.float32)
        norm = np.linalg.norm(sig) + 1e-8
        return sig / norm

    def _detect_yunet(self, frame: np.ndarray) -> list[FaceDetection]:
        if self._detector is None:
            return []
        h, w = frame.shape[:2]
        self._detector.setInputSize((w, h))
        _, faces = self._detector.detect(frame)
        if faces is None:
            return []
        out: list[FaceDetection] = []
        for f in faces:
            x, y, fw, fh, score = f[:5]
            out.append(
                FaceDetection(
                    bbox=(int(x), int(y), int(x + fw), int(y + fh)),
                    confidence=float(score),
                    landmarks=f[4:14] if len(f) >= 14 else None,
                )
            )
        return out

    def _detect_haar(self, region: np.ndarray) -> list[FaceDetection]:
        if region.size == 0 or self._haar.empty():
            return []
        gray = cv2.cvtColor(region, cv2.COLOR_BGR2GRAY)
        faces = self._haar.detectMultiScale(gray, 1.1, 4, minSize=(30, 30))
        out: list[FaceDetection] = []
        for x, y, fw, fh in faces:
            out.append(FaceDetection(bbox=(x, y, x + fw, y + fh), confidence=0.7))
        return out

    def _face_in_person_bbox(
        self, frame: np.ndarray, bbox: list[float]
    ) -> Optional[tuple[np.ndarray, FaceDetection]]:
        x1, y1, x2, y2 = [int(v) for v in bbox]
        h, w = frame.shape[:2]
        x1, y1 = max(0, x1), max(0, y1)
        x2, y2 = min(w, x2), min(h, y2)
        if x2 <= x1 or y2 <= y1:
            return None

        # Head region — top 40% of person bbox
        bh = y2 - y1
        head_y2 = y1 + int(bh * 0.42)
        head = frame[y1:head_y2, x1:x2]
        if head.size == 0:
            return None

        detections = self._detect_yunet(head) if self._sface_ready else []
        if not detections:
            detections = self._detect_haar(head)

        if not detections:
            return None

        best = max(detections, key=lambda d: d.confidence)
        fx1, fy1, fx2, fy2 = best.bbox
        face = head[fy1:fy2, fx1:fx2]
        if face.size == 0:
            return None
        return face, best

    def extract_embedding(
        self, frame: np.ndarray, bbox: list[float]
    ) -> tuple[Optional[np.ndarray], float, str]:
        """
        Returns (embedding, confidence, method).
        method: 'face_sface' | 'face_haar' | 'none'
        """
        result = self._face_in_person_bbox(frame, bbox)
        if result is None:
            return None, 0.0, "none"

        face, detection = result
        if self._recognizer is not None and self._sface_ready:
            try:
                px1, py1, px2, py2 = [int(v) for v in bbox]
                bh = py2 - py1
                head_y2 = py1 + int(bh * 0.42)
                fx1, fy1, fx2, fy2 = detection.bbox
                full_box = np.array(
                    [px1 + fx1, py1 + fy1, fx2 - fx1, fy2 - fy1],
                    dtype=np.float32,
                )
                aligned = self._recognizer.alignCrop(frame, full_box)
                feat = self._recognizer.feature(aligned)
                emb = feat.flatten().astype(np.float32)
                norm = np.linalg.norm(emb) + 1e-8
                return emb / norm, detection.confidence, "face_sface"
            except Exception as exc:
                logger.debug("SFace feature failed: %s", exc)

        # Fallback: normalized grayscale face patch embedding
        gray = cv2.cvtColor(face, cv2.COLOR_BGR2GRAY)
        resized = cv2.resize(gray, (64, 64)).flatten().astype(np.float32)
        norm = np.linalg.norm(resized) + 1e-8
        return resized / norm, detection.confidence * 0.8, "face_haar"

    @staticmethod
    def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
        if a is None or b is None or len(a) != len(b):
            return 0.0
        return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-8))

    @staticmethod
    def body_similarity(a: np.ndarray, b: np.ndarray) -> float:
        if a is None or b is None:
            return 0.0
        return FaceRecognizer.cosine_similarity(a, b)
