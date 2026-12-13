from __future__ import annotations

from dataclasses import replace
from types import SimpleNamespace

from yll.config import load_fusion_config
from yll.dashboard import live
from yll.types import (
    FusionStatus,
    LaserScanSample,
    TimeDomain,
    VisionDetection,
    VisionDetectionFrame,
)

STAMP = 1_800_000_000_000_000_000


def _state(monkeypatch):
    monkeypatch.setattr(live.time, "time_ns", lambda: STAMP + 100_000_000)
    return live.LiveState(load_fusion_config("configs/fusion.yaml"), weights_enabled=True)


def test_window_preserves_short_near_return_and_raw_data(monkeypatch):
    state = _state(monkeypatch)
    state.set_controls(camera=True, lidar=False, ai=True)
    scan = LaserScanSample(
        session_id=state.session_id, scan_id="one", frame_id="laser",
        stamp_first_ray_ns=STAMP - 100_000_000, time_domain=TimeDomain.ROS_TIME,
        angle_min_rad=0.0, angle_increment_rad=0.1, time_increment_s=0.02,
        scan_time_s=0.1, range_min_m=0.05, range_max_m=12.0,
        ranges_m=(0.8, float("inf"), 2.0),
    )
    state.update_scan(scan)
    state.update_scan(replace(scan, scan_id="two", ranges_m=(3.0, 2.0, 4.0),
                              stamp_first_ray_ns=STAMP))
    assert state.snapshot()["lidar"]["rays"] == []
    state.sample_scans()
    view = state.snapshot()
    assert view["lidar"]["scan_count"] == 2
    assert view["lidar"]["min_range_m"] == 0.8
    assert view["lidar"]["rays"][0]["scan_id"] == "one"
    assert view["lidar"]["rays"][0]["stamp_ns"] == str(scan.stamp_first_ray_ns)
    assert view["timestamps"]["scan_first_ray_ns"] == str(STAMP)
    assert view["risk_sectors"]["sectors"][12]["state"] == "WARNING"
    assert not view["controls"]["lidar"]
    assert scan.ranges_m == (0.8, float("inf"), 2.0)


def _camera_frame(state: live.LiveState) -> VisionDetectionFrame:
    return VisionDetectionFrame(
        session_id=state.session_id, frame_id="image-one", camera_optical_frame="camera",
        stamp_ns=STAMP, time_domain=TimeDomain.ROS_TIME, image_size_px=(640, 480),
        model_id="local-yolo", calibration_id=None,
        detections=(VisionDetection(detection_id="box", class_id=0, class_name="box",
                                    confidence=0.8, bbox_xyxy_px=(10, 20, 30, 40)),),
    )


def test_camera_has_unknown_range_original_time_and_matching_preview(monkeypatch):
    state = _state(monkeypatch)
    assert state.snapshot()["camera"]["detection_status"] == "pending"
    frame = _camera_frame(state)
    state.update_camera(frame, b"jpeg-one", stamp_ns=STAMP, frame_id="image-one",
                        width=640, height=480)
    snap = state.snapshot()
    assert snap["timestamps"]["camera_capture_ns"] == str(STAMP)
    assert snap["fusion"]["objects"][0]["range_source"] == "UNKNOWN"
    assert snap["fusion"]["objects"][0]["range_m"] is None
    assert snap["fusion"]["objects"][0]["status"] == "camera_only"
    first_seq = snap["camera"]["seq"]
    state.update_camera(None, None, stamp_ns=STAMP + 1, frame_id="image-two",
                        width=640, height=480, vision_error="error")
    assert state.preview(first_seq) == b"jpeg-one"
    assert state.preview(state.snapshot()["camera"]["seq"]) is None
    assert state.snapshot()["camera"]["detection_status"] == "error"
    monkeypatch.setattr(live.time, "time_ns", lambda: STAMP + 2_000_000_000)
    assert state.snapshot()["camera"]["stale"]
    assert state.snapshot()["fusion"]["objects"] == ()


