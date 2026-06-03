"""End-to-end CV pipeline orchestrator."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path

import cv2

from app.config import settings
from pipeline.detect import PersonDetector
from pipeline.event_generator import EventGenerator
from pipeline.queue_detector import QueueDetector
from pipeline.reentry_detector import ReentryDetector
from pipeline.session_manager import EntryExitDetector, SessionManager
from pipeline.staff_detector import StaffDetector
from pipeline.track import ByteTracker
from pipeline.visitor_identity import VisitorIdentityService
from pipeline.zones import ZoneMapper


class PipelineRunner:
    """Process a CCTV video through detect → track → session → events."""

    def __init__(
        self,
        video_path: str,
        store_id: str = "STORE_BLR_001",
        camera_id: str = "CAM_FLOOR_01",
        output_path: str | None = None,
    ):
        self.video_path = video_path
        self.store_id = store_id
        self.camera_id = camera_id
        self.output_path = output_path or settings.events_jsonl_path

        self.detector = PersonDetector()
        self.tracker = ByteTracker()
        self.zone_mapper = ZoneMapper(store_id=store_id)
        self.entry_exit = EntryExitDetector()
        self.sessions = SessionManager(store_id=store_id)
        self.identity = VisitorIdentityService(
            store_id=store_id,
            reentry_window_minutes=settings.reentry_window_minutes,
        )
        self.reentry = ReentryDetector(window_minutes=settings.reentry_window_minutes)
        self.staff = StaffDetector()
        self.queue = QueueDetector()
        self.events = EventGenerator(store_id, camera_id, self.output_path)

        self._track_zones: dict[int, str | None] = {}
        self._dwell_accum: dict[tuple[int, str], int] = {}
        self._last_dwell_emit: dict[tuple[int, str], int] = {}

    def run(self, max_frames: int | None = None) -> int:
        cap = cv2.VideoCapture(self.video_path)
        if not cap.isOpened():
            raise FileNotFoundError(f"Cannot open video: {self.video_path}")

        fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
        frame_ms = int(1000 / fps)
        frame_idx = 0
        event_count = 0

        while True:
            ret, frame = cap.read()
            if not ret:
                break
            if max_frames and frame_idx >= max_frames:
                break

            h, w = frame.shape[:2]
            timestamp = datetime.now(timezone.utc)

            detections = self.detector.detect_frame(frame, frame_idx)
            tracks = self.tracker.update(detections, frame, frame_idx)

            for track in tracks:
                y_norm = track.bbox[3] / h
                crossing = self.entry_exit.check_crossing(track.track_id, y_norm)

                if crossing == "ENTRY":
                    identity = self.identity.resolve_at_entry(frame, track.bbox, timestamp)
                    session = self.sessions.on_entry(
                        track.track_id, timestamp,
                        visitor_id=identity.visitor_id,
                        is_returning=identity.is_returning,
                        visit_count=identity.visit_count,
                        recognition_confidence=identity.confidence,
                        recognition_method=identity.method,
                    )
                    if identity.is_returning:
                        self.events.reentry(
                            identity.visitor_id,
                            metadata={
                                "visit_count": identity.visit_count,
                                "method": identity.method,
                                "track_id": track.track_id,
                            },
                            timestamp=timestamp,
                            confidence=identity.confidence,
                        )
                    else:
                        self.events.entry(
                            session.visitor_id,
                            timestamp=timestamp,
                            confidence=track.confidence,
                            metadata={"track_id": track.track_id},
                        )
                    self.staff.record_entry(track.track_id, timestamp)

                elif crossing == "EXIT":
                    session = self.sessions.on_exit(track.track_id, timestamp)
                    if session:
                        self.identity.record_exit(
                            session.visitor_id, track.track_id, timestamp, frame, track.bbox
                        )
                        self.events.exit(
                            session.visitor_id,
                            timestamp=timestamp,
                            confidence=track.confidence,
                            is_staff=session.is_staff,
                            metadata={"track_id": track.track_id},
                        )

                zone_id = self.zone_mapper.zone_for_bbox(track.bbox, w, h)
                prev_zone = self._track_zones.get(track.track_id)
                session = self.sessions.get_active_session(track.track_id)

                if zone_id and zone_id != prev_zone and session:
                    self.events.zone_enter(
                        session.visitor_id,
                        zone_id,
                        timestamp=timestamp,
                        confidence=track.confidence,
                        is_staff=session.is_staff,
                    )
                    session.zones_visited.add(zone_id)
                    self.staff.record_zone_visit(track.track_id, zone_id, timestamp)
                    if self.staff.apply_to_session(track.track_id, self.sessions):
                        self.events.staff_flag(session.visitor_id, timestamp=timestamp)

                if zone_id and session:
                    key = (track.track_id, zone_id)
                    self._dwell_accum[key] = self._dwell_accum.get(key, 0) + frame_ms
                    last_emit = self._last_dwell_emit.get(key, 0)
                    if self._dwell_accum[key] - last_emit >= settings.dwell_emit_interval_ms:
                        self.events.zone_dwell(
                            session.visitor_id,
                            zone_id,
                            dwell_ms=settings.dwell_emit_interval_ms,
                            timestamp=timestamp,
                            is_staff=session.is_staff,
                        )
                        self._last_dwell_emit[key] = self._dwell_accum[key]

                self._track_zones[track.track_id] = zone_id

                queue_state = self.queue.update(track.track_id, zone_id)
                if queue_state and session:
                    self.events.billing_queue(
                        queue_state.queue_depth,
                        visitor_id=session.visitor_id,
                        timestamp=timestamp,
                    )

            frame_idx += 1

        cap.release()
        event_count = self.events.flush()
        return event_count


def main():
    parser = argparse.ArgumentParser(description="Run store intelligence CV pipeline")
    parser.add_argument("video", help="Path to CCTV video file")
    parser.add_argument("--store-id", default="STORE_BLR_001")
    parser.add_argument("--camera-id", default="CAM_FLOOR_01")
    parser.add_argument("--output", default=None)
    parser.add_argument("--max-frames", type=int, default=None)
    args = parser.parse_args()

    runner = PipelineRunner(
        args.video, args.store_id, args.camera_id, args.output
    )
    count = runner.run(max_frames=args.max_frames)
    print(f"Pipeline complete. {count} events written to {runner.output_path}")


if __name__ == "__main__":
    main()
