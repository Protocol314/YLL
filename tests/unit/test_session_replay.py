from __future__ import annotations

import dataclasses
import json
from pathlib import Path

import pytest

from yll.capture import ReplayAdapter, ScanEvent, SessionWriter, VisionEvent
from yll.capture.replay import main as replay_main
from yll.capture.replay import replay_log
from yll.config import load_fusion_config
from yll.exceptions import SchemaValidationError, TimeDomainError
from yll.io import read_json, write_jsonl
from yll.lidar import ranges_sha256
from yll.mock import MockLidar, RangeSegment, TestClock
from yll.mock.session import synthetic_calibration, write_mock_session
from yll.types import CalibrationRecord, LaserScanSample, SessionSource, TimeDomain

ROOT = Path(__file__).resolve().parents[2]
CFG = load_fusion_config(ROOT / "configs" / "fusion.yaml")


def _vision(log):
    return [e for e in log if e["event"] == "vision"]


def _scans(log):
    return [e for e in log if e["event"] == "scan"]


def test_record_then_replay_preserves_raw_scans_exactly(tmp_path):
    clock = TestClock(start_ns=1_000)
    lidar = MockLidar(
        session_id="S",
        seed=3,
        clock=clock,
        segments=(RangeSegment(-0.6, 0.6, 4.0),),
        noise_std_m=0.01,
        dropout_prob=0.1,
    )
    originals = []
    with SessionWriter(
        tmp_path / "s",
        session_id="S",
        source=SessionSource.MOCK,
        time_domain=clock.domain,
        clock_offset_camera_minus_lidar_ns=0,
        static_scene_only=False,
    ) as writer:
        for _ in range(3):
            originals.append(lidar.next_scan())
            writer.write_scan(originals[-1])
            clock.advance_ms(100)
    replayed = [e.sample for e in ReplayAdapter(tmp_path / "s").scans()]
    assert [repr(s) for s in replayed] == [repr(s) for s in originals]  # NaN 포함 비교
    assert [ranges_sha256(s.ranges_m) for s in replayed] == [
        ranges_sha256(s.ranges_m) for s in originals
    ]


def test_mock_session_manifest_and_calibration(tmp_path):
    m = write_mock_session(tmp_path / "s")
    assert m.scan_count == 20 and m.vision_frame_count == 60
    assert m.stamp_reversals == 0 and m.calibration_id == "calib_synthetic_v1"
    fixture = read_json(
        ROOT / "fixtures/synthetic/valid/CalibrationRecord__synthetic.json", CalibrationRecord
    )
    assert synthetic_calibration() == fixture


def test_replay_twice_gives_byte_identical_logs(tmp_path):
    write_mock_session(tmp_path / "s", seed=7)
    a, b = tmp_path / "a.jsonl", tmp_path / "b.jsonl"
    write_jsonl(a, replay_log(tmp_path / "s", CFG))
    write_jsonl(b, replay_log(tmp_path / "s", CFG))
    assert a.read_bytes() == b.read_bytes()


def test_events_follow_arrival_time_not_processing_order(tmp_path):
    write_mock_session(tmp_path / "s", inference_latency_ms=20.0)
    arrivals = [e.arrival_ns for e in ReplayAdapter(tmp_path / "s").events()]
    assert arrivals == sorted(arrivals)
    first_vision = next(
        e for e in ReplayAdapter(tmp_path / "s").events() if isinstance(e, VisionEvent)
    )
    assert first_vision.arrival_ns == first_vision.frame.inference_finished_ns  # 추론 완료 시각
    first_scan = next(e for e in ReplayAdapter(tmp_path / "s").events() if isinstance(e, ScanEvent))
    assert first_scan.arrival_ns > first_scan.sample.stamp_first_ray_ns  # 끝 광선 이후 도착


def test_nominal_session_pairs_are_usable(tmp_path):
    write_mock_session(tmp_path / "s")
    log = replay_log(tmp_path / "s", CFG)
    summary = log[-1]
    assert summary["event"] == "summary" and summary["source"] == "mock"
    assert summary["lidar_scan_hz_median"] == pytest.approx(10.0)
    assert summary["camera_fps_median"] == pytest.approx(30.0, rel=1e-3)
    # 첫 스캔이 도착하기 전 프레임만 짝이 없다
    # 추론이 끝나도 촬영 시각을 덮는 스캔이 올 때까지 기다리므로 모든 프레임이 짝지어진다
    assert summary["usable_pairs"] == 60 and summary["unusable_pairs"] == 0
    assert all(v["pair"]["pair_skew_ms"] == 0.0 for v in _vision(log))
    assert all(v["decision_ns"] >= v["arrival_ns"] for v in _vision(log))
    assert summary["invalid_rays"]["NO_RETURN"] > 0  # 벽 밖은 반사 없음(inf), 0 m 아님


