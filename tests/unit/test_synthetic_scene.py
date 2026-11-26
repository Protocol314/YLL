from dataclasses import replace

import pytest

from yll.geometry import project_scan
from yll.lidar import normalize_scan
from yll.synthetic_scene import SyntheticSceneSpec, render_scene
from yll.types import TimeDomain

np = pytest.importorskip("numpy")
pytest.importorskip("PIL")


def spec(**changes):
    base = SyntheticSceneSpec(
        session_id="session-1",
        scene_id="scene-1",
        object_id="object-1",
        physical_object_id="physical-1",
        stamp_ns=1_000_000_000,
        lidar_height_m=0.25,
        camera_height_m=0.35,
        object_near_x_m=2.0,
        object_center_y_m=0.0,
        object_width_m=0.5,
        object_depth_m=0.4,
        object_min_z_m=0.0,
        object_max_z_m=0.4,
        wall_x_m=4.0,
        robot_min_z_m=0.0,
        robot_max_z_m=0.5,
        robot_max_x_m=3.5,
        robot_half_width_m=0.3,
        ray_count=500,
        scan_time_s=0.1,
        range_min_m=0.05,
        range_max_m=12.0,
        seed=42,
        image_width_px=640,
        image_height_px=480,
        focal_x_px=300.0,
        focal_y_px=300.0,
        object_rgb=(150, 90, 45),
        wall_rgb=(200, 215, 220),
        floor_rgb=(118, 123, 120),
        range_noise_std_m=0.0,
        dropout_probability=0.0,
    )
    return replace(base, **changes)


def test_intersecting_object_is_in_image_and_lidar_returns_front_face():
    scene = render_scene(spec())
    assert scene.image_rgb.shape == (480, 640, 3)
    assert scene.scan.ranges_m[250] == pytest.approx(2.0)
    assert scene.scan.stamp_first_ray_ns == 1_000_000_000
    assert scene.camera_stamp_ns == 1_050_000_000
    assert scene.scan.time_domain is TimeDomain.SIM_TIME
    assert scene.calibration.is_synthetic and not scene.calibration.is_validated
    assert scene.truth.is_true_hazard
    assert scene.truth.bbox_xyxy_px == pytest.approx((282.5, 232.5, 357.5, 292.5))
    normalized = normalize_scan(scene.scan, span_tolerance_ratio=1.05)
    rays = project_scan(
        normalized, scene.calibration, camera_frame="camera_optical_frame", image_size_px=(640, 480)
    )
    center = next(ray for ray in rays if ray.ray_index == 250)
    assert center.stamp_ns == scene.camera_stamp_ns
    assert center.pixel_xy == pytest.approx((320.0, 255.0))
    x1, y1, x2, y2 = scene.truth.bbox_xyxy_px
    assert x1 <= center.pixel_xy[0] < x2 and y1 <= center.pixel_xy[1] < y2


def test_below_plane_and_overhang_keep_independent_hazard_and_wall_returns():
    low = render_scene(spec(object_max_z_m=0.15))
    clear = render_scene(spec(object_min_z_m=0.8, object_max_z_m=1.0))
    assert low.scan.ranges_m[250] == pytest.approx(4.0)
    assert clear.scan.ranges_m[250] == pytest.approx(4.0)
    assert low.truth.is_true_hazard is True
    assert clear.truth.is_true_hazard is False


def test_lateral_position_and_range_gate_control_collision_ground_truth():
    assert not render_scene(spec(object_center_y_m=0.8)).truth.is_true_hazard
    assert render_scene(spec(object_center_y_m=0.35)).truth.is_true_hazard
    normal = render_scene(spec())
    shortened = render_scene(spec(robot_max_x_m=1.5))
    assert normal.truth.is_true_hazard and not shortened.truth.is_true_hazard
    # Changing only the ground-truth collision envelope never changes sensor pixels or rays.
    assert np.array_equal(normal.image_rgb, shortened.image_rgb)
    assert normal.scan.ranges_m == shortened.scan.ranges_m


