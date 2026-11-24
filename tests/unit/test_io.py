from __future__ import annotations

import json
from pathlib import Path

import pytest

from yll import io
from yll.exceptions import SchemaValidationError
from yll.types import FusedObject, VisionDetectionFrame

VALID = Path(__file__).resolve().parents[2] / "fixtures" / "synthetic" / "valid"


def _objects() -> list[FusedObject]:
    return [
        io.read_json(VALID / name, FusedObject)
        for name in (
            "FusedObject__docs10_camera_only.json",
            "FusedObject__lidar_only.json",
            "FusedObject__confirmed_fused.json",
        )
    ]


def test_jsonl_round_trip_preserves_ids_and_null_range(tmp_path):
    path = tmp_path / "out" / "objects.jsonl"
    objects = _objects()
    assert io.write_jsonl(path, objects) == 3
    loaded = io.read_jsonl(path, FusedObject)
    assert loaded == objects
    first = json.loads(path.read_text(encoding="utf-8").splitlines()[0])
    for key in ("schema_version", "session_id", "calibration_id", "model_id", "stamp_ns"):
        assert key in first
    assert first["measured_range_m"] is None


def test_jsonl_output_is_byte_identical_across_runs(tmp_path):
    a, b = tmp_path / "a.jsonl", tmp_path / "b.jsonl"
    io.write_jsonl(a, _objects())
    io.write_jsonl(b, _objects())
    assert a.read_bytes() == b.read_bytes()
    assert b"\r\n" not in a.read_bytes()
    assert io.sha256_file(a) == io.sha256_file(b)


def test_results_are_not_overwritten_by_default(tmp_path):
    path = tmp_path / "objects.jsonl"
    io.write_jsonl(path, _objects())
    with pytest.raises(FileExistsError):
        io.write_jsonl(path, _objects())
    io.write_jsonl(path, _objects()[:1], overwrite=True)
    assert len(io.read_jsonl(path, FusedObject)) == 1


@pytest.mark.parametrize("token", ["NaN", "Infinity", "-Infinity"])
def test_non_finite_json_constants_rejected_on_read(tmp_path, token):
    text = (VALID / "FusedObject__docs10_camera_only.json").read_text(encoding="utf-8")
    path = tmp_path / "bad.json"
    path.write_text(text.replace('"risk_score": 0.74', f'"risk_score": {token}'), encoding="utf-8")
    with pytest.raises(SchemaValidationError, match="non-finite"):
        io.read_json(path, FusedObject)


def test_non_finite_rejected_on_write():
    with pytest.raises(ValueError):
        io.dumps({"x": float("nan")})


def test_jsonl_error_reports_line_number(tmp_path):
    good = io.dumps(
        io.read_json(VALID / "VisionDetectionFrame__docs10_example.json", VisionDetectionFrame)
    )
    path = tmp_path / "frames.jsonl"
    path.write_text(good + "\n" + good.replace('"ROS_TIME"', '"GPS_TIME"') + "\n", encoding="utf-8")
    with pytest.raises(SchemaValidationError, match=r"frames\.jsonl:2"):
        io.read_jsonl(path, VisionDetectionFrame)
