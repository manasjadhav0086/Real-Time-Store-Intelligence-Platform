"""Tests for reentry detection."""

import numpy as np
from datetime import datetime, timezone

from pipeline.reentry_detector import ReentryDetector


def test_reentry_within_window():
    detector = ReentryDetector(window_minutes=15)
    appearance = np.array([0.5, 0.3, 0.2], dtype=np.float32)
    exit_time = datetime(2026, 5, 31, 9, 0, tzinfo=timezone.utc)
    detector.record_exit("VIS_001", track_id=1, exit_time=exit_time, appearance=appearance)

    return_time = datetime(2026, 5, 31, 9, 10, tzinfo=timezone.utc)
    result = detector.check_reentry(return_time, appearance)
    assert result.is_reentry is True
    assert result.visitor_id == "VIS_001"


def test_no_reentry_after_window():
    detector = ReentryDetector(window_minutes=15)
    appearance = np.array([0.5, 0.3, 0.2], dtype=np.float32)
    exit_time = datetime(2026, 5, 31, 9, 0, tzinfo=timezone.utc)
    detector.record_exit("VIS_001", track_id=1, exit_time=exit_time, appearance=appearance)

    return_time = datetime(2026, 5, 31, 10, 0, tzinfo=timezone.utc)
    result = detector.check_reentry(return_time, appearance)
    assert result.is_reentry is False


def test_different_appearance_not_reentry():
    detector = ReentryDetector(window_minutes=15)
    appearance_a = np.array([1.0, 0.0, 0.0], dtype=np.float32)
    appearance_b = np.array([0.0, 1.0, 0.0], dtype=np.float32)
    exit_time = datetime(2026, 5, 31, 9, 0, tzinfo=timezone.utc)
    detector.record_exit("VIS_001", track_id=1, exit_time=exit_time, appearance=appearance_a)

    return_time = datetime(2026, 5, 31, 9, 5, tzinfo=timezone.utc)
    result = detector.check_reentry(return_time, appearance_b)
    assert result.is_reentry is False
