from __future__ import annotations

import pytest

from yll.exceptions import ContractViolationError
from yll.types import TimeDomain
from yll.vision import frame_from_arrays, model_id_from_weights

NAMES = {0: "person", 56: "chair"}


def _frame(**kw):
    args = dict(
        session_id="S001",
        frame_id="cam_000001",
        stamp_ns=1_000,
        time_domain=TimeDomain.ROS_TIME,
        image_size_px=(1280, 720),
        model_id="yolo26n:test",
        xyxy=[[10.0, 20.0, 110.0, 220.0], [500.0, 300.0, 640.0, 719.5]],
        confidences=[0.9, 0.1],
        class_ids=[0.0, 56.0],  # ultralytics cls는 float 텐서
        class_names=NAMES,
        min_confidence=0.2,
    )
    args.update(kw)
    return frame_from_arrays(**args)


def test_converts_and_filters_by_configured_confidence():
    frame = _frame()
    assert [d.class_name for d in frame.detections] == ["person"]
    assert frame.detections[0].class_id == 0
    assert frame.stamp_ns == 1_000


def test_capture_stamp_kept_separate_from_inference_time():
    frame = _frame(inference_started_ns=5_000, inference_finished_ns=9_000)
    assert frame.stamp_ns == 1_000 and frame.inference_finished_ns == 9_000


def test_letterbox_coordinates_are_rejected_not_clipped():
    with pytest.raises(ContractViolationError, match="letterbox"):
        _frame(xyxy=[[10.0, 20.0, 1300.0, 220.0], [0.0, 0.0, 1.0, 1.0]], min_confidence=0.0)


def test_length_mismatch_is_an_error():
    with pytest.raises(ValueError):
        _frame(confidences=[0.9])


def test_model_id_hashes_weights(tmp_path):
    weights = tmp_path / "w.pt"
    weights.write_bytes(b"not real weights")
    mid = model_id_from_weights(str(weights))
    assert mid.startswith("yolo26n:") and len(mid) == len("yolo26n:") + 16
