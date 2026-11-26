from __future__ import annotations

import math
from dataclasses import replace

import pytest

from yll.hybrid_adapter import GroundTruthObject, adapt_frame
from yll.lidar import normalize_scan
from yll.mock.clock import TestClock
from yll.mock.sensors import MockLidar, RangeSegment
from yll.mock.session import synthetic_calibration
from yll.types import FusionStatus, VisionDetection, VisionDetectionFrame


def inputs(boxes=((600.0, 350.0, 700.0, 400.0),)):
    calibration = synthetic_calibration()
    clock = TestClock(start_ns=1_000_000_000)
    raw = MockLidar(
        session_id="s",
        seed=1,
        clock=clock,
        segments=(RangeSegment(-0.2, 0.2, 4.0),),
    ).next_scan()
    scan = normalize_scan(raw, span_tolerance_ratio=1.05)
    frame = VisionDetectionFrame(
        session_id="s",
        frame_id="f",
        camera_optical_frame=calibration.target_frame,
        stamp_ns=1_050_000_000,
        time_domain=clock.domain,
        image_size_px=calibration.image_size_px,
        model_id="yolo:test",
        calibration_id=calibration.calibration_id,
        detections=tuple(
            VisionDetection(
                detection_id=f"d{i}",
                class_id=0,
                class_name="obstacle",
                confidence=0.8,
                bbox_xyxy_px=box,
            )
            for i, box in enumerate(boxes)
        ),
    )
    config = dict(
        max_gap_m=0.3,
        min_cluster_size=2,
        max_ray_skew_ms=50.0,
        max_observation_age_ms=200.0,
        now_lidar_ns=1_100_000_000,
        clock_offset_camera_minus_lidar_ns=0,
    )
    return raw, scan, frame, calibration, config


def gt(object_id, box, hazard=True, physical_id=None):
    return GroundTruthObject(object_id, physical_id or object_id, box, hazard)


def test_only_one_to_one_independent_label_and_lidar_survives():
    raw, scan, frame, calibration, config = inputs()
    before = raw.ranges_m
    object_gt = gt("box", frame.detections[0].bbox_xyxy_px, False, "physical-box")
    result = adapt_frame(
        scan,
        frame,
        calibration,
        [object_gt],
        scene_id="scene",
        iou_threshold=0.5,
        association_config=config,
    )
    assert len(result.examples) == 1
    example = result.examples[0]
    assert example.vector.label.is_true_hazard is False
    assert example.physical_object_id == "physical-box"
    assert example.scene_id == "scene"
    assert result.audit["matched_gt_ids"] == ["box"]
    assert result.audit["camera_candidate_statuses"]["d0"] == "ambiguous"
    assert any(c.status is FusionStatus.LIDAR_ONLY for c in result.association.candidates)
    assert raw.ranges_m is before


def test_duplicate_detections_are_unlabeled_and_audited():
    box = (600.0, 350.0, 700.0, 400.0)
    _, scan, frame, calibration, config = inputs((box, box))
    result = adapt_frame(
        scan,
        frame,
        calibration,
        [gt("box", box)],
        scene_id="scene",
        iou_threshold=0.5,
        association_config=config,
    )
    assert result.examples == ()
    assert result.audit["ambiguous_detection_ids"] == ["d0", "d1"]
    assert result.audit["ambiguous_gt_ids"] == ["box"]
    assert not result.audit["gt_missed_ids"]
    assert len([c for c in result.association.candidates if c.camera_detection_id]) == 2


def test_multiple_ground_truths_for_one_detection_is_ambiguous():
    box = (600.0, 350.0, 700.0, 400.0)
    _, scan, frame, calibration, config = inputs((box,))
    result = adapt_frame(
        scan,
        frame,
        calibration,
        [gt("a", box), gt("b", box, False)],
        scene_id="scene",
        iou_threshold=0.5,
        association_config=config,
    )
    assert result.examples == ()
    assert result.audit["ambiguous_detection_ids"] == ["d0"]
    assert result.audit["ambiguous_gt_ids"] == ["a", "b"]


def test_unmatched_prediction_and_missed_object_remain_visible():
    _, scan, frame, calibration, config = inputs()
    miss_box = (50.0, 50.0, 100.0, 100.0)
    result = adapt_frame(
        scan,
        frame,
        calibration,
        [gt("miss", miss_box)],
        scene_id="scene",
        iou_threshold=0.5,
        association_config=config,
    )
    assert result.examples == ()
    assert result.audit["unmatched_detection_ids"] == ["d0"]
    assert result.audit["gt_missed_ids"] == ["miss"]
    assert any(c.camera_detection_id == "d0" for c in result.association.candidates)
    empty = replace(frame, detections=())
    result = adapt_frame(
        scan,
        empty,
        calibration,
        [gt("miss", miss_box)],
        scene_id="scene",
        iou_threshold=0.5,
        association_config=config,
    )
    assert result.audit["gt_missed_ids"] == ["miss"]
    assert any(c.status is FusionStatus.LIDAR_ONLY for c in result.association.candidates)


def test_missing_transform_degrades_without_removing_lidar_and_masks_features():
    _, scan, frame, calibration, config = inputs()
    config["tf_available"] = False
    result = adapt_frame(
        scan,
        frame,
        calibration,
        [gt("target", frame.detections[0].bbox_xyxy_px)],
        scene_id="scene",
        iou_threshold=0.5,
        association_config=config,
    )
    assert result.audit["camera_candidate_statuses"]["d0"] == "stale"
    assert result.examples[0].vector.features["projected_hit_count"] is None
    assert result.examples[0].vector.masks["projected_hit_count"] is False
    assert any(c.status is FusionStatus.LIDAR_ONLY for c in result.association.candidates)


def test_invalid_gt_and_threshold_rejected():
    _, scan, frame, calibration, config = inputs()
    box = frame.detections[0].bbox_xyxy_px
    with pytest.raises(ValueError, match="threshold"):
        adapt_frame(
            scan,
            frame,
            calibration,
            [gt("a", box)],
            scene_id="scene",
            iou_threshold=math.nan,
            association_config=config,
        )
    with pytest.raises(ValueError, match="unique"):
        adapt_frame(
            scan,
            frame,
            calibration,
            [gt("a", box), gt("a", box)],
            scene_id="scene",
            iou_threshold=0.5,
            association_config=config,
        )
    with pytest.raises(ValueError, match="inside"):
        adapt_frame(
            scan,
            frame,
            calibration,
            [gt("a", (-1, 0, 1, 1))],
            scene_id="scene",
            iou_threshold=0.5,
            association_config=config,
        )