def test_controls_clear_only_disabled_camera_results_and_preserve_unknown_range(monkeypatch):
    state = _state(monkeypatch)
    frame = _camera_frame(state)
    metadata = {"stamp_ns": STAMP, "frame_id": frame.frame_id, "width": 640, "height": 480}
    candidate = SimpleNamespace(status=FusionStatus.AMBIGUOUS)
    monkeypatch.setattr(state, "_association", lambda *_: ({"box": candidate}, {}))
    state.update_camera(frame, b"jpeg", **metadata)
    snapshot = state.snapshot()
    assert snapshot["fusion"]["objects"][0]["status"] == "ambiguous"
    seq = snapshot["camera"]["seq"]

    state.set_controls(camera=True, lidar=False, ai=True)
    snapshot = state.snapshot()
    assert snapshot["fusion"]["mode"] == "independent"
    assert snapshot["fusion"]["objects"][0]["status"] == "camera_only"
    assert snapshot["fusion"]["objects"][0]["range_m"] is None

    state.set_controls(camera=True, lidar=False, ai=False)
    assert state.snapshot()["camera"]["detection_status"] == "disabled"
    assert state.snapshot()["camera"]["detections"] == []
    assert state.preview(seq) == b"jpeg"
    state.set_controls(camera=True, lidar=False, ai=True)
    assert state.snapshot()["camera"]["detection_status"] == "pending"
    assert state.snapshot()["fusion"]["objects"] == ()

    previous = state.controls().revision
    state.set_controls(camera=False, lidar=False, ai=True)
    assert state.preview(seq) is None
    assert state.snapshot()["camera"]["seq"] is None
    state.set_controls(camera=True, lidar=False, ai=True)
    state.update_camera(frame, b"replayed", **metadata, control_revision=previous)
    assert state.snapshot()["camera"]["seq"] is None


def test_camera_commit_rechecks_revision_after_association(monkeypatch):
    state = _state(monkeypatch)

    def interrupted_association(*_args):
        state.set_controls(camera=False, lidar=True, ai=True)
        state.set_controls(camera=True, lidar=True, ai=True)
        return {}, {}

    monkeypatch.setattr(state, "_association", interrupted_association)
    state.update_camera(_camera_frame(state), b"jpeg", stamp_ns=STAMP, frame_id="image-one",
                        width=640, height=480, control_revision=0)
    assert state.snapshot()["camera"]["seq"] is None


def test_ai_off_expires_analyzed_mask_and_keeps_receiving_raw_preview(monkeypatch):
    monkeypatch.setattr(live.time, "time_ns", lambda: STAMP + 100_000_000)
    state = live.LiveState(load_fusion_config("configs/fusion.yaml"),
                           weights_enabled=True, fast_preview=True)
    state.update_camera(_camera_frame(state), b"overlay", stamp_ns=STAMP, frame_id="image-one",
                        width=640, height=480, semantic_status="ready",
                        semantic_classes=("road", "sidewalk"))
    before = state.snapshot()["camera"]
    assert before["semantic_classes"] == ["road", "sidewalk"]
    assert state.preview(before["seq"]) == b"overlay"

    controls = state.set_controls(camera=True, lidar=True, ai=False)
    state.update_preview(b"raw", stamp_ns=STAMP + 1, control_revision=controls["revision"])
    after = state.snapshot()["camera"]
    assert "semantic_status" not in after
    assert not after["preview_available"]
    assert state.preview(before["seq"]) is None
    assert state.latest_preview().jpeg == b"raw"


def test_fast_preview_is_latest_only_and_fenced_by_camera_controls(monkeypatch):
    monkeypatch.setattr(live.time, "time_ns", lambda: STAMP + 100_000_000)
    state = live.LiveState(load_fusion_config("configs/fusion.yaml"), fast_preview=True)
    assert state.status()["fast_preview"]
    assert state.latest_preview() is None
    state.update_preview(b"one", stamp_ns=STAMP, control_revision=0)
    first = state.latest_preview()
    state.update_preview(b"two", stamp_ns=STAMP + 1, control_revision=0)
    latest = state.latest_preview(after=first.sequence)
    assert (latest.jpeg, latest.sequence) == (b"two", first.sequence + 1)
    assert state.latest_preview(after=latest.sequence) is None
    assert state.latest_preview(after=1000) == latest
    view = state.snapshot()
    assert view["preview"]["stamp_ns"] == str(STAMP + 1)
    assert view["preview"]["seq"] == latest.sequence
    assert view["camera"]["seq"] is None

    state.set_controls(camera=False, lidar=True, ai=False)
    assert state.latest_preview() is None
    state.set_controls(camera=True, lidar=True, ai=False)
    state.update_preview(b"late", stamp_ns=STAMP, control_revision=0)
    assert state.latest_preview() is None
    state.update_preview(b"three", stamp_ns=STAMP, control_revision=2)
    assert state.latest_preview().jpeg == b"three"
    monkeypatch.setattr(live.time, "time_ns", lambda: STAMP + 2_000_000_000)
    assert state.latest_preview() is None
    assert state.snapshot()["preview"]["stale"]
