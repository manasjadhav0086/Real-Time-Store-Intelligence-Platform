"""Unified visitor identity: face recognition + body signature + short-term re-entry."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Optional

import numpy as np

from pipeline.face_recognizer import FaceRecognizer
from pipeline.reentry_detector import ReentryDetector

logger = logging.getLogger(__name__)


@dataclass
class VisitorProfile:
    visitor_id: str
    store_id: str
    visit_count: int = 1
    first_seen: Optional[datetime] = None
    last_seen: Optional[datetime] = None
    face_embedding: Optional[np.ndarray] = None
    body_signature: Optional[np.ndarray] = None
    recognition_method: str = "new"
    last_confidence: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "visitor_id": self.visitor_id,
            "store_id": self.store_id,
            "visit_count": self.visit_count,
            "first_seen": self.first_seen.isoformat() if self.first_seen else None,
            "last_seen": self.last_seen.isoformat() if self.last_seen else None,
            "face_embedding": self.face_embedding.tolist() if self.face_embedding is not None else None,
            "body_signature": self.body_signature.tolist() if self.body_signature is not None else None,
            "recognition_method": self.recognition_method,
            "last_confidence": self.last_confidence,
        }


@dataclass
class IdentityResult:
    visitor_id: str
    is_new: bool = True
    is_returning: bool = False
    is_reentry: bool = False
    visit_count: int = 1
    confidence: float = 0.0
    method: str = "new"  # face_sface | face_haar | body | reentry | new

    @property
    def event_type(self) -> str:
        if self.is_returning:
            return "RETURNING_CUSTOMER"
        if self.is_reentry:
            return "REENTRY"
        return "ENTRY"


class VisitorIdentityService:
    """
    Recognize returning customers via face + body multi-modal matching.
    Short-term same-day re-entry uses ReentryDetector as fallback.
    """

    FACE_THRESHOLD = 0.52
    BODY_THRESHOLD = 0.72
    COMBINED_THRESHOLD = 0.58

    def __init__(
        self,
        store_id: str = "ST1008",
        reentry_window_minutes: int = 15,
        profile_retention_days: int = 30,
    ):
        self.store_id = store_id
        self.face = FaceRecognizer()
        self.reentry = ReentryDetector(window_minutes=reentry_window_minutes)
        self.profile_retention = timedelta(days=profile_retention_days)
        self.profiles: dict[str, VisitorProfile] = {}
        self._active_visitors: set[str] = set()
        self._visitor_counter = 0
        self._returning_count = 0
        self._new_count = 0

    @property
    def returning_customers(self) -> int:
        return self._returning_count

    @property
    def new_customers(self) -> int:
        return self._new_count

    def _next_visitor_id(self) -> str:
        self._visitor_counter += 1
        return f"VIS_{self._visitor_counter:03d}"

    def _prune_old_profiles(self, now: datetime) -> None:
        cutoff = now - self.profile_retention
        stale = [
            vid for vid, p in self.profiles.items()
            if p.last_seen and p.last_seen < cutoff
        ]
        for vid in stale:
            del self.profiles[vid]

    def _score_profile(
        self,
        profile: VisitorProfile,
        face_emb: Optional[np.ndarray],
        body_sig: np.ndarray,
    ) -> tuple[float, str]:
        face_score = 0.0
        body_score = (
            FaceRecognizer.body_similarity(body_sig, profile.body_signature)
            if profile.body_signature is not None
            else 0.0
        )

        if face_emb is not None and profile.face_embedding is not None:
            if len(face_emb) == len(profile.face_embedding):
                face_score = FaceRecognizer.cosine_similarity(face_emb, profile.face_embedding)
            combined = 0.65 * face_score + 0.35 * body_score
            return combined, "face_sface" if face_score > 0.4 else "body"

        if profile.body_signature is not None:
            return body_score, "body"
        return 0.0, "none"

    def _find_best_match(
        self,
        face_emb: Optional[np.ndarray],
        body_sig: np.ndarray,
    ) -> tuple[Optional[VisitorProfile], float, str]:
        best: Optional[VisitorProfile] = None
        best_score = 0.0
        best_method = "none"

        for profile in self.profiles.values():
            if profile.visitor_id in self._active_visitors:
                continue
            score, method = self._score_profile(profile, face_emb, body_sig)
            if score > best_score:
                best_score = score
                best = profile
                best_method = method

        threshold = self.COMBINED_THRESHOLD
        if face_emb is None:
            threshold = self.BODY_THRESHOLD
        elif best_method == "face_sface":
            threshold = self.FACE_THRESHOLD

        if best and best_score >= threshold:
            return best, best_score, best_method
        return None, best_score, best_method

    def resolve_at_entry(
        self, frame: np.ndarray, bbox: list[float], timestamp: datetime
    ) -> IdentityResult:
        self._prune_old_profiles(timestamp)

        face_emb, face_conf, face_method = self.face.extract_embedding(frame, bbox)
        body_sig = self.face.body_signature(frame, bbox)

        # 1. Long-term returning customer (face/body profile match)
        matched, score, method = self._find_best_match(face_emb, body_sig)
        if matched:
            matched.visit_count += 1
            matched.last_seen = timestamp
            matched.last_confidence = score
            matched.recognition_method = method
            self._update_profile_embeddings(matched, face_emb, body_sig)
            self._active_visitors.add(matched.visitor_id)
            self._returning_count += 1
            return IdentityResult(
                visitor_id=matched.visitor_id,
                is_new=False,
                is_returning=True,
                visit_count=matched.visit_count,
                confidence=score,
                method=method,
            )

        # 2. Short-term re-entry (same session window, appearance)
        appearance = ReentryDetector.appearance_from_bbox(frame, bbox)
        reentry = self.reentry.check_reentry(timestamp, appearance)
        if reentry.is_reentry and reentry.visitor_id:
            profile = self.profiles.get(reentry.visitor_id)
            if profile:
                profile.visit_count += 1
                profile.last_seen = timestamp
            self._active_visitors.add(reentry.visitor_id)
            self._returning_count += 1
            return IdentityResult(
                visitor_id=reentry.visitor_id,
                is_new=False,
                is_returning=True,
                is_reentry=True,
                visit_count=profile.visit_count if profile else 2,
                confidence=0.85,
                method="reentry",
            )

        # 3. Brand-new visitor
        visitor_id = self._next_visitor_id()
        profile = VisitorProfile(
            visitor_id=visitor_id,
            store_id=self.store_id,
            visit_count=1,
            first_seen=timestamp,
            last_seen=timestamp,
            face_embedding=face_emb,
            body_signature=body_sig,
            recognition_method=face_method if face_emb is not None else "body",
            last_confidence=face_conf if face_emb is not None else 0.5,
        )
        self.profiles[visitor_id] = profile
        self._active_visitors.add(visitor_id)
        self._new_count += 1
        return IdentityResult(
            visitor_id=visitor_id,
            is_new=True,
            visit_count=1,
            confidence=face_conf if face_emb is not None else 0.5,
            method=face_method if face_emb is not None else "new",
        )

    def record_exit(
        self,
        visitor_id: str,
        track_id: int,
        timestamp: datetime,
        frame: np.ndarray,
        bbox: list[float],
    ) -> None:
        face_emb, _, _ = self.face.extract_embedding(frame, bbox)
        body_sig = self.face.body_signature(frame, bbox)
        appearance = ReentryDetector.appearance_from_bbox(frame, bbox)

        profile = self.profiles.get(visitor_id)
        if profile:
            profile.last_seen = timestamp
            self._update_profile_embeddings(profile, face_emb, body_sig)
        else:
            self.profiles[visitor_id] = VisitorProfile(
                visitor_id=visitor_id,
                store_id=self.store_id,
                visit_count=1,
                last_seen=timestamp,
                face_embedding=face_emb,
                body_signature=body_sig,
            )

        self._active_visitors.discard(visitor_id)
        self.reentry.record_exit(visitor_id, track_id, timestamp, appearance)

    @staticmethod
    def _update_profile_embeddings(
        profile: VisitorProfile,
        face_emb: Optional[np.ndarray],
        body_sig: np.ndarray,
    ) -> None:
        # Exponential moving average — improves match over repeat visits
        alpha = 0.35
        if face_emb is not None:
            if profile.face_embedding is not None and len(profile.face_embedding) == len(face_emb):
                profile.face_embedding = (
                    (1 - alpha) * profile.face_embedding + alpha * face_emb
                )
                norm = np.linalg.norm(profile.face_embedding) + 1e-8
                profile.face_embedding = profile.face_embedding / norm
            else:
                profile.face_embedding = face_emb
        if body_sig is not None:
            if profile.body_signature is not None:
                profile.body_signature = (
                    (1 - alpha) * profile.body_signature + alpha * body_sig
                )
                norm = np.linalg.norm(profile.body_signature) + 1e-8
                profile.body_signature = profile.body_signature / norm
            else:
                profile.body_signature = body_sig

    def load_profiles_from_db(self, rows: list[dict]) -> None:
        for row in rows:
            vid = row.get("visitor_id")
            if not vid:
                continue
            face = row.get("face_embedding")
            body = row.get("body_signature")
            self.profiles[vid] = VisitorProfile(
                visitor_id=vid,
                store_id=row.get("store_id", self.store_id),
                visit_count=row.get("visit_count", 1),
                face_embedding=np.array(face, dtype=np.float32) if face else None,
                body_signature=np.array(body, dtype=np.float32) if body else None,
                recognition_method=row.get("recognition_method", "unknown"),
                last_confidence=row.get("last_confidence", 0.0),
            )
            num = int(vid.split("_")[-1]) if "_" in vid else 0
            self._visitor_counter = max(self._visitor_counter, num)

    def list_returning(self, limit: int = 20) -> list[dict]:
        returning = [
            p for p in self.profiles.values() if p.visit_count > 1
        ]
        returning.sort(key=lambda p: p.last_seen or datetime.min, reverse=True)
        return [p.to_dict() for p in returning[:limit]]
