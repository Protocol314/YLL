from __future__ import annotations

import hashlib
import json

import pytest

from yll.config import load_fusion_config
from yll.dashboard import live
from yll.dashboard.decision_model import FEATURES, DecisionModel
from yll.types import (
    CalibrationRecord,
    DistortionModel,
    LaserScanSample,
    TimeDomain,
    VisionDetection,
    VisionDetectionFrame,
)

STAMP = 1_800_000_000_000_000_000


def test_pose_is_bound_to_camera_frame_expires_and_clears_on_camera_off(monkeypatch):
    monkeypatch.setattr(live.time, "time_ns", lambda: STAMP + 100_000_000)
    state = live.LiveState(
        load_fusion_config("configs/fusion.yaml"), pose_max_age_ns=500_000_000,
    )
    pose = {
        "status": "VALID", "roll_deg": 12.0, "stamp_ns": STAMP, "frame_id": "image",
        "completed_at_unix_ns": STAMP + 10_000_000,
    }
    metadata = {"stamp_ns": STAMP, "frame_id": "image", "width": 640, "height": 480}
    with pytest.raises(ValueError, match="same acquisition"):
        state.update_camera(None, b"jpeg", **metadata, camera_pose={**pose, "frame_id": "other"})
    state.update_camera(None, b"jpeg", **metadata, camera_pose=pose)
    current = state.snapshot()["camera_pose"]
    assert current["roll_deg"] == 12.0
    assert current["stamp_ns"] == str(STAMP)
    assert current["completed_at_unix_ns"] == str(STAMP + 10_000_000)
    monkeypatch.setattr(live.time, "time_ns", lambda: STAMP + 700_000_000)
    expired = state.snapshot()["camera_pose"]
    assert expired["status"] == "STALE"
    assert expired["roll_deg"] is None
    assert expired["stamp_ns"] == str(STAMP)
    state.set_controls(camera=False, lidar=True, ai=False)
    assert state.snapshot()["camera_pose"] is None


def test_local_decision_scores_do_not_change_warning_or_range(tmp_path, monkeypatch):
    names = ["class:box", "class:other", *FEATURES]
    coefficients = {"weights": [0.0] * (2 * len(names)), "bias": 0.0}
    encoded = json.dumps(coefficients, sort_keys=True, separators=(",", ":")).encode()
    artifact = {
        "artifact_version": 1, "model_type": "logistic_regression_stdlib",
        "feature_order_version": "synthetic-candidate-v1", "score_is_calibrated": False,
        "purpose": "research_only_no_safety_policy", "feature_order": names,
        "preprocessing": {
            "missing": "train_mean_plus_presence_mask", "mean": [0.0] * len(names),
            "scale": [1.0] * len(names),
            "encoded_order": names + [f"{name}__present" for name in names],
        },
        **coefficients, "threshold": 0.8, "weights_sha256": hashlib.sha256(encoded).hexdigest(),
    }
    path = tmp_path / "model.json"
    path.write_text(json.dumps({**artifact, "bias": 0.3}), encoding="utf-8")
    with pytest.raises(ValueError, match="SHA-256"):
        DecisionModel(path)
    path.write_text(json.dumps(artifact), encoding="utf-8")
    model = DecisionModel(path)
    monkeypatch.setattr(live.time, "time_ns", lambda: STAMP + 10_000_000)
    calibration = CalibrationRecord(
        calibration_id="field-fixture", created_utc="2026-01-01T00:00:00Z",
        source_frame="laser", target_frame="camera", image_size_px=(640, 480),
        camera_matrix=((100.0, 0.0, 320.0), (0.0, 100.0, 240.0), (0.0, 0.0, 1.0)),
        distortion_model=DistortionModel.PLUMB_BOB, distortion_coeffs=(0.0,) * 5,
        images_rectified=False, T_camera_laser=(
            (1.0, 0.0, 0.0, 0.0), (0.0, 1.0, 0.0, 0.0),
            (0.0, 0.0, 1.0, 4.0), (0.0, 0.0, 0.0, 1.0),
        ),
        intrinsic_rms_px=0.5, extrinsic_heldout_residual_px=1.0, sample_count=16,
        is_synthetic=False, is_validated=True,
    )
    state = live.LiveState(
        load_fusion_config("configs/fusion.yaml"), weights_enabled=True, calibration=calibration,
        clock_offset_ns=0, decision_model=model,
    )
    state.update_scan(LaserScanSample(
        session_id=state.session_id, scan_id="scan", frame_id="laser",
        stamp_first_ray_ns=STAMP - 1_000_000, time_domain=TimeDomain.ROS_TIME,
        angle_min_rad=0.0, angle_increment_rad=0.01, time_increment_s=0.001,
        scan_time_s=0.001, range_min_m=0.05, range_max_m=12.0, ranges_m=(0.8, 0.8),
    ))
    state.sample_scans()
    frame = VisionDetectionFrame(
        session_id=state.session_id, frame_id="image", camera_optical_frame="camera",
        stamp_ns=STAMP, time_domain=TimeDomain.ROS_TIME, image_size_px=(640, 480),
        model_id="yolo26n-test", calibration_id=calibration.calibration_id,
        detections=(VisionDetection(detection_id="box", class_id=0, class_name="box",
                                    confidence=0.8, bbox_xyxy_px=(10, 20, 30, 40)),),
    )
    state.update_camera(frame, None, stamp_ns=STAMP, frame_id="image", width=640, height=480)
    view = state.snapshot()
    candidate = view["fusion"]["objects"][0]
    assert view["decision_model_id"] == model.model_id
    assert candidate["decision_score"] == 0.5
    assert candidate["decision_above_threshold"] is False
    assert candidate["status"] == "camera_only"
    assert candidate["range_m"] is None
    assert candidate["decision"] == "WARNING"
    state.set_controls(camera=True, lidar=False, ai=True)
    without_lidar = state.snapshot()
    candidate = without_lidar["fusion"]["objects"][0]
    assert "decision_score" not in candidate
    assert without_lidar["risk_sectors"]["sectors"][12]["state"] == "WARNING"
    state.set_controls(camera=True, lidar=True, ai=False)
    assert state.snapshot()["fusion"]["objects"] == ()
