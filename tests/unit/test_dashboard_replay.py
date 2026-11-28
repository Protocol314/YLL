"""합성 재생의 데이터 출처·원본 보존 및 결측 표현을 검증한다."""

import base64
import hashlib
import json

import pytest

from yll.dashboard.replay import ReplayProvider


def test_replay_preserves_recorded_camera_and_scan_contract() -> None:
    provider = ReplayProvider()
    frame = provider.snapshot(0)

    assert provider.session()["frame_count"] == 72
    assert frame["source_label"].startswith("합성")
    assert frame["camera"]["model_id"] == "yolo26n:304d4f3a824702a3"
    assert frame["camera"]["image_data_uri"].startswith("data:image/png;base64,")
    png = base64.b64decode(frame["camera"]["image_data_uri"].split(",", 1)[1])
    assert png.startswith(b"\x89PNG\r\n\x1a\n")
    assert frame["timestamps"] == {
        "camera_capture_ns": "1050000000",
        "scan_first_ray_ns": "1000000000",
        "scan_end_ns": "1099800000",
        "time_domain": "SIM_TIME",
    }
    assert not frame["calibration_validated"]
    assert frame["lidar"]["rays"][0]["stamp_ns"] == "1000000000"
    assert frame["lidar"]["rays"][1]["stamp_ns"] == "1000200000"
    assert frame["lidar"]["valid_count"] + frame["lidar"]["invalid_count"] == 500
    assert all(
        ray["range_m"] is None for ray in frame["lidar"]["rays"] if not ray["valid"]
    )
    camera_only = [o for o in frame["fusion"]["objects"] if o["status"] == "camera_only"]
    assert camera_only
    assert camera_only[0]["camera_detection_id"] == frame["camera"]["detections"][0]["detection_id"]
    assert camera_only[0]["range_source"] == "UNKNOWN"
    assert camera_only[0]["measured_range_m"] is None
    assert camera_only[0]["estimated_range_m"] is None
    assert camera_only[0]["decision"] == "WARNING"
    # RFC-compliant JSON has neither NaN nor Infinity.
    json.dumps(frame, allow_nan=False)


def test_replay_is_deterministic_and_cannot_mutate_recorded_data() -> None:
    provider = ReplayProvider()
    first = provider.snapshot(0)
    expected = provider.snapshot(0)
    assert first == expected
    first["camera"]["detections"].clear()
    first["fusion"]["objects"].clear()
    first["risk_sectors"]["sectors"].clear()
    first["risk_sectors"]["unlocated_warning_ids"].clear()
    assert provider.snapshot(0) == expected
    with pytest.raises(IndexError):
        provider.snapshot(-1)
    with pytest.raises(IndexError):
        provider.snapshot(provider.session()["frame_count"])
    with pytest.raises(ValueError):
        provider.snapshot(True)


def test_archived_scenes_preserve_coverage_and_unlocated_warnings() -> None:
    """v2 기록 전체에서 경고 누락, 가짜 방향 및 가짜 반사 거리를 검출한다."""
    provider = ReplayProvider()
    unlocated_warnings = 0
    positioned_unknowns = 0
    for index in range(provider.session()["frame_count"]):
        frame = provider.snapshot(index)
        risk = frame["risk_sectors"]
        sectors = risk["sectors"]
        assert risk["frame_id"] == frame["lidar"]["frame_id"]
        assert sum(s["valid_ray_count"] for s in sectors) == frame["lidar"]["valid_count"]
        assert any(s["state"] == "OBSERVED" for s in sectors)
        assert not any(s["state"] == "WARNING" for s in sectors)
        for sector in sectors:
            if sector["valid_ray_count"] == 0:
                assert sector["state"] == "OBSERVATION_UNKNOWN"
                assert sector["min_observed_range_m"] is None

        expected_warnings = [
            obj["object_id"] for obj in frame["fusion"]["objects"] if obj["decision"] == "WARNING"
        ]
        assert risk["unlocated_warning_ids"] == expected_warnings
        unlocated_warnings += len(expected_warnings)
        positioned_unknowns += sum(len(s["unknown_ids"]) for s in sectors)
    assert unlocated_warnings == 60
    assert positioned_unknowns == 1643


