"""합성 관측에서 각도별 위험의 출처와 결측 구분을 검증한다."""

from __future__ import annotations

import math
from dataclasses import replace

from yll.association import cluster_scan
from yll.dashboard.risk import build_risk_sectors
from yll.lidar.preprocess import NormalizedScan, normalize_scan
from yll.rules import apply_conservative_rules
from yll.types import (
    Decision,
    FusedObject,
    FusionCandidate,
    FusionStatus,
    LaserScanSample,
    TimeDomain,
    VisionDetection,
    VisionDetectionFrame,
)


def _sample(
    ranges_m: tuple[float, ...], *, angle_min_deg: int = -26, angle_increment_deg: int = 10
) -> LaserScanSample:
    return LaserScanSample(
        session_id="risk-fixture",
        scan_id="synthetic-scan",
        frame_id="laser",
        stamp_first_ray_ns=1_000_000_000,
        time_domain=TimeDomain.SIM_TIME,
        angle_min_rad=math.radians(angle_min_deg),
        angle_increment_rad=math.radians(angle_increment_deg),
        time_increment_s=0.001,
        scan_time_s=0.02,
        range_min_m=0.1,
        range_max_m=12.0,
        ranges_m=ranges_m,
    )


def _lidar_objects(scan: NormalizedScan) -> tuple[FusedObject, ...]:
    objects = []
    for group in cluster_scan(scan, max_gap_m=0.2, min_cluster_size=1):
        cluster = group.cluster
        candidate = FusionCandidate(
            session_id=scan.session_id,
            candidate_id=cluster.cluster_id,
            stamp_ns=cluster.stamp_ns,
            time_domain=scan.time_domain,
            camera_detection_id=None,
            lidar_cluster_ids=(cluster.cluster_id,),
            status=FusionStatus.LIDAR_ONLY,
            pair_skew_ms=None,
            tf_available=False,
            calibration_id=None,
        )
        objects.append(
            apply_conservative_rules(
                candidate,
                frame=None,
                clusters={cluster.cluster_id: cluster},
                now_lidar_clock_ns=scan.scan_end_ns,
                clock_offset_camera_minus_lidar_ns=0,
                max_age_ms=100.0,
                near_range_m=1.0,
            )
        )
    return tuple(objects)


def _camera_warning(scan: NormalizedScan) -> FusedObject:
    frame = VisionDetectionFrame(
        session_id=scan.session_id,
        frame_id="synthetic-image",
        camera_optical_frame="camera",
        stamp_ns=scan.stamp_first_ray_ns,
        time_domain=scan.time_domain,
        image_size_px=(640, 480),
        model_id="synthetic",
        detections=(
            VisionDetection(
                detection_id="box",
                class_id=0,
                class_name="box",
                confidence=0.9,
                bbox_xyxy_px=(300, 200, 350, 240),
            ),
        ),
    )
    candidate = FusionCandidate(
        session_id=frame.session_id,
        candidate_id="camera-box",
        stamp_ns=frame.stamp_ns,
        time_domain=frame.time_domain,
        camera_detection_id="box",
        status=FusionStatus.CAMERA_ONLY,
        pair_skew_ms=None,
        tf_available=False,
        calibration_id=None,
    )
    result = apply_conservative_rules(
        candidate,
        frame=frame,
        clusters={},
        now_lidar_clock_ns=scan.scan_end_ns,
        clock_offset_camera_minus_lidar_ns=0,
        max_age_ms=100.0,
        near_range_m=1.0,
    )
    return replace(result, bearing_camera_rad=math.radians(7))


