"""Live video stream manager with detection overlay."""

from __future__ import annotations

import asyncio
import json
import logging
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Optional
from uuid import uuid4

import cv2
import numpy as np

from app.config import settings
from app.supabase_client import (
    delete_stale_tracks,
    insert_queue_snapshot,
    upsert_event,
    upsert_live_track,
    upsert_session,
    upsert_visitor_profile,
)
from pipeline.face_recognizer import FaceRecognizer
from pipeline.group_detector import GroupDetector
from pipeline.shelf_categories import shelf_category, shelf_label
from pipeline.session_manager import EntryExitDetector, SessionManager
from pipeline.staff_registry import StaffRegistry
from pipeline.uniform_staff import UniformStaffDetector
from pipeline.visitor_identity import VisitorIdentityService
from pipeline.zones import ZoneMapper

logger = logging.getLogger(__name__)


@dataclass
class CameraConfig:
    camera_id: str
    store_id: str
    camera_type: str
    video_path: str
    zones: list[str] = field(default_factory=list)
    entry_line_y: float = 0.55


def _build_camera_map() -> dict[str, CameraConfig]:
    from app.store_manifest import clips_dir, load_manifest, resolve_clip_path

    m = load_manifest()
    store_id = m.get("store_id", settings.default_store_id)
    built: dict[str, CameraConfig] = {}
    for cam in m.get("cameras") or []:
        clip = resolve_clip_path(cam)
        if not clip:
            continue
        ctype = cam.get("type", "FLOOR")
        built[cam["camera_id"]] = CameraConfig(
            cam["camera_id"],
            store_id,
            ctype,
            clip.name,
            list(cam.get("zones") or []),
            0.55 if ctype == "ENTRY" else 0.5,
        )
    if built:
        return built
    root = clips_dir()
    return {
        "CAM_3": CameraConfig("CAM_3", store_id, "ENTRY", "CAM 3 - entry.mp4", ["ENTRANCE"], 0.55),
        "CAM_1": CameraConfig("CAM_1", store_id, "FLOOR", "CAM 1 - zone.mp4", ["Left Shelf"], 0.5),
        "CAM_2": CameraConfig("CAM_2", store_id, "FLOOR", "CAM 2 - zone.mp4", ["Center Display"], 0.5),
        "CAM_5": CameraConfig("CAM_5", store_id, "BILLING", "CAM 5 - billing.mp4", ["Billing Counter Queue"], 0.5),
    }


CAMERA_MAP: dict[str, CameraConfig] = _build_camera_map()


def reload_camera_map() -> None:
    """Refresh camera map after manifest changes (call before start_all)."""
    global CAMERA_MAP
    CAMERA_MAP = _build_camera_map()

ZONE_COLORS = {
    "ENTRANCE": (148, 163, 184),
    "SKINCARE": (34, 197, 94),
    "MAKEUP": (249, 115, 22),
    "HAIRCARE": (234, 179, 8),
    "BILLING": (59, 130, 246),
    "BACK_OFFICE": (100, 116, 139),
}