def test_selectable_fixture_shows_near_warning_and_unobserved_rear_sector() -> None:
    provider = ReplayProvider()
    session = provider.session()
    assert session["frame_count"] == 72
    assert session["verification_scene"]["id"] == "near-obstacle-08m"
    frame = provider.verification_snapshot()
    assert frame["scene_id"] == session["verification_scene"]["id"]
    assert frame["data_kind"] == "synthetic_verification"
    assert frame["camera"]["model_id"] is None
    assert frame["camera"]["detections"] == []
    assert frame["timestamps"]["time_domain"] == "SIM_TIME"

    sectors = {s["start_deg"]: s for s in frame["risk_sectors"]["sectors"]}
    front = sectors[0]
    assert front["end_deg"] == 15
    assert front["state"] == "WARNING"
    assert front["min_observed_range_m"] == pytest.approx(0.8)
    warnings = {obj["object_id"]: obj for obj in frame["fusion"]["objects"]}
    assert front["warning_ids"]
    for object_id in front["warning_ids"]:
        assert warnings[object_id]["decision"] == "WARNING"
        assert warnings[object_id]["range_source"] == "LIDAR_MEASURED"
        assert warnings[object_id]["measured_range_m"] == pytest.approx(0.8)

    rear = sectors[-180]
    assert rear["state"] == "OBSERVATION_UNKNOWN"
    assert rear["valid_ray_count"] == 0
    assert rear["min_observed_range_m"] is None
    assert rear["warning_ids"] == []
    assert frame["risk_sectors"]["unlocated_warning_ids"] == []
    assert provider.verification_snapshot() == frame


def test_low_obstacle_retains_camera_warning_without_lidar_match() -> None:
    provider = ReplayProvider()
    scene_id = "below-plane-obstacle"
    assert scene_id in {item["id"] for item in provider.session()["verification_scenes"]}
    frame = provider.verification_snapshot(scene_id)
    assert frame["scene_id"] == scene_id
    assert frame["data_kind"] == "synthetic_verification"
    assert frame["camera"]["model_id"] is None
    assert frame["camera"]["detection_source"] == "synthetic_fixture"
    detection, = frame["camera"]["detections"]
    candidate, = [
        item for item in frame["fusion"]["candidates"] if item["camera_detection_id"] is not None
    ]
    assert candidate["status"] == "camera_only"
    assert candidate["lidar_cluster_ids"] == []
    assert candidate["camera_detection_id"] == detection["detection_id"]
    warning, = [item for item in frame["fusion"]["objects"] if item["decision"] == "WARNING"]
    assert warning["status"] == "camera_only"
    assert warning["camera_detection_id"] == detection["detection_id"]
    assert warning["range_source"] == "UNKNOWN"
    assert warning["measured_range_m"] is None
    assert warning["estimated_range_m"] is None
    assert warning["bearing_laser_rad"] is None

    # LiDAR의 수평 정면 광선은 낮은 상자 위를 지나 배경 벽에 도달한다.
    front_ray = min(frame["lidar"]["rays"], key=lambda ray: abs(ray["angle_rad"]))
    assert front_ray["range_m"] == pytest.approx(4.0)
    assert any(
        item["status"] == "lidar_only" and item["measured_range_m"] >= 4.0
        for item in frame["fusion"]["objects"]
    )
    risk = frame["risk_sectors"]
    assert risk["unlocated_warning_ids"] == [warning["object_id"]]
    assert not any(sector["warning_ids"] for sector in risk["sectors"])
    with pytest.raises(KeyError):
        provider.verification_snapshot("unknown")


def test_replay_refuses_tampered_recording(tmp_path) -> None:
    (tmp_path / "audit.json").write_text(
        json.dumps({"scenes_jsonl_sha256": hashlib.sha256(b"original").hexdigest()}),
        encoding="utf-8",
    )
    (tmp_path / "scenes.jsonl").write_bytes(b"tampered")
    with pytest.raises(ValueError, match="SHA-256"):
        ReplayProvider(tmp_path)
