import math
from dataclasses import replace

import pytest

from yll.association import associate, cluster_scan
from yll.lidar import normalize_scan
from yll.types import (
    CalibrationRecord,
    DistortionModel,
    FusionStatus,
    LaserScanSample,
    ReasonCode,
    TimeDomain,
    VisionDetection,
    VisionDetectionFrame,
)


def setup(ranges=(1.0,), *, increment=0.01, timing=0.001, detections=None):
    raw = LaserScanSample(
        session_id="s",
        scan_id="scan",
        frame_id="laser",
        stamp_first_ray_ns=1_000_000,
        time_domain=TimeDomain.SIM_TIME,
        angle_min_rad=0.0,
        angle_increment_rad=increment,
        time_increment_s=timing,
        scan_time_s=0.1,
        range_min_m=0.1,
        range_max_m=10.0,
        ranges_m=ranges,
    )
    scan = normalize_scan(raw, span_tolerance_ratio=1.05)
    cal = CalibrationRecord(
        calibration_id="synthetic",
        created_utc="2026-01-01T00:00:00Z",
        source_frame="laser",
        target_frame="camera",
        image_size_px=(640, 480),
        camera_matrix=((100.0, 0.0, 320.0), (0.0, 100.0, 240.0), (0.0, 0.0, 1.0)),
        distortion_model=DistortionModel.PLUMB_BOB,
        distortion_coeffs=(0.0,) * 5,
        images_rectified=False,
        T_camera_laser=(
            (1.0, 0.0, 0.0, 0.0),
            (0.0, 1.0, 0.0, 0.0),
            (0.0, 0.0, 1.0, 4.0),
            (0.0, 0.0, 0.0, 1.0),
        ),
        intrinsic_rms_px=None,
        extrinsic_heldout_residual_px=None,
        sample_count=None,
        is_synthetic=True,
        is_validated=False,
    )
    if detections is None:
        detections = (
            VisionDetection(
                detection_id="box",
                class_id=0,
                class_name="obstacle",
                confidence=0.8,
                bbox_xyxy_px=(340.0, 200.0, 350.0, 280.0),
            ),
        )
    frame = VisionDetectionFrame(
        session_id="s",
        frame_id="cam",
        camera_optical_frame="camera",
        stamp_ns=2_000_000,
        time_domain=TimeDomain.SIM_TIME,
        image_size_px=(640, 480),
        model_id="mock",
        detections=detections,
        calibration_id="synthetic",
    )
    return raw, scan, cal, frame


def call(scan, frame, cal, **changes):
    args = dict(
        max_gap_m=0.15,
        min_cluster_size=2,
        max_ray_skew_ms=5.0,
        max_observation_age_ms=200.0,
        now_lidar_ns=10_000_000,
        clock_offset_camera_minus_lidar_ns=0,
    )
    args.update(changes)
    return associate(scan, frame, cal, **args)


def test_cluster_breaks_on_invalid_and_gap_and_preserves_noise_and_input():
    raw, scan, _, _ = setup((1.0, 1.0, math.nan, 4.0, 4.0, 8.0))
    before = raw.ranges_m
    clusters = cluster_scan(scan, max_gap_m=0.15, min_cluster_size=2)
    assert [x.ray_indices for x in clusters] == [(0, 1), (3, 4), (5,)]
    assert clusters[0].cluster.median_range_m == 1.0
    assert clusters[2].cluster.is_noise
    assert raw.ranges_m is before


def test_circular_join_only_for_full_revolution():
    _, scan, _, _ = setup(
        (1.0, math.inf, math.inf, math.inf, math.inf, math.inf, math.inf, 1.0),
        increment=math.pi / 4,
    )
    clusters = cluster_scan(scan, max_gap_m=0.8, min_cluster_size=2, circular=True)
    assert clusters[0].ray_indices == (7, 0)
    assert clusters[0].cluster.ray_index_start > clusters[0].cluster.ray_index_end
    _, partial, _, _ = setup((1.0, 1.0, 1.0), increment=0.1)
    with pytest.raises(ValueError, match="full revolution"):
        cluster_scan(partial, max_gap_m=1.0, min_cluster_size=2, circular=True)


def test_wall_projection_and_overlapping_boxes_stay_ambiguous_and_lidar_preserved():
    boxes = tuple(
        VisionDetection(
            detection_id=i,
            class_id=0,
            class_name="box",
            confidence=0.9,
            bbox_xyxy_px=(410.0, 220.0, 430.0, 260.0),
        )
        for i in ("a", "b")
    )
    raw, scan, cal, frame = setup((4.0,), detections=boxes)
    result = call(scan, frame, cal)
    assert [c.status for c in result.candidates] == [
        FusionStatus.AMBIGUOUS,
        FusionStatus.AMBIGUOUS,
        FusionStatus.LIDAR_ONLY,
    ]
    assert result.candidates[0].lidar_cluster_ids == result.candidates[1].lidar_cluster_ids
    assert result.candidates[0].reason_codes == (ReasonCode.BACKGROUND_RETURN_SUSPECTED,)
    assert raw.ranges_m == (4.0,)


