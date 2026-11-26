from __future__ import annotations

import math
from dataclasses import replace

import pytest

from yll.geometry import project_scan
from yll.lidar import normalize_scan
from yll.types import CalibrationRecord, DistortionModel, LaserScanSample, TimeDomain


def calibration(**changes):
    base = CalibrationRecord(
        calibration_id="synthetic-1", created_utc="2026-01-01T00:00:00Z",
        source_frame="laser", target_frame="camera", image_size_px=(640, 480),
        camera_matrix=((100.0, 0.0, 320.0), (0.0, 100.0, 240.0), (0.0, 0.0, 1.0)),
        distortion_model=DistortionModel.PLUMB_BOB, distortion_coeffs=(0.0,) * 5,
        images_rectified=False,
        T_camera_laser=((1.0, 0.0, 0.0, 0.0), (0.0, 1.0, 0.0, 0.0),
                        (0.0, 0.0, 1.0, 1.0), (0.0, 0.0, 0.0, 1.0)),
        intrinsic_rms_px=None, extrinsic_heldout_residual_px=None, sample_count=None,
        is_synthetic=True, is_validated=False,
    )
    return replace(base, **changes)


def scan(ranges=(1.0,), *, angle=0.0, increment=math.pi / 2, timing=0.001):
    raw = LaserScanSample(
        session_id="s", scan_id="scan", frame_id="laser", stamp_first_ray_ns=1_000_000,
        time_domain=TimeDomain.SIM_TIME, angle_min_rad=angle, angle_increment_rad=increment,
        time_increment_s=timing, scan_time_s=0.1, range_min_m=0.1, range_max_m=10.0,
        ranges_m=ranges,
    )
    return normalize_scan(raw, span_tolerance_ratio=1.05)


def project(s, c):
    return project_scan(s, c, camera_frame="camera", image_size_px=(640, 480))


def test_golden_projection_preserves_ray_index_and_capture_timestamp():
    rays = project(scan((1.0, math.nan, 2.0)), calibration())
    assert [ray.ray_index for ray in rays] == [0, 2]
    assert rays[0].pixel_xy == pytest.approx((420.0, 240.0))
    assert rays[1].pixel_xy == pytest.approx((120.0, 240.0))
    assert rays[1].stamp_ns == 3_000_000
    assert rays[1].calibration_id == "synthetic-1"


def test_behind_camera_off_image_and_missing_timing():
    assert project(scan(), calibration(T_camera_laser=(
        (1.0, 0.0, 0.0, 0.0), (0.0, 1.0, 0.0, 0.0),
        (0.0, 0.0, 1.0, -1.0), (0.0, 0.0, 0.0, 1.0)))) == ()
    assert project(scan((4.0,)), calibration()) == ()
    assert project(scan(timing=0.0), calibration())[0].stamp_ns is None


def test_near_zero_depth_does_not_crash_scan():
    c = calibration(T_camera_laser=(
        (1.0, 0.0, 0.0, 0.0), (0.0, 1.0, 0.0, 0.0),
        (0.0, 0.0, 1.0, 1e-100), (0.0, 0.0, 0.0, 1.0)))
    assert project(scan(), c) == ()


def test_distortion_applied_only_to_unrectified_image():
    c = calibration(distortion_coeffs=(0.1, 0.0, 0.0, 0.0, 0.0))
    assert project(scan(), c)[0].pixel_xy == pytest.approx((430.0, 240.0))
    assert project(scan(), replace(c, images_rectified=True))[0].pixel_xy == pytest.approx(
        (420.0, 240.0)
    )


def test_rational_and_fisheye_independent_golden_values():
    # 정규화 점 (1, 0). rational 반지름 비율은 (1 + .1)/(1 + .2).
    rational = calibration(
        distortion_model=DistortionModel.RATIONAL_POLYNOMIAL,
        distortion_coeffs=(0.1, 0.0, 0.0, 0.0, 0.0, 0.2, 0.0, 0.0),
    )
    assert project(scan(), rational)[0].pixel_xy == pytest.approx((320 + 100 * 1.1 / 1.2, 240))
    # 무계수 등거리 카메라는 r=1에서 theta=atan(1)=π/4.
    fisheye = calibration(
        distortion_model=DistortionModel.EQUIDISTANT, distortion_coeffs=(0.0,) * 4
    )
    assert project(scan(), fisheye)[0].pixel_xy == pytest.approx((320 + 25 * math.pi, 240))


def test_frame_and_image_size_mismatch_rejected():
    with pytest.raises(ValueError, match="frame"):
        project_scan(scan(), calibration(), camera_frame="wrong", image_size_px=(640, 480))
    with pytest.raises(ValueError, match="size"):
        project_scan(scan(), calibration(), camera_frame="camera", image_size_px=(320, 240))


def test_pitch_changes_projection():
    # laser z-axis 회전이 아니라 y축 pitch; 유효한 강체 회전이다.
    angle = math.pi / 6
    c, s = math.cos(angle), math.sin(angle)
    pitched = calibration(T_camera_laser=(
        (c, 0.0, s, 0.0), (0.0, 1.0, 0.0, 0.0),
        (-s, 0.0, c, 1.0), (0.0, 0.0, 0.0, 1.0)))
    assert project(scan(), pitched)[0].pixel_xy[0] > project(scan(), calibration())[0].pixel_xy[0]
