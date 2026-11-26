from __future__ import annotations

from dataclasses import replace

import pytest

from yll.rules import apply_conservative_rules
from yll.types import (
    Decision,
    FusionCandidate,
    FusionStatus,
    LidarCluster,
    RangeSource,
    ReasonCode,
    TimeDomain,
    VisionDetection,
    VisionDetectionFrame,
)


def inputs():
    stamp = 1_000_000_000
    frame = VisionDetectionFrame(
        session_id="s", frame_id="image1", camera_optical_frame="camera", stamp_ns=stamp,
        time_domain=TimeDomain.SIM_TIME, image_size_px=(640, 480), model_id="mock",
        detections=(VisionDetection(detection_id="det", class_id=0, class_name="box",
                                    confidence=0.9, bbox_xyxy_px=(10, 10, 100, 100)),),
    )
    cluster = LidarCluster(
        session_id="s", scan_id="scan", cluster_id="c", frame_id="laser", stamp_ns=stamp,
        time_domain=TimeDomain.SIM_TIME, timing_quality=True, ray_index_start=0, ray_index_end=1,
        valid_return_count=2, bearing_start_rad=0.0, bearing_end_rad=0.2, nearest_range_m=0.8,
        median_range_m=0.9, range_spread_m=0.2,
    )
    candidate = FusionCandidate(
        session_id="s", candidate_id="cand", stamp_ns=stamp, time_domain=TimeDomain.SIM_TIME,
        camera_detection_id=None, lidar_cluster_ids=("c",), status=FusionStatus.LIDAR_ONLY,
        pair_skew_ms=None, tf_available=False, calibration_id=None,
    )
    return frame, cluster, candidate


def apply(candidate, frame, cluster, **overrides):
    kwargs = dict(frame=frame, clusters={"c": cluster}, now_lidar_clock_ns=1_010_000_000,
                  clock_offset_camera_minus_lidar_ns=0, max_age_ms=100.0, near_range_m=1.0)
    kwargs.update(overrides)
    return apply_conservative_rules(candidate, **kwargs)


def test_near_lidar_warning_cannot_be_suppressed_by_model_or_missing_vision():
    _, cluster, candidate = inputs()
    result = apply(candidate, None, cluster, model_score=0.0, model_id="synthetic")
    assert result.decision is Decision.WARNING
    assert result.range_source is RangeSource.LIDAR_MEASURED
    assert result.measured_range_m == 0.8
    assert result.stamp_ns == cluster.stamp_ns
    assert result.score_is_calibrated is False


def test_camera_only_and_ambiguous_do_not_fabricate_range():
    frame, cluster, candidate = inputs()
    camera = replace(candidate, camera_detection_id="det", lidar_cluster_ids=(),
                     status=FusionStatus.CAMERA_ONLY)
    ambiguous = replace(candidate, camera_detection_id="det", status=FusionStatus.AMBIGUOUS,
                        reason_codes=(ReasonCode.BACKGROUND_RETURN_SUSPECTED,))
    for item in (camera, ambiguous):
        result = apply(item, frame, cluster, model_score=0.0)
        assert result.decision is Decision.WARNING
        assert result.measured_range_m is None
        assert result.estimated_range_m is None
        assert result.bearing_laser_rad is None
        assert result.range_source is RangeSource.UNKNOWN


def test_expired_lidar_becomes_unknown_without_range():
    frame, cluster, candidate = inputs()
    result = apply(candidate, frame, cluster, now_lidar_clock_ns=1_200_000_000)
    assert result.status is FusionStatus.STALE
    assert result.decision is Decision.UNKNOWN
    assert result.measured_range_m is None
    assert ReasonCode.EXPIRED in result.reason_codes


def test_unknown_clock_requires_independent_camera_age_and_degrades():
    frame, cluster, candidate = inputs()
    camera = replace(candidate, camera_detection_id="det", lidar_cluster_ids=(),
                     status=FusionStatus.CAMERA_ONLY)
    with pytest.raises(ValueError, match="camera clock"):
        apply(camera, frame, cluster, clock_offset_camera_minus_lidar_ns=None)
    result = apply(camera, frame, cluster, clock_offset_camera_minus_lidar_ns=None,
                   now_camera_clock_ns=1_020_000_000)
    assert result.status is FusionStatus.STALE
    assert result.observation_age_ms == 20.0
    assert result.range_source is RangeSource.UNKNOWN


def test_wrong_cluster_rejected_and_invalid_model_score_does_not_block_warning():
    frame, cluster, candidate = inputs()
    with pytest.raises(ValueError, match="cluster"):
        apply(candidate, frame, cluster, clusters={})
    result = apply(candidate, frame, cluster, model_score=float("nan"), model_id="bad")
    assert result.decision is Decision.WARNING
    assert result.risk_score is None
    assert result.model_id is None
