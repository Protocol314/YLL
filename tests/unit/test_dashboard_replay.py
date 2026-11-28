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


def test_replay_refuses_tampered_recording(tmp_path) -> None:
    (tmp_path / "audit.json").write_text(
        json.dumps({"scenes_jsonl_sha256": hashlib.sha256(b"original").hexdigest()}),
        encoding="utf-8",
    )
    (tmp_path / "scenes.jsonl").write_bytes(b"tampered")
    with pytest.raises(ValueError, match="SHA-256"):
        ReplayProvider(tmp_path)