def test_no_ray_is_camera_only_and_original_stamp_preserved():
    _, scan, cal, frame = setup((math.inf,))
    result = call(scan, frame, cal)
    assert len(result.candidates) == 1
    assert result.candidates[0].status is FusionStatus.CAMERA_ONLY
    assert result.candidates[0].lidar_cluster_ids == ()
    assert result.candidates[0].stamp_ns == frame.stamp_ns


def test_missing_transform_calibration_and_time_domain_are_stale_but_lidar_preserved():
    _, scan, cal, frame = setup()
    for kwargs, expected in [
        ({"tf_available": False}, ReasonCode.TF_UNAVAILABLE),
        ({}, ReasonCode.CALIBRATION_INVALID),
    ]:
        altered = cal if kwargs else replace(cal, calibration_id="wrong")
        result = call(scan, frame, altered, **kwargs)
        assert result.candidates[0].status is FusionStatus.STALE
        assert expected in result.candidates[0].reason_codes
        assert result.candidates[1].status is FusionStatus.LIDAR_ONLY
    result = call(scan, replace(frame, time_domain=TimeDomain.SYSTEM_TIME), cal)
    assert ReasonCode.TIME_SKEW_EXCEEDED in result.candidates[0].reason_codes


def test_real_calibration_requires_field_validation_but_synthetic_fixture_is_allowed():
    _, scan, cal, frame = setup()
    result = call(scan, frame, replace(cal, is_synthetic=False))
    assert result.candidates[0].status is FusionStatus.STALE
    assert ReasonCode.CALIBRATION_INVALID in result.candidates[0].reason_codes
    assert result.projected_rays == ()
    assert result.candidates[1].status is FusionStatus.LIDAR_ONLY
    validated = replace(
        cal, is_synthetic=False, is_validated=True, extrinsic_heldout_residual_px=1.0
    )
    assert call(scan, frame, validated).candidates[0].status is FusionStatus.AMBIGUOUS
    assert call(scan, frame, cal).candidates[0].status is FusionStatus.AMBIGUOUS
    real_clock = replace(scan, time_domain=TimeDomain.ROS_TIME)
    real_frame = replace(frame, time_domain=TimeDomain.ROS_TIME)
    result = call(real_clock, real_frame, cal)
    assert result.candidates[0].status is FusionStatus.STALE
    assert ReasonCode.CALIBRATION_INVALID in result.candidates[0].reason_codes


def test_per_ray_gate_and_stale_scan_and_unknown_clock():
    _, scan, cal, frame = setup((1.0, 1.0, 1.0), timing=0.01)
    box = replace(frame.detections[0], bbox_xyxy_px=(340.0, 200.0, 350.0, 280.0))
    frame = replace(frame, stamp_ns=21_000_000, detections=(box,))
    result = call(scan, frame, cal, now_lidar_ns=22_000_000, max_ray_skew_ms=1.0)
    assert result.candidates[0].status is FusionStatus.AMBIGUOUS
    assert result.candidates[0].pair_skew_ms == 0
    assert [ray.ray_index for ray in result.projected_rays] == [2]
    assert result.candidates[1].stamp_ns == 11_000_000
    first_ray_box = replace(box, bbox_xyxy_px=(340.0, 239.9, 350.0, 240.1))
    result = call(
        scan,
        replace(frame, detections=(first_ray_box,)),
        cal,
        now_lidar_ns=22_000_000,
        max_ray_skew_ms=1.0,
    )
    assert result.candidates[0].status is FusionStatus.STALE
    assert result.candidates[0].reason_codes == (ReasonCode.TIME_SKEW_EXCEEDED,)
    result = call(scan, frame, cal, now_lidar_ns=300_000_000)
    assert all(c.status is FusionStatus.STALE for c in result.candidates)
    result = call(
        scan, frame, cal, now_lidar_ns=22_000_000, clock_offset_camera_minus_lidar_ns=None
    )
    assert result.candidates[0].status is FusionStatus.STALE


def test_unknown_ray_time_requires_explicit_static_and_full_window_gate():
    _, scan, cal, frame = setup(timing=0.0)
    result = call(scan, frame, cal, now_lidar_ns=102_000_000)
    assert result.candidates[0].status is FusionStatus.STALE
    result = call(
        scan, frame, cal, now_lidar_ns=102_000_000, static_scene_only=True, max_ray_skew_ms=100.0
    )
    assert result.candidates[0].status is FusionStatus.AMBIGUOUS
    assert result.candidates[0].pair_skew_ms == 99.0
    result = call(
        scan, frame, cal, now_lidar_ns=102_000_000, static_scene_only=True, max_ray_skew_ms=2.0
    )
    assert result.candidates[0].status is FusionStatus.STALE
