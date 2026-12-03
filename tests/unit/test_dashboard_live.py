from __future__ import annotations

from dataclasses import replace

from yll.config import load_fusion_config
from yll.dashboard import live
from yll.types import LaserScanSample, TimeDomain, VisionDetection, VisionDetectionFrame

STAMP = 1_800_000_000_000_000_000


def _state(monkeypatch):
    monkeypatch.setattr(live.time, "time_ns", lambda: STAMP + 100_000_000)
    return live.LiveState(load_fusion_config("configs/fusion.yaml"), weights_enabled=True)


def test_window_preserves_short_near_return_and_raw_data(monkeypatch):
    state = _state(monkeypatch)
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
    assert scan.ranges_m == (0.8, float("inf"), 2.0)


def test_camera_has_unknown_range_original_time_and_matching_preview(monkeypatch):
    state = _state(monkeypatch)
    assert state.snapshot()["camera"]["detection_status"] == "pending"
    frame = VisionDetectionFrame(
        session_id=state.session_id, frame_id="image-one", camera_optical_frame="camera",
        stamp_ns=STAMP, time_domain=TimeDomain.ROS_TIME, image_size_px=(640, 480),
        model_id="local-yolo", calibration_id=None,
        detections=(VisionDetection(detection_id="box", class_id=0, class_name="box",
                                    confidence=0.8, bbox_xyxy_px=(10, 20, 30, 40)),),
    )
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
