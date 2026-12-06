"""독립 합성 자세·광선과 렌더링한 ArUco 영상으로 웹 자세 입력을 확인한다."""

from __future__ import annotations

import json
import math

import pytest
import yaml

from yll.dashboard.pose import PoseEstimator, invalidate_pose

_CAMERA_MATRIX = [580, 0, 320, 0, 580, 240, 0, 0, 1]
_STAMP_NS = 10_000_000_000


@pytest.fixture
def cv():
    cv2 = pytest.importorskip("cv2")
    np = pytest.importorskip("numpy")
    if not hasattr(cv2, "aruco"):
        pytest.skip("ArUco를 포함한 OpenCV가 필요합니다.")
    return cv2, np


def _camera() -> dict:
    return {
        "image_width": 640,
        "image_height": 480,
        "camera_matrix": {"rows": 3, "cols": 3, "data": _CAMERA_MATRIX},
        "distortion_model": "plumb_bob",
        "distortion_coefficients": {"rows": 1, "cols": 5, "data": [0] * 5},
    }


def _marker_map(markers: dict, **changes) -> dict:
    return {
        "reference": "TRUE_NORTH", "reference_frame": "test_enu",
        "reference_note": "합성 동·북·상 기준", "camera_optical_frame": "camera_optical_frame",
        "dictionary": "DICT_4X4_50", "max_reprojection_error_px": 2.0,
        "min_reprojection_error_gap_px": 0.05, "min_horizontal_projection": 0.05,
        "max_age_ms": 250, "markers": markers, **changes,
    }


def _body_matrix(np, roll_deg, pitch_deg, yaw_deg):
    rx, ry, rz = np.radians([roll_deg, pitch_deg, yaw_deg])
    sr, sp, sy = np.sin([rx, ry, rz])
    cr, cp, cy = np.cos([rx, ry, rz])
    return np.array([
        [cy * cp, cy * sp * sr - sy * cr, cy * sp * cr + sy * sr],
        [sy * cp, sy * sp * sr + cy * cr, sy * sp * cr - cy * sr],
        [-sp, cp * sr, cp * cr],
    ])


def _observations(cv, angles=(15, -12, 90), planar=False, fisheye=False):
    cv2, np = cv
    body = _body_matrix(np, *angles)
    optical = np.column_stack((-body[:, 1], -body[:, 2], body[:, 0]))
    position = np.array([0.21, -0.17, 0.6])
    k = np.array(_CAMERA_MATRIX, dtype=np.float64).reshape(3, 3)
    markers, corners = {}, []
    for marker_id, left in ((7, -0.5), (1, 0.1)):
        xy = np.array([[left, -0.18], [left + 0.4, -0.18], [left + 0.4, 0.22], [left, 0.22]])
        depth = 1.8 + 0.17 * xy[:, 0] if planar else (1.9 if marker_id == 7 else 1.1)
        xyz = np.column_stack((xy, np.broadcast_to(depth, (4,))))
        world = xyz @ optical.T + position
        markers[marker_id] = world.tolist()
        if fisheye:
            pixels = cv2.fisheye.projectPoints(
                xyz.reshape(-1, 1, 3), np.zeros(3), np.zeros(3), k,
                np.array([[0.02, 0.0, 0.0, 0.0]]),
            )[0]
        else:
            pixels = (xyz @ k.T)[:, :2] / xyz[:, [2]]
        corners.append(pixels.reshape(1, 4, 2))
    return markers, corners, body


def _estimate(estimator, image, **changes):
    return estimator.estimate(image, **{
        "frame_id": "image_00000042", "camera_optical_frame": "camera_optical_frame",
        "stamp_ns": _STAMP_NS, "now_ns": _STAMP_NS + 20_000_000, **changes,
    })


