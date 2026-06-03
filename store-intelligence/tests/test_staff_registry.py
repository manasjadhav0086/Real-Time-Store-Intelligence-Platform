"""Tests for unique staff counting."""

from __future__ import annotations

import numpy as np

from pipeline.staff_registry import StaffRegistry


def test_same_staff_two_track_ids_counts_once():
    reg = StaffRegistry(similarity_threshold=0.85, ttl_seconds=10.0)
    sig = np.random.rand(48).astype(np.float32)
    sig /= np.linalg.norm(sig)

    reg.report_active("CAM_4", [(1, sig)])
    reg.report_active("CAM_4", [(99, sig + np.random.randn(48).astype(np.float32) * 0.01)])
    assert reg.unique_count == 1


def test_two_different_staff_counts_two():
    reg = StaffRegistry(similarity_threshold=0.85, ttl_seconds=10.0)
    a = np.zeros(48, dtype=np.float32)
    a[0] = 1.0
    b = np.zeros(48, dtype=np.float32)
    b[1] = 1.0

    reg.report_active("CAM_1", [(1, a), (2, b)])
    assert reg.unique_count == 2


def test_cross_camera_dedup():
    reg = StaffRegistry(similarity_threshold=0.85, ttl_seconds=10.0)
    sig = np.random.rand(48).astype(np.float32)
    sig /= np.linalg.norm(sig)

    reg.report_active("CAM_4", [(1, sig)])
    reg.report_active("CAM_1", [(5, sig)])
    assert reg.unique_count == 1
