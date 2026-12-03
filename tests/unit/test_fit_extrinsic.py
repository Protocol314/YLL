from __future__ import annotations

import runpy
from pathlib import Path

import pytest


def test_planar_extrinsic_uses_held_out_points_without_marking_synthetic_validated() -> None:
    cv2 = pytest.importorskip("cv2")
    np = pytest.importorskip("numpy")
    fit_record = runpy.run_path(
        str(Path(__file__).resolve().parents[2] / "tools" / "pi" / "fit_extrinsic.py")
    )["fit_record"]

    matrix = np.array([[480.0, 0.0, 320.0], [0.0, 470.0, 240.0], [0.0, 0.0, 1.0]])
    rvec = np.array([0.55, -0.24, 0.1])
    tvec = np.array([0.04, -0.04, 2.0])
    xyz = np.array(
        [
            [-0.7, -0.4, 0.0],
            [-0.6, 0.5, 0.0],
            [0.5, -0.5, 0.0],
            [0.75, 0.2, 0.0],
            [0.1, -0.4, 0.0],
            [0.15, 0.55, 0.0],
            [-0.5, 0.1, 0.0],
            [0.4, 0.4, 0.0],
            [0.0, 0.32, 0.0],
        ]
    )
    dist = np.array([0.01, -0.03, 0.0005, 0.001, 0.005])
    uv, _ = cv2.projectPoints(xyz, rvec, tvec, matrix, dist)
    rows = [
        {"lidar_xy_m": point[:2].tolist(), "image_uv_px": pixel.tolist()}
        for point, pixel in zip(xyz, uv[:, 0], strict=True)
    ]
    points = {
        "calibration_id": "fixture",
        "source_frame": "laser",
        "target_frame": "camera_optical_frame",
        "is_synthetic": True,
        "fit": rows[:6],
        "held_out": rows[6:],
    }
    camera = {
        "image_width": 640,
        "image_height": 480,
        "distortion_model": "plumb_bob",
        "camera_matrix": {"data": matrix.ravel().tolist()},
        "distortion_coefficients": {"data": dist.tolist()},
    }

    record = fit_record(camera, points, max_held_out_rms_px=0.1)
    transform = np.array(record.T_camera_laser)
    assert np.allclose(transform[:3, :3], cv2.Rodrigues(rvec)[0], atol=1e-6)
    assert np.allclose(transform[:3, 3], tvec, atol=1e-6)
    assert record.extrinsic_heldout_residual_px < 1e-4
    assert not record.is_validated

    points["held_out"] = rows[5:8]
    with pytest.raises(ValueError, match="서로 다른 LiDAR"):
        fit_record(camera, points)