@pytest.mark.parametrize(
    ("angles", "heading", "cardinal"),
    [((15, -12, 90), 0, "N"), ((-18, 9, 0), 90, "E"), ((0, 0, -90), 180, "S"),
     ((0, 0, 180), 270, "W"), ((0, 0, 91), 359, "N")],
)
def test_pose_from_all_visible_surveyed_corners(cv, angles, heading, cardinal):
    cv2, np = cv
    markers, corners, body = _observations(cv, angles)
    estimator = PoseEstimator(_camera(), _marker_map(markers), "camera-hash", "map-hash")
    estimator._detect = lambda _gray: (corners, np.array([[7], [1]]), ())
    result = _estimate(estimator, np.zeros((480, 640, 3), dtype=np.uint8))
    assert result["status"] == "VALID"
    assert result["reason"] is None
    assert result["marker_ids"] == [1, 7]
    assert result["stamp_ns"] == _STAMP_NS
    assert result["completed_at_unix_ns"] > 0
    assert result["calibration_id"] == "camera-hash"
    assert result["marker_map_id"] == "map-hash"
    assert result["reprojection_error_px"] < 1e-4
    rpy = (result["roll_deg"], result["pitch_deg"], result["yaw_deg"])
    for actual, expected in zip(rpy, angles, strict=True):
        assert (actual - expected + 180) % 360 - 180 == pytest.approx(0, abs=1e-4)
    assert (result["heading_deg"] - heading + 180) % 360 - 180 == pytest.approx(0, abs=1e-4)
    assert 0 <= result["heading_deg"] < 360
    assert result["cardinal"] == cardinal
    *quaternion_vector, w = result["quaternion_xyzw"]
    direction = np.array(quaternion_vector)
    angle = 2 * math.atan2(np.linalg.norm(direction), w)
    rotation = cv2.Rodrigues(direction * angle / np.linalg.norm(direction))[0]
    assert rotation == pytest.approx(body, abs=1e-6)


def test_real_detector_with_two_perspective_markers(cv, tmp_path):
    cv2, np = cv
    markers, corners, _ = _observations(cv, planar=True)
    camera_info_path = tmp_path / "camera.yaml"
    map_path = tmp_path / "markers.json"
    camera_info_path.write_text(yaml.safe_dump(_camera()), encoding="utf-8")
    map_path.write_text(json.dumps(_marker_map(markers), ensure_ascii=False), encoding="utf-8")
    estimator = PoseEstimator.from_files(camera_info_path, map_path)
    canvas = np.full((480, 640), 255, dtype=np.uint8)
    dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    make_marker = getattr(cv2.aruco, "generateImageMarker", None) or cv2.aruco.drawMarker
    source = np.float32([[0, 0], [119, 0], [119, 119], [0, 119]])
    for marker_id, points in zip(markers, corners, strict=True):
        patch = make_marker(dictionary, marker_id, 120)
        transform = cv2.getPerspectiveTransform(source, points.reshape(4, 2).astype(np.float32))
        warped = cv2.warpPerspective(patch, transform, (640, 480), borderValue=255)
        canvas = np.minimum(canvas, warped)
    result = _estimate(estimator, cv2.cvtColor(canvas, cv2.COLOR_GRAY2BGR))
    assert result["status"] == "VALID", result
    assert result["marker_ids"] == [1, 7]
    assert result["reprojection_error_px"] < 1.0
    assert result["cardinal"] == "N"
    assert result["roll_deg"] == pytest.approx(15, abs=2.0)
    assert result["pitch_deg"] == pytest.approx(-12, abs=2.0)


def test_fisheye_candidate_scores_in_original_pixels(cv):
    _, np = cv
    markers, corners, _ = _observations(cv, fisheye=True)
    intrinsics = _camera() | {
        "distortion_model": "equidistant",
        "distortion_coefficients": {"rows": 1, "cols": 4, "data": [0.02, 0, 0, 0]},
    }
    estimator = PoseEstimator(intrinsics, _marker_map(markers), "cam", "map")
    estimator._detect = lambda _gray: (corners, np.array([[7], [1]]), ())
    result = _estimate(estimator, np.zeros((480, 640, 3), dtype=np.uint8))
    assert result["status"] == "VALID", result
    assert result["reprojection_error_px"] < 1e-5
    assert result["roll_deg"] == pytest.approx(15, abs=1e-6)


def test_two_planar_candidates_are_ambiguous(cv):
    _, np = cv
    markers, corners, _ = _observations(cv, planar=True)
    estimator = PoseEstimator(
        _camera(), _marker_map(markers, min_reprojection_error_gap_px=100), "cam", "map"
    )
    estimator._detect = lambda _gray: (corners, np.array([[7], [1]]), ())
    result = _estimate(estimator, np.zeros((480, 640, 3), dtype=np.uint8))
    assert result["status"] == "AMBIGUOUS"
    assert result["reason"] == "AMBIGUOUS_POSE"
    assert result["quaternion_xyzw"] is None
    assert result["heading_deg"] is None