def test_camera_dropout_marks_scans_camera_stale(tmp_path):  # F01
    write_mock_session(tmp_path / "s", camera_dropout_ms=(500, 1500))
    log = replay_log(tmp_path / "s", CFG)
    late = [s for s in _scans(log) if 1_000_000_000 + 900_000_000 < s["arrival_ns"] < 2_400_000_000]
    assert late and all(s["camera_stale"] for s in late)
    assert len(_scans(log)) == 20  # LiDAR 관측은 그대로 유지


def test_lidar_dropout_makes_frames_unusable(tmp_path):  # F02
    write_mock_session(tmp_path / "s", lidar_dropout_ms=(500, 1500))
    log = replay_log(tmp_path / "s", CFG)
    in_gap = [v for v in _vision(log) if 1_800_000_000 < v["stamp_ns"] < 2_400_000_000]
    assert in_gap and not any(v["pair"]["usable_for_fusion"] for v in in_gap)
    assert all("EXPIRED" in v["pair"]["reason_codes"] for v in in_gap)
    assert len(_vision(log)) == 60  # 카메라 관측은 버리지 않는다


def test_late_inference_results_expire(tmp_path):  # F03
    write_mock_session(tmp_path / "s", inference_latency_ms=300.0)
    log = replay_log(tmp_path / "s", CFG)
    assert all("EXPIRED" in v["pair"]["reason_codes"] for v in _vision(log))
    assert log[-1]["usable_pairs"] == 0


def test_missing_calibration_means_no_transform(tmp_path):  # F04
    write_mock_session(tmp_path / "s", with_calibration=False)
    log = replay_log(tmp_path / "s", CFG)
    assert all("TF_UNAVAILABLE" in v["pair"]["reason_codes"] for v in _vision(log))


def test_tampered_raw_file_is_rejected(tmp_path):
    write_mock_session(tmp_path / "s")
    raw = tmp_path / "s" / "scans.f32"
    data = bytearray(raw.read_bytes())
    data[100] ^= 0xFF
    raw.write_bytes(bytes(data))
    with pytest.raises(SchemaValidationError, match="SHA256"):
        ReplayAdapter(tmp_path / "s")


def test_sessions_are_never_overwritten(tmp_path):
    write_mock_session(tmp_path / "s")
    with pytest.raises(FileExistsError):
        write_mock_session(tmp_path / "s")


def test_non_float32_ranges_are_refused(tmp_path):
    sample = LaserScanSample(
        session_id="S",
        scan_id="scan_0",
        frame_id="laser",
        stamp_first_ray_ns=0,
        time_domain=TimeDomain.SIM_TIME,
        angle_min_rad=0.0,
        angle_increment_rad=0.1,
        time_increment_s=0.0,
        scan_time_s=0.1,
        range_min_m=0.05,
        range_max_m=12.0,
        ranges_m=(1.1,),  # float64 값, float32로 정확히 표현 불가
    )
    with SessionWriter(
        tmp_path / "s",
        session_id="S",
        source=SessionSource.MOCK,
        time_domain=TimeDomain.SIM_TIME,
        clock_offset_camera_minus_lidar_ns=0,
        static_scene_only=False,
    ) as writer:
        with pytest.raises(SchemaValidationError, match="float32"):
            writer.write_scan(sample)


def test_time_reversal_is_recorded_then_refused_on_replay(tmp_path):
    write_mock_session(tmp_path / "src")
    frames = [e.frame for e in ReplayAdapter(tmp_path / "src").vision()][:3]
    frames[2] = dataclasses.replace(
        frames[2],
        stamp_ns=frames[0].stamp_ns - 1,
        inference_started_ns=None,
        inference_finished_ns=None,
    )
    with SessionWriter(
        tmp_path / "s",
        session_id=frames[0].session_id,
        source=SessionSource.MOCK,
        time_domain=TimeDomain.SIM_TIME,
        clock_offset_camera_minus_lidar_ns=0,
        static_scene_only=False,
    ) as writer:
        for f in frames:
            writer.write_vision(f)
        manifest = writer.close()
    assert manifest.stamp_reversals == 1  # 원본은 그대로 기록
    with pytest.raises(TimeDomainError, match="backwards"):
        list(ReplayAdapter(tmp_path / "s").events())


def test_replay_cli_writes_log_and_refuses_overwrite(tmp_path, capsys):
    write_mock_session(tmp_path / "s")
    out = tmp_path / "log.jsonl"
    args = [
        "--session",
        str(tmp_path / "s"),
        "--config",
        str(ROOT / "configs/fusion.yaml"),
        "--out",
        str(out),
    ]
    assert replay_main(args) == 0
    assert json.loads(out.read_text(encoding="utf-8").splitlines()[-1])["event"] == "summary"
    with pytest.raises(FileExistsError):
        replay_main(args)