def test_seed_reproducible_and_capture_and_calibration_preserved():
    settings = spec(range_noise_std_m=0.02, dropout_probability=0.1)
    a, b = render_scene(settings), render_scene(settings)
    assert np.array_equal(a.image_rgb, b.image_rgb)
    assert np.array_equal(a.scan.ranges_m, b.scan.ranges_m, equal_nan=True)
    assert a.calibration == b.calibration
    different_geometry = render_scene(replace(settings, camera_height_m=0.4))
    assert a.calibration.calibration_id != different_geometry.calibration.calibration_id


def test_invalid_nonvisible_or_impossible_scenes_are_rejected():
    with pytest.raises(ValueError, match="strictly in front of wall"):
        render_scene(spec(object_near_x_m=3.9))
    with pytest.raises(ValueError, match="outside"):
        render_scene(spec(object_center_y_m=20.0))
    with pytest.raises(ValueError, match="ray_count"):
        render_scene(spec(ray_count=501))


@pytest.mark.parametrize(
    "texture", ["vertical_stripes", "horizontal_stripes", "checker", "speckle"]
)
def test_textures_are_reproducible_and_change_only_front_face_pixels(texture):
    plain = render_scene(spec())
    textured = render_scene(spec(object_texture=texture, texture_spacing_px=12))
    repeated = render_scene(spec(object_texture=texture, texture_spacing_px=12))
    assert np.array_equal(textured.image_rgb, repeated.image_rgb)
    assert not np.array_equal(plain.image_rgb, textured.image_rgb)
    assert plain.scan.ranges_m == textured.scan.ranges_m
    assert plain.truth == textured.truth
    assert plain.calibration == textured.calibration
    changed = np.any(plain.image_rgb != textured.image_rgb, axis=2)
    yy, xx = np.where(changed)
    x1, y1, x2, y2 = plain.truth.bbox_xyxy_px
    assert xx.min() >= int(x1) - 1 and xx.max() <= int(x2) + 1
    assert yy.min() >= int(y1) - 1 and yy.max() <= int(y2) + 1


@pytest.mark.parametrize("background", ["wall_lines", "floor_tiles"])
def test_background_and_illumination_do_not_modify_lidar_or_ground_truth(background):
    base = render_scene(spec(range_noise_std_m=0.01, dropout_probability=0.1))
    changed = render_scene(
        spec(
            background_pattern=background,
            illumination=0.7,
            range_noise_std_m=0.01,
            dropout_probability=0.1,
        )
    )
    assert not np.array_equal(base.image_rgb, changed.image_rgb)
    assert np.array_equal(base.scan.ranges_m, changed.scan.ranges_m, equal_nan=True)
    assert base.truth == changed.truth
    assert base.calibration == changed.calibration


def test_speckle_seed_changes_visual_pattern_without_changing_noiseless_physics():
    first = render_scene(spec(object_texture="speckle", seed=42))
    second = render_scene(spec(object_texture="speckle", seed=43))
    repeat = render_scene(spec(object_texture="speckle", seed=42))
    assert not np.array_equal(first.image_rgb, second.image_rgb)
    assert np.array_equal(first.image_rgb, repeat.image_rgb)
    assert first.scan.ranges_m == second.scan.ranges_m
    assert first.truth == second.truth


@pytest.mark.parametrize(
    "changes, message",
    [
        ({"object_texture": "unknown"}, "object_texture"),
        ({"background_pattern": "unknown"}, "background_pattern"),
        ({"texture_spacing_px": 0}, "texture_spacing_px"),
        ({"pattern_spacing_px": 1}, "pattern_spacing_px"),
        ({"texture_contrast": float("nan")}, "texture_contrast"),
        ({"pattern_contrast": 1.1}, "pattern_contrast"),
        ({"illumination": 0.0}, "illumination"),
    ],
)
def test_visual_options_are_validated(changes, message):
    with pytest.raises(ValueError, match=message):
        render_scene(spec(**changes))