class LiveStreamProcessor:
    """Process video file as live stream with YOLO + tracking + events."""

    def __init__(
        self,
        camera_id: str,
        clips_dir: Path,
        on_event: Optional[Callable] = None,
        identity: Optional[VisitorIdentityService] = None,
        staff_registry: Optional[StaffRegistry] = None,
    ):
        self.config = CAMERA_MAP.get(camera_id)
        if not self.config:
            raise ValueError(f"Unknown camera: {camera_id}")
        self.camera_id = camera_id
        self.video_path = clips_dir / self.config.video_path
        self.on_event = on_event
        self.identity = identity
        self.staff_registry = staff_registry

        self._detector = None
        self._tracker = None
        self.zone_mapper = ZoneMapper(store_id="ST1008")
        self.entry_exit = EntryExitDetector(line_y=self.config.entry_line_y)
        self.sessions = SessionManager(store_id=self.config.store_id)
        self.groups = GroupDetector()
        self.uniform = UniformStaffDetector()
        self.group = GroupDetector()

        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._latest_frame: Optional[np.ndarray] = None
        self._lock = threading.Lock()
        self._stats: dict[str, Any] = {
            "visitors": 0, "staff": 0, "solo": 0, "groups": 0,
            "entries": 0, "exits": 0, "queue_depth": 0,
            "returning": 0, "new_visitors": 0,
        }
        self._track_meta: dict[int, dict] = {}
        self._pending_entries: dict[int, list[float]] = {}
        self._frame_idx = 0
        self._last_tracks: list = []
        self._jpeg_cache: Optional[bytes] = None

    def _load_models(self):
        if self._detector is None:
            from pipeline.detect import get_person_detector
            from pipeline.track import ByteTracker
            self._detector = get_person_detector()
            self._tracker = ByteTracker()

    @property
    def stats(self) -> dict:
        return dict(self._stats)

    def _prune_track_meta(self, active_ids: set[int]) -> None:
        stale = [tid for tid in self._track_meta if tid not in active_ids]
        for tid in stale:
            del self._track_meta[tid]

    def _count_active_staff(self, active_ids: list[int]) -> int:
        return sum(
            1 for tid in active_ids
            if self._track_meta.get(tid, {}).get("is_staff")
            and self._track_meta.get(tid, {}).get("inside_store", False)
        )

    def _is_inside_store(self, y_norm: float, zone_id: Optional[str]) -> bool:
        """Only classify staff/visitors for people physically inside the store."""
        if self.config.camera_type == "ENTRY":
            # Same threshold as entry/exit line — feet below line = inside
            return y_norm >= self.config.entry_line_y
        if self.config.camera_type == "STAFF":
            return zone_id == "BACK_OFFICE" or zone_id is None
        if self.config.camera_type in ("FLOOR", "BILLING"):
            return zone_id is not None
        return True

    def get_frame_jpeg(self) -> Optional[bytes]:
        with self._lock:
            if self._latest_frame is None:
                return None
            if self._jpeg_cache is None:
                _, buf = cv2.imencode(
                    ".jpg",
                    self._latest_frame,
                    [cv2.IMWRITE_JPEG_QUALITY, settings.stream_jpeg_quality],
                )
                self._jpeg_cache = buf.tobytes()
            return self._jpeg_cache

    def _emit(self, event_type: str, visitor_id: str, **kwargs):
        ts = datetime.now(timezone.utc).isoformat()
        zone_id = kwargs.get("zone_id")
        meta = dict(kwargs.get("metadata") or {})
        if kwargs.get("track_id") is not None:
            meta.setdefault("track_id", kwargs["track_id"])
        event = {
            "event_id": str(uuid4()),
            "store_id": self.config.store_id,
            "camera_id": self.camera_id,
            "visitor_id": visitor_id,
            "event_type": event_type,
            "timestamp": ts,
            "zone_id": zone_id,
            "shelf_category": shelf_category(zone_id),
            "dwell_ms": kwargs.get("dwell_ms", 0),
            "is_staff": kwargs.get("is_staff", False),
            "visit_type": kwargs.get("visit_type"),
            "group_size": kwargs.get("group_size"),
            "queue_depth": kwargs.get("queue_depth"),
            "confidence": kwargs.get("confidence", 0.9),
            "metadata": meta,
        }
        if not event.get("visitor_id") and event_type == "ENTRY":
            logger.warning("ENTRY without visitor_id on %s", self.camera_id)
        upsert_event(event)
        if self.on_event:
            self.on_event(event)
        return event

    @staticmethod
    def _draw_label(
        out: np.ndarray,
        x1: int,
        y1: int,
        lines: list[str],
        color: tuple[int, int, int],
    ) -> None:
        font = cv2.FONT_HERSHEY_SIMPLEX
        scale = 0.52
        thickness = 1
        pad = 5
        line_gap = 4
        sizes = [cv2.getTextSize(line, font, scale, thickness)[0] for line in lines]
        box_w = max(s[0] for s in sizes) + pad * 2
        box_h = sum(s[1] for s in sizes) + line_gap * (len(lines) - 1) + pad * 2
        top = max(y1 - box_h - 4, 0)
        cv2.rectangle(out, (x1, top), (x1 + box_w, top + box_h), color, -1)
        cv2.rectangle(out, (x1, top), (x1 + box_w, top + box_h), (255, 255, 255), 1)
        y = top + pad + sizes[0][1]
        for i, line in enumerate(lines):
            cv2.putText(
                out, line, (x1 + pad, y),
                font, scale, (255, 255, 255), thickness, cv2.LINE_AA,
            )
            if i + 1 < len(lines):
                y += sizes[i + 1][1] + line_gap

    def _draw_overlay(self, frame: np.ndarray, tracks: list, w: int, h: int) -> np.ndarray:
        out = frame.copy()
        cv2.putText(out, f"{self.camera_id} | {self.config.camera_type}", (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
        if self.config.camera_type == "ENTRY":
            ly = int(self.config.entry_line_y * h)
            cv2.line(out, (0, ly), (w, ly), (0, 255, 255), 2)
            cv2.putText(out, "OUTSIDE", (12, max(ly - 12, 20)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, (180, 180, 180), 1)
            cv2.putText(out, "INSIDE", (12, min(ly + 22, h - 10)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 255), 1)
        for track in tracks:
            x1, y1, x2, y2 = [int(v) for v in track.bbox]
            meta = self._track_meta.get(track.track_id, {})
            inside_store = meta.get("inside_store", False)
            is_staff = meta.get("is_staff", False)
            visit_type = meta.get("visit_type")
            zone_id = meta.get("zone_id")
            is_returning = meta.get("is_returning", False)
            visitor_id = meta.get("visitor_id")

            if not inside_store:
                color = (140, 140, 140)
                lines = ["OUTSIDE"]
                cv2.rectangle(out, (x1, y1), (x2, y2), color, 1)
                self._draw_label(out, x1, y1, lines, color)
                continue

            if is_staff:
                color = (200, 120, 255)   # purple — staff
                role = "STAFF"
                lines = [role]
                if zone_id:
                    lines.append(zone_id)
            else:
                if is_returning:
                    color = (0, 200, 255)   # gold-ish BGR
                    subtype = "RETURNING"
                elif visit_type == "group":
                    color = (0, 140, 255)   # orange
                    subtype = "GROUP"
                else:
                    color = (80, 220, 80)   # green
                    subtype = visit_type.upper() if visit_type else "SOLO"
                role = "VISITOR"
                lines = [role, subtype]
                if visitor_id:
                    lines.append(visitor_id)
                if zone_id:
                    lines.append(zone_id)

            cv2.rectangle(out, (x1, y1), (x2, y2), color, 2)
            self._draw_label(out, x1, y1, lines, color)
        # Stats bar
        s = self._stats
        bar = (
            f"V:{s['visitors']} Ret:{s.get('returning', 0)} Staff:{s['staff']} "
            f"Solo:{s['solo']} Grp:{s['groups']} Q:{s['queue_depth']}"
        )
        cv2.rectangle(out, (0, h - 35), (w, h), (0, 0, 0), -1)
        cv2.putText(out, bar, (10, h - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
        return out

    def _process_loop(self):
        self._load_models()
        cap = cv2.VideoCapture(str(self.video_path))
        if not cap.isOpened():
            logger.error("Cannot open %s", self.video_path)
            return

        frame_interval = 1.0 / max(settings.stream_target_fps, 1)
        track_interval = settings.stream_live_track_interval_ms / 1000.0
        detect_every = max(settings.stream_detect_every_n, 1)

        while self._running:
            loop_start = time.monotonic()
            ret, frame = cap.read()
            if not ret:
                cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                continue

            h, w = frame.shape[:2]
            self._frame_idx += 1
            run_detect = self._frame_idx % detect_every == 0
            if run_detect:
                detections = self._detector.detect_frame(frame, self._frame_idx)
                tracks = self._tracker.update(detections, frame, self._frame_idx)
                self._last_tracks = tracks
            else:
                tracks = self._last_tracks

            billing_queue_ids = []
            active_ids: list[int] = []
            active_staff_sigs: list[tuple[int, np.ndarray]] = []

            for track in tracks:
                active_ids.append(track.track_id)
                y_norm = track.bbox[3] / h
                zone_id = self.zone_mapper.zone_for_bbox(track.bbox, w, h)
                inside_store = self._is_inside_store(y_norm, zone_id)

                is_staff = False
                staff_conf = 0.0
                if inside_store:
                    if self.camera_id == "CAM_4":
                        is_staff = True
                        staff_conf = 1.0
                    else:
                        is_staff, staff_conf = self.uniform.is_staff_uniform(frame, track.bbox)

                meta = self._track_meta.setdefault(track.track_id, {})
                meta["inside_store"] = inside_store
                meta["is_staff"] = is_staff
                meta["zone_id"] = zone_id
                meta["confidence"] = track.confidence

                if is_staff and inside_store:
                    body_sig = FaceRecognizer.body_signature(frame, track.bbox)
                    active_staff_sigs.append((track.track_id, body_sig))

                # Entry/exit on ENTRY camera
                if self.config.camera_type == "ENTRY":
                    crossing = self.entry_exit.check_crossing(track.track_id, y_norm)
                    if crossing == "ENTRY" and inside_store and not is_staff:
                        self._pending_entries[track.track_id] = track.bbox
                        # Batch classify groups every few frames
                        if len(self._pending_entries) >= 1:
                            group_map = self.group.classify_entry_batch(self._pending_entries)
                            for tid, ginfo in group_map.items():
                                ts = datetime.now(timezone.utc)
                                identity_result = None
                                if self.identity and tid in self._pending_entries:
                                    bbox = self._pending_entries[tid]
                                    identity_result = self.identity.resolve_at_entry(frame, bbox, ts)

                                if identity_result:
                                    session = self.sessions.on_entry(
                                        tid, ts,
                                        visitor_id=identity_result.visitor_id,
                                        is_returning=identity_result.is_returning,
                                        visit_count=identity_result.visit_count,
                                        recognition_confidence=identity_result.confidence,
                                        recognition_method=identity_result.method,
                                    )
                                    meta["is_returning"] = identity_result.is_returning
                                    meta["visit_count"] = identity_result.visit_count
                                    event_type = identity_result.event_type
                                    if identity_result.is_returning:
                                        self._stats["returning"] = self.identity.returning_customers
                                    else:
                                        self._stats["new_visitors"] = self.identity.new_customers
                                else:
                                    session = self.sessions.on_entry(tid, ts)
                                    event_type = "ENTRY"

                                meta["visit_type"] = ginfo.visit_type
                                meta["group_size"] = ginfo.size
                                meta["group_id"] = ginfo.group_id
                                meta["visitor_id"] = session.visitor_id
                                self._stats["entries"] += 1
                                if not identity_result or not identity_result.is_returning:
                                    self._stats["visitors"] += 1
                                if ginfo.visit_type == "solo":
                                    self._stats["solo"] += 1
                                else:
                                    self._stats["groups"] += 1
                                self._emit(
                                    event_type, session.visitor_id,
                                    visit_type=ginfo.visit_type,
                                    group_size=ginfo.size,
                                    confidence=identity_result.confidence if identity_result else 0.9,
                                    metadata={
                                        "is_returning": session.is_returning,
                                        "visit_count": session.visit_count,
                                        "recognition_method": session.recognition_method,
                                        "track_id": tid,
                                    },
                                )
                                upsert_session({
                                    "session_id": session.session_id,
                                    "store_id": self.config.store_id,
                                    "visitor_id": session.visitor_id,
                                    "visit_type": ginfo.visit_type,
                                    "group_size": ginfo.size,
                                    "group_id": ginfo.group_id,
                                    "entry_time": ts.isoformat(),
                                    "status": "active",
                                    "is_returning": session.is_returning,
                                    "visit_count": session.visit_count,
                                    "recognition_method": session.recognition_method,
                                    "recognition_confidence": session.recognition_confidence,
                                })
                                if self.identity and identity_result:
                                    profile = self.identity.profiles.get(session.visitor_id)
                                    if profile:
                                        upsert_visitor_profile(profile.to_dict())
                            self._pending_entries.clear()

                    elif crossing == "EXIT":
                        session = self.sessions.on_exit(track.track_id, datetime.now(timezone.utc))
                        if session and not session.is_staff:
                            self._stats["exits"] += 1
                            if self.identity:
                                self.identity.record_exit(
                                    session.visitor_id, track.track_id,
                                    datetime.now(timezone.utc), frame, track.bbox,
                                )
                                profile = self.identity.profiles.get(session.visitor_id)
                                if profile:
                                    upsert_visitor_profile(profile.to_dict())
                            self._emit("EXIT", session.visitor_id, is_staff=False)
                            upsert_session({
                                "session_id": session.session_id,
                                "store_id": self.config.store_id,
                                "visitor_id": session.visitor_id,
                                "exit_time": datetime.now(timezone.utc).isoformat(),
                                "status": "completed",
                            })

                session = self.sessions.get_active_session(track.track_id)
                if session:
                    meta["visitor_id"] = session.visitor_id
                    meta["is_returning"] = session.is_returning
                    if session.is_staff:
                        meta["is_staff"] = True
                if session and zone_id and zone_id != meta.get("last_zone"):
                    meta["last_zone"] = zone_id
                    if inside_store and not is_staff:
                        self._emit("ZONE_ENTER", session.visitor_id, zone_id=zone_id,
                                   visit_type=meta.get("visit_type"), shelf_category=shelf_category(zone_id))
                        if zone_id == "BILLING":
                            session.zones_visited.add("BILLING")
                            upsert_session({
                                "session_id": session.session_id,
                                "billing_time": datetime.now(timezone.utc).isoformat(),
                            })

                if zone_id == "BILLING" and inside_store and not is_staff:
                    billing_queue_ids.append(track.track_id)

                if not inside_store:
                    continue

                now_mono = time.monotonic()
                if now_mono - meta.get("_db_at", 0.0) >= track_interval:
                    meta["_db_at"] = now_mono
                    upsert_live_track({
                        "store_id": self.config.store_id,
                        "camera_id": self.camera_id,
                        "track_id": track.track_id,
                        "visitor_id": session.visitor_id if session else None,
                        "bbox": {"x1": track.bbox[0], "y1": track.bbox[1], "x2": track.bbox[2], "y2": track.bbox[3]},
                        "is_staff": is_staff,
                        "visit_type": meta.get("visit_type"),
                        "zone_id": zone_id,
                        "confidence": track.confidence,
                        "updated_at": datetime.now(timezone.utc).isoformat(),
                    })

            active_id_set = set(active_ids)
            self._prune_track_meta(active_id_set)
            self._stats["staff"] = self._count_active_staff(active_ids)
            if self.staff_registry is not None:
                self.staff_registry.report_active(self.camera_id, active_staff_sigs)

            if self.config.camera_type == "BILLING":
                depth = len(billing_queue_ids)
                if depth != self._stats["queue_depth"]:
                    self._stats["queue_depth"] = depth
                    wait_est = depth * 90
                    insert_queue_snapshot(self.config.store_id, self.camera_id, depth, wait_est)
                    self._emit("BILLING_QUEUE_JOIN", "SYSTEM", queue_depth=depth,
                               metadata={"queue_depth": depth, "wait_estimate_seconds": wait_est})

            delete_stale_tracks(self.camera_id, active_ids)
            annotated = self._draw_overlay(frame, tracks, w, h)
            with self._lock:
                self._latest_frame = annotated
                self._jpeg_cache = None

            elapsed = time.monotonic() - loop_start
            sleep_for = frame_interval - elapsed
            if sleep_for > 0:
                time.sleep(sleep_for)

        cap.release()

    def start(self):
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._process_loop, daemon=True)
        self._thread.start()
        logger.info("Started live processor for %s", self.camera_id)

    def stop(self):
        self._running = False


class StreamManager:
    """Manage all camera stream processors."""

    _instance: Optional["StreamManager"] = None

    def __init__(self, clips_dir: Path):
        self.clips_dir = clips_dir
        self.processors: dict[str, LiveStreamProcessor] = {}
        self.event_subscribers: list[Callable] = []
        self.identity = VisitorIdentityService(
            store_id=settings.default_store_id,
            reentry_window_minutes=settings.reentry_window_minutes,
            profile_retention_days=settings.profile_retention_days,
        )
        self.staff_registry = StaffRegistry()
        self._load_profiles()

    @classmethod
    def get(cls, clips_dir: Optional[Path] = None) -> "StreamManager":
        if cls._instance is None:
            cls._instance = StreamManager(clips_dir or Path(settings.clips_dir))
        return cls._instance

    def _load_profiles(self):
        from app.supabase_client import fetch_visitor_profiles
        rows = fetch_visitor_profiles(settings.default_store_id)
        if rows:
            self.identity.load_profiles_from_db(rows)

    def subscribe(self, callback: Callable):
        self.event_subscribers.append(callback)

    def _broadcast(self, event: dict):
        for cb in self.event_subscribers:
            try:
                cb(event)
            except Exception:
                pass

    def get_processor(self, camera_id: str) -> LiveStreamProcessor:
        if camera_id not in self.processors:
            proc = LiveStreamProcessor(
                camera_id, self.clips_dir,
                on_event=self._broadcast,
                identity=self.identity,
                staff_registry=self.staff_registry,
            )
            self.processors[camera_id] = proc
        return self.processors[camera_id]

    def start_camera(self, camera_id: str):
        proc = self.get_processor(camera_id)
        proc.start()

    def start_all(self):
        reload_camera_map()
        for cam_id in CAMERA_MAP:
            self.start_camera(cam_id)

    def aggregate_stats(self) -> dict:
        totals = {
            "visitors": 0, "staff": 0, "solo": 0, "groups": 0,
            "entries": 0, "exits": 0, "queue_depth": 0,
            "returning": self.identity.returning_customers,
            "new_visitors": self.identity.new_customers,
            "cameras": {},
        }
        for cam_id, proc in self.processors.items():
            s = proc.stats
            totals["cameras"][cam_id] = s
            cfg = CAMERA_MAP.get(cam_id)
            if cfg and cfg.camera_type == "ENTRY":
                totals["entries"] += s.get("entries", 0)
                totals["exits"] += s.get("exits", 0)
            if cam_id == "CAM_3":
                totals["visitors"] = s.get("visitors", 0)
                totals["solo"] = s.get("solo", 0)
                totals["groups"] = s.get("groups", 0)
            if cam_id == "CAM_5":
                totals["queue_depth"] = s.get("queue_depth", 0)
        totals["staff"] = self.staff_registry.unique_count
        return totals
