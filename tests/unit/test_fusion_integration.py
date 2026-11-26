"""합성 관측을 후보 → 특징 → 보수적 출력으로 연결하는 회귀 시험."""

from pathlib import Path

import pytest

from yll.association import associate
from yll.config import load_yaml
from yll.feature_extractor import extract_features
from yll.lidar import normalize_scan
from yll.rules import apply_conservative_rules
from yll.synthetic_training import make_examples
from yll.training import TrainingConfig, score_model, train_model
from yll.types import (
    CalibrationRecord,
    Decision,
    DistortionModel,
    FusionStatus,
    LaserScanSample,
    RangeSource,
    ReasonCode,
    TimeDomain,
    VisionDetection,
    VisionDetectionFrame,
)


def scene(*, tf_available=True, max_ray_skew_ms=5.0):
    raw = LaserScanSample(
        session_id="synthetic-s1",
        scan_id="scan-1",
        frame_id="laser",
        stamp_first_ray_ns=1_000_000,
        time_domain=TimeDomain.SIM_TIME,
        angle_min_rad=0.0,
        angle_increment_rad=0.5,
        time_increment_s=0.001,
        scan_time_s=0.1,
        range_min_m=0.1,
        range_max_m=10.0,
        ranges_m=(4.0, 0.5),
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
    detections = (
        VisionDetection(
            detection_id="box",
            class_id=0,
            class_name="obstacle",
            confidence=0.8,
            bbox_xyxy_px=(410.0, 220.0, 430.0, 260.0),
        ),
        VisionDetection(
            detection_id="camera-only",
            class_id=0,
            class_name="obstacle",
            confidence=0.8,
            bbox_xyxy_px=(500.0, 220.0, 520.0, 260.0),
        ),
    )
    frame = VisionDetectionFrame(
        session_id=raw.session_id,
        frame_id="cam-1",
        camera_optical_frame="camera",
        stamp_ns=2_000_000,
        time_domain=TimeDomain.SIM_TIME,
        image_size_px=(640, 480),
        model_id="mock",
        detections=detections,
        calibration_id="synthetic",
    )
    result = associate(
        scan,
        frame,
        cal,
        max_gap_m=0.1,
        min_cluster_size=1,
        max_ray_skew_ms=max_ray_skew_ms,
        max_observation_age_ms=200.0,
        now_lidar_ns=3_000_000,
        clock_offset_camera_minus_lidar_ns=0,
        tf_available=tf_available,
    )
    return raw, frame, result


def fuse(candidate, frame, result, score):
    return apply_conservative_rules(
        candidate,
        frame=frame,
        clusters={item.cluster.cluster_id: item.cluster for item in result.clusters},
        now_lidar_clock_ns=3_000_000,
        clock_offset_camera_minus_lidar_ns=0,
        max_age_ms=200.0,
        near_range_m=1.0,
        model_score=score,
        model_id="synthetic-score",
    )


@pytest.mark.parametrize("score", [0.0, 1.0])
def test_end_to_end_ambiguous_wall_and_near_obstacle_survive_model_score(score):
    raw, frame, result = scene()
    camera = next(c for c in result.candidates if c.camera_detection_id == "box")
    features = extract_features(frame, camera, result, class_vocabulary=("obstacle",))
    assert features.features["projected_hit_count"] == 1.0
    assert features.features["projected_nearest_range_m"] == 4.0
    fused = fuse(camera, frame, result, score)
    assert fused.status is FusionStatus.AMBIGUOUS
    assert fused.measured_range_m is None
    assert fused.estimated_range_m is None
    assert fused.range_source is RangeSource.UNKNOWN
    assert fused.decision is Decision.WARNING

    physical = [
        fuse(c, frame, result, score)
        for c in result.candidates
        if c.status is FusionStatus.LIDAR_ONLY
    ]
    near = next(o for o in physical if o.measured_range_m == 0.5)
    assert near.decision is Decision.WARNING
    assert near.range_source is RangeSource.LIDAR_MEASURED
    assert near.risk_score == score
    assert raw.ranges_m == (4.0, 0.5)


def test_camera_only_and_time_gate_are_distinct_missing_features():
    _, frame, result = scene()
    camera = next(c for c in result.candidates if c.camera_detection_id == "camera-only")
    features = extract_features(frame, camera, result, class_vocabulary=("obstacle",))
    assert camera.status is FusionStatus.CAMERA_ONLY
    assert features.features["projected_hit_count"] == 0.0
    assert features.features["projected_nearest_range_m"] is None
    output = fuse(camera, frame, result, 0.0)
    assert output.range_source is RangeSource.UNKNOWN
    assert output.measured_range_m is None
    assert output.decision is Decision.WARNING

    _, frame, result = scene(tf_available=False)
    camera = next(c for c in result.candidates if c.camera_detection_id == "box")
    features = extract_features(frame, camera, result, class_vocabulary=("obstacle",))
    assert camera.status is FusionStatus.STALE
    assert features.features["projected_hit_count"] is None
    assert features.masks["projected_hit_count"] is False
    output = fuse(camera, frame, result, 1.0)
    assert output.status is FusionStatus.STALE
    assert output.range_source is RangeSource.UNKNOWN

    # 전체 스캔 창은 유효하지만 박스에 겹친 4 m 광선은 카메라보다 1 ms 이르다.
    _, frame, result = scene(max_ray_skew_ms=0.0)
    camera = next(c for c in result.candidates if c.camera_detection_id == "box")
    features = extract_features(frame, camera, result, class_vocabulary=("obstacle",))
    assert camera.status is FusionStatus.STALE
    assert ReasonCode.TIME_SKEW_EXCEEDED in camera.reason_codes
    assert features.features["projected_hit_count"] is None
    assert fuse(camera, frame, result, 0.0).range_source is RangeSource.UNKNOWN


def test_trained_synthetic_model_score_flows_to_rules_without_suppressing_lidar():
    config_path = Path(__file__).resolve().parents[2] / "configs" / "synthetic_training.yaml"
    config = load_yaml(config_path)
    examples = make_examples(config)
    settings = TrainingConfig(
        seed=config["seed"],
        epochs=config["epochs"],
        learning_rate=config["learning_rate"],
        l2=config["l2"],
        train_fraction=config["train_fraction"],
        validation_fraction=config["validation_fraction"],
    )
    artifact = train_model(
        examples,
        tuple(examples[0].vector.features),
        settings,
        git_commit="synthetic-integration-test",
        git_dirty=True,
        license_notes="synthetic only",
    )
    _, frame, result = scene()
    camera = next(c for c in result.candidates if c.camera_detection_id == "box")
    features = extract_features(frame, camera, result, class_vocabulary=("obstacle",))
    score = score_model(artifact, features)
    assert 0.0 <= score <= 1.0
    camera_output = fuse(camera, frame, result, score)
    assert camera_output.risk_score == score
    assert camera_output.score_is_calibrated is False
    assert camera_output.measured_range_m is None
    outputs = [
        fuse(c, frame, result, score)
        for c in result.candidates
        if c.status is FusionStatus.LIDAR_ONLY
    ]
    near = next(o for o in outputs if o.measured_range_m == 0.5)
    assert near.decision is Decision.WARNING
    assert near.risk_score == score
