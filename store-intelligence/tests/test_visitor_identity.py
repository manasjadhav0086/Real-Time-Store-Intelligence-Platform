"""Tests for visitor identity and face recognition."""

from __future__ import annotations

from datetime import datetime, timezone

import numpy as np
import pytest

from pipeline.visitor_identity import VisitorIdentityService


def test_new_visitor_gets_unique_id():
    svc = VisitorIdentityService(store_id="ST1008")
    ts = datetime.now(timezone.utc)

    frame1 = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
    frame2 = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
    bbox = [200, 100, 400, 450]

    r1 = svc.resolve_at_entry(frame1, bbox, ts)
    r2 = svc.resolve_at_entry(frame2, bbox, ts)

    assert r1.is_new
    assert r2.is_new
    assert r1.visitor_id != r2.visitor_id


def test_returning_customer_after_exit():
    svc = VisitorIdentityService(store_id="ST1008")
    frame = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
    bbox = [200, 100, 400, 450]
    ts = datetime.now(timezone.utc)

    first = svc.resolve_at_entry(frame, bbox, ts)
    assert first.is_new
    assert not first.is_returning

    svc.record_exit(first.visitor_id, track_id=1, timestamp=ts, frame=frame, bbox=bbox)

    # Same appearance → returning customer
    second = svc.resolve_at_entry(frame, bbox, ts)
    assert second.is_returning
    assert second.visitor_id == first.visitor_id
    assert second.visit_count >= 2
    assert second.event_type in ("RETURNING_CUSTOMER", "REENTRY")


def test_profile_persistence_roundtrip():
    svc = VisitorIdentityService(store_id="ST1008")
    frame = np.random.randint(50, 200, (480, 640, 3), dtype=np.uint8)
    bbox = [150, 80, 350, 420]
    ts = datetime.now(timezone.utc)

    result = svc.resolve_at_entry(frame, bbox, ts)
    svc.record_exit(result.visitor_id, 1, ts, frame, bbox)

    rows = [svc.profiles[result.visitor_id].to_dict()]

    svc2 = VisitorIdentityService(store_id="ST1008")
    svc2.load_profiles_from_db(rows)

    again = svc2.resolve_at_entry(frame, bbox, ts)
    assert again.is_returning
    assert again.visitor_id == result.visitor_id