@pytest.mark.parametrize(("reference", "angles", "reason"), [
    ("LOCAL", (0, 0, 0), None),
    ("LOCAL", (15, -90, 90), "RPY_SINGULAR"),
    ("TRUE_NORTH", (15, -90, 90), "HEADING_UNDEFINED"),
])
def test_local_and_vertical_never_claim_north(cv, reference, angles, reason):
    _, np = cv
    markers, corners, _ = _observations(cv, angles)
    estimator = PoseEstimator(_camera(), _marker_map(markers, reference=reference), "cam", "map")
    estimator._detect = lambda _gray: (corners, np.array([[7], [1]]), ())
    result = _estimate(estimator, np.zeros((480, 640, 3), dtype=np.uint8))
    assert result["status"] == "VALID"
    assert result["reason"] == reason
    assert result["heading_deg"] is result["cardinal"] is None
    assert result["quaternion_xyzw"] is not None
    assert result["pitch_deg"] == pytest.approx(angles[1], abs=1e-6)
    if reason is not None:
        assert result["roll_deg"] is result["yaw_deg"] is None


def test_bad_frames_and_stale_pose_clear_current_values(cv):
    _, np = cv
    markers, corners, _ = _observations(cv)
    estimator = PoseEstimator(_camera(), _marker_map(markers), "cam", "map")
    image = np.zeros((480, 640, 3), dtype=np.uint8)
    cases = [
        (image, {"now_ns": _STAMP_NS + 251_000_000}, "STALE", "EXPIRED"),
        (image, {"now_ns": _STAMP_NS - 1}, "UNAVAILABLE", "INVALID_STAMP"),
        (image, {"camera_optical_frame": "other_optical_frame"}, "UNAVAILABLE", "FRAME_MISMATCH"),
        (image[:240], {}, "UNAVAILABLE", "IMAGE_SHAPE_MISMATCH"),
        (image, {}, "UNAVAILABLE", "MARKER_NOT_VISIBLE"),
    ]
    for frame, metadata, status, reason in cases:
        result = _estimate(estimator, frame, **metadata)
        assert (result["status"], result["reason"]) == (status, reason)
        assert result["heading_deg"] is result["quaternion_xyzw"] is None
    estimator._detect = lambda _gray: (corners, np.array([[7], [7]]), ())
    assert _estimate(estimator, image)["reason"] == "DUPLICATE_MARKER"
    estimator._detect = lambda _gray: (corners, np.array([[7], [1]]), ())
    original = _estimate(estimator, image)
    stale = invalidate_pose(original, "STALE", "EXPIRED")
    assert original["status"] == "VALID"
    assert original["quaternion_xyzw"] is not None
    assert stale["quaternion_xyzw"] is stale["heading_deg"] is None
    assert stale["stamp_ns"] == original["stamp_ns"]
    corners[0][0, 0] += 50
    assert _estimate(estimator, image)["reason"] == "REPROJECTION_ERROR"


def test_north_requires_provenance_and_camera_requires_intrinsic_matrix(cv):
    markers, _, _ = _observations(cv)
    with pytest.raises(ValueError, match="reference_note"):
        PoseEstimator(_camera(), _marker_map(markers, reference_note=""), "cam", "map")
    with pytest.raises(ValueError, match="초점거리"):
        camera = _camera() | {"camera_matrix": {"rows": 3, "cols": 3, "data": [0] * 9}}
        PoseEstimator(camera, _marker_map(markers), "cam", "map")


def test_marker_map_refuses_duplicate_yaml_keys(cv, tmp_path):
    camera_info = tmp_path / "camera.yaml"
    camera_info.write_text(yaml.safe_dump(_camera()), encoding="utf-8")
    marker_map = tmp_path / "markers.yaml"
    marker_map.write_text("markers:\n  1: []\n  1: []\n", encoding="utf-8")
    with pytest.raises(ValueError, match="중복 키"):
        PoseEstimator.from_files(camera_info, marker_map)