def test_near_lidar_warning_has_priority_over_unknown_in_same_sector() -> None:
    raw = _sample((math.inf, math.inf, 2.0, 0.8, 3.0, math.inf))
    scan = normalize_scan(raw, span_tolerance_ratio=1.1)
    far_right, near_left, far_left = _lidar_objects(scan)

    assert near_left.decision is Decision.WARNING
    assert far_right.decision is far_left.decision is Decision.UNKNOWN
    evidence = build_risk_sectors(scan, (far_left, far_right, near_left))
    bins = {sector["start_deg"]: sector for sector in evidence["sectors"]}

    assert evidence["frame_id"] == "laser"
    warning = bins[0]
    assert warning["state"] == "WARNING"
    assert warning["warning_ids"] == [near_left.object_id]
    assert warning["unknown_ids"] == [far_left.object_id]
    assert warning["valid_ray_count"] == 2
    assert warning["min_observed_range_m"] == 0.8
    assert bins[-15]["state"] == "OBSERVATION_UNKNOWN"
    assert bins[-15]["unknown_ids"] == [far_right.object_id]
    assert bins[-15]["min_observed_range_m"] == 2.0
    assert bins[15]["state"] == "OBSERVATION_UNKNOWN"
    assert bins[15]["min_observed_range_m"] is None
    assert raw.ranges_m == (math.inf, math.inf, 2.0, 0.8, 3.0, math.inf)


def test_observed_sector_requires_an_actual_valid_return() -> None:
    raw = _sample((2.0, 3.0, math.nan, math.inf, 0.0, 13.0), angle_min_deg=1, angle_increment_deg=5)
    scan = normalize_scan(raw, span_tolerance_ratio=1.1)
    evidence = build_risk_sectors(scan, ())
    bins = {sector["start_deg"]: sector for sector in evidence["sectors"]}

    assert [(sector["start_deg"], sector["end_deg"]) for sector in evidence["sectors"]] == [
        (start, start + 15) for start in range(-180, 180, 15)
    ]
    assert bins[0]["state"] == "OBSERVED"
    assert bins[0]["valid_ray_count"] == 2
    assert bins[0]["min_observed_range_m"] == 2.0
    for angle in (-180, 15, 165):
        assert bins[angle]["state"] == "OBSERVATION_UNKNOWN"
        assert bins[angle]["valid_ray_count"] == 0
        assert bins[angle]["min_observed_range_m"] is None


def test_unlocated_evidence_does_not_inherit_an_angle_from_another_frame() -> None:
    scan = normalize_scan(_sample((0.8,), angle_min_deg=7), span_tolerance_ratio=1.1)
    (lidar,) = _lidar_objects(scan)
    camera = _camera_warning(scan)
    evidence = build_risk_sectors(
        scan,
        (
            camera,
            replace(lidar, object_id="other-frame", frame_id="other-laser"),
            replace(lidar, object_id="other-session", session_id="other-session"),
            replace(
                lidar,
                object_id="other-clock",
                time_domain=TimeDomain.ROS_TIME,
                decision=Decision.UNKNOWN,
            ),
        ),
    )

    assert camera.measured_range_m is None
    assert camera.estimated_range_m is None
    assert set(evidence["unlocated_warning_ids"]) == {"camera-box", "other-frame", "other-session"}
    assert evidence["unlocated_unknown_ids"] == ["other-clock"]
    assert all(not sector["warning_ids"] for sector in evidence["sectors"])


def test_half_turn_bearings_share_the_rear_sector() -> None:
    scan = normalize_scan(_sample((0.8,), angle_min_deg=180), span_tolerance_ratio=1.1)
    (lidar,) = _lidar_objects(scan)
    evidence = build_risk_sectors(
        scan,
        (
            replace(lidar, bearing_laser_rad=math.pi),
            replace(lidar, object_id="pending", bearing_laser_rad=-math.pi, decision=None),
        ),
    )

    rear = evidence["sectors"][0]
    assert rear["start_deg"] == -180
    assert rear["valid_ray_count"] == 1
    assert rear["warning_ids"] == [lidar.object_id]
    assert rear["unknown_ids"] == ["pending"]
    assert evidence["sectors"][-1]["state"] == "OBSERVATION_UNKNOWN"
