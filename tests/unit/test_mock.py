from __future__ import annotations

import math

from yll.mock import MockCamera, MockLidar, MockVision, RangeSegment, ScriptedDetection, TestClock

# F06 장면: 4 m 벽만 레이저 평면에 걸린다. 1 m 앞 낮은 박스는 평면 아래라 반사가 없다.
WALL = (RangeSegment(-0.6, 0.6, 4.0),)
LOW_BOX = (ScriptedDetection(0, "box", (600.0, 420.0, 700.0, 520.0), 0.8),)


def _lidar(seed: int, **kw) -> MockLidar:
    return MockLidar(session_id="S", seed=seed, clock=TestClock(), segments=WALL, **kw)


def _camera(seed: int, **kw) -> MockCamera:
    return MockCamera(session_id="S", seed=seed, clock=TestClock(), scripted=LOW_BOX, **kw)


def test_same_seed_same_output():
    a = [_lidar(7, noise_std_m=0.01, dropout_prob=0.05).next_scan() for _ in range(1)]
    b = [_lidar(7, noise_std_m=0.01, dropout_prob=0.05).next_scan() for _ in range(1)]
    # NaN != NaN 이므로 repr로 비교
    assert repr(a) == repr(b)
    cam_a = _camera(3, bbox_jitter_px=2.0, confidence_jitter=0.05, miss_prob=0.2)
    cam_b = _camera(3, bbox_jitter_px=2.0, confidence_jitter=0.05, miss_prob=0.2)
    assert [cam_a.next_frame() for _ in range(5)] == [cam_b.next_frame() for _ in range(5)]


def test_different_seed_differs():
    assert repr(_lidar(1, noise_std_m=0.01).next_scan()) != repr(
        _lidar(2, noise_std_m=0.01).next_scan()
    )


def test_mock_lidar_sees_only_the_laser_plane():
    scan = _lidar(0).next_scan()
    assert scan.ray_count == 500  # C1 전형 사양을 흉내 낸 합성값
    forward = scan.ranges_m[250]  # angle_min=-π, i=250 → θ≈0
    assert forward == 4.0  # 박스 거리(1 m)가 아니라 벽 거리
    assert math.isinf(scan.ranges_m[0])  # 반사 없음은 0 m가 아니라 inf
    assert scan.to_ref("mock:scan_000000").has_per_ray_timing


def test_mock_camera_stamps_capture_not_completion():
    clock = TestClock(start_ns=1_000_000)
    cam = MockCamera(
        session_id="S", seed=0, clock=clock, scripted=LOW_BOX, inference_latency_ns=30_000_000
    )
    frame = cam.next_frame()
    assert frame.stamp_ns == 1_000_000
    assert frame.inference_finished_ns == 31_000_000
    assert frame.detections[0].class_name == "box"
    assert MockVision is MockCamera


def test_mock_camera_dropout_is_deterministic():
    cam = _camera(5, miss_prob=1.0)
    assert cam.next_frame().detections == ()
