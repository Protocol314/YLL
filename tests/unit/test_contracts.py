"""데이터 계약 v1 수락 시험 (archive/docs/09_DATA_AND_INTERFACE_CONTRACTS.md)."""

from __future__ import annotations

import copy
import dataclasses
import json
from pathlib import Path

import jsonschema
import pytest

from yll import types as T
from yll.exceptions import ContractViolationError, SchemaValidationError
from yll.schema import _snake, render_schemas, stale_files

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "fixtures" / "synthetic"
RECORDS = {cls.__name__: cls for cls in T.CONTRACT_RECORDS}
VALID = sorted((FIXTURES / "valid").glob("*.json"))
INVALID = json.loads((FIXTURES / "invalid_cases.json").read_text(encoding="utf-8"))
SCHEMAS = {name: json.loads(text) for name, text in render_schemas().items()}


def _record_type(filename: str) -> type:
    return RECORDS[filename.split("__", 1)[0]]


def _schema_for(cls: type) -> dict:
    return SCHEMAS[f"{_snake(cls.__name__)}.schema.json"]


def _load(name: str) -> dict:
    return json.loads((FIXTURES / "valid" / name).read_text(encoding="utf-8"))


def _apply(base: dict, patch: dict) -> dict:
    out = copy.deepcopy(base)
    for key, value in patch.items():
        if value == "__DELETE__":
            out.pop(key, None)
        else:
            out[key] = value
    return out


# --------------------------------------------------------------------------- fixtures


def test_every_record_type_has_a_valid_fixture():
    covered = {p.name.split("__", 1)[0] for p in VALID}
    assert covered == set(RECORDS)


@pytest.mark.parametrize("path", VALID, ids=lambda p: p.stem)
def test_valid_fixture_round_trip(path):
    cls = _record_type(path.name)
    data = json.loads(path.read_text(encoding="utf-8"))
    record = cls.from_dict(data)
    again = cls.from_dict(json.loads(json.dumps(record.to_dict())))
    assert again == record
    assert again.to_dict() == record.to_dict()


@pytest.mark.parametrize("path", VALID, ids=lambda p: p.stem)
def test_valid_fixture_matches_json_schema(path):
    cls = _record_type(path.name)
    jsonschema.validate(json.loads(path.read_text(encoding="utf-8")), _schema_for(cls))
    # 직렬화 결과도 스키마를 만족해야 한다
    jsonschema.validate(cls.from_dict(_load(path.name)).to_dict(), _schema_for(cls))


@pytest.mark.parametrize("case", INVALID, ids=lambda c: c["case"])
def test_invalid_case_rejected_by_python_and_schema(case):
    cls = _record_type(case["base"])
    data = _apply(_load(case["base"]), case["patch"])
    with pytest.raises(SchemaValidationError):
        cls.from_dict(data)
    if case.get("schema_expressible", True):
        with pytest.raises(jsonschema.ValidationError):
            jsonschema.validate(data, _schema_for(cls))


def test_committed_schemas_are_up_to_date():
    assert stale_files(ROOT / "schemas") == [], "run: python -m yll.schema"


# --------------------------------------------------------------------------- camera_only


def _camera_only(**overrides) -> T.FusedObject:
    base = T.FusedObject.from_dict(_load("FusedObject__docs10_camera_only.json"))
    return dataclasses.replace(base, **overrides)


def test_camera_only_keeps_null_range_and_unknown_source():
    obj = _camera_only()
    assert obj.status is T.FusionStatus.CAMERA_ONLY
    assert obj.measured_range_m is None and obj.estimated_range_m is None
    assert obj.range_source is T.RangeSource.UNKNOWN
    assert obj.to_dict()["measured_range_m"] is None  # JSON에서도 0.0이 아닌 null


def test_camera_only_cannot_claim_lidar_measured_range():
    with pytest.raises(ContractViolationError):
        _camera_only(
            range_source=T.RangeSource.LIDAR_MEASURED, measured_range_m=4.0, bearing_laser_rad=0.1
        )


def test_camera_only_cannot_gain_lidar_cluster_or_flag():
    with pytest.raises(ContractViolationError):
        _camera_only(lidar_cluster_id="c003")
    with pytest.raises(ContractViolationError):
        _camera_only(source_flags=(T.SourceFlag.CAMERA, T.SourceFlag.LIDAR))


def test_unknown_range_must_not_be_zero():
    with pytest.raises(SchemaValidationError):
        _camera_only(measured_range_m=0.0)
    with pytest.raises(ContractViolationError):
        _camera_only(range_std_m=0.0)


def test_image_estimate_requires_std_and_never_mixes_with_measured():
    est = _camera_only(
        range_source=T.RangeSource.IMAGE_ESTIMATED, estimated_range_m=1.2, range_std_m=0.3
    )
    assert est.measured_range_m is None
    with pytest.raises(ContractViolationError):
        _camera_only(range_source=T.RangeSource.IMAGE_ESTIMATED, estimated_range_m=1.2)


def test_ambiguous_object_cannot_carry_measured_range():
    with pytest.raises(ContractViolationError):
        _camera_only(
            status=T.FusionStatus.AMBIGUOUS,
            lidar_cluster_id="c003",
            source_flags=(T.SourceFlag.CAMERA, T.SourceFlag.LIDAR),
            range_source=T.RangeSource.LIDAR_MEASURED,
            measured_range_m=4.0,
            bearing_laser_rad=0.0,
        )


def test_stale_cannot_be_cleared_and_clear_requires_fusion():
    with pytest.raises(ContractViolationError):
        _camera_only(
            status=T.FusionStatus.STALE,
            reason_codes=(T.ReasonCode.EXPIRED,),
            decision=T.Decision.CLEAR_IN_TESTED_AREA,
        )
    with pytest.raises(ContractViolationError):
        _camera_only(decision=T.Decision.CLEAR_IN_TESTED_AREA)


def test_lidar_only_and_camera_only_coexist():
    lidar = T.FusedObject.from_dict(_load("FusedObject__lidar_only.json"))
    camera = _camera_only()
    assert {lidar.status, camera.status} == {T.FusionStatus.LIDAR_ONLY, T.FusionStatus.CAMERA_ONLY}
    assert lidar.measured_range_m == 4.0 and camera.measured_range_m is None


# --------------------------------------------------------------------------- 기타 검증


@pytest.mark.parametrize(
    "field, value",
    [
        ("observation_age_ms", -0.1),
        ("risk_score", 1.0001),
        ("stamp_ns", True),  # bool은 int가 아니다
        ("observation_age_ms", float("nan")),
        ("reason_codes", ("NO_VALID_LIDAR_ASSOCIATION",)),  # Enum이 아닌 문자열
    ],
)
def test_fused_object_rejects_bad_values(field, value):
    with pytest.raises(SchemaValidationError):
        _camera_only(**{field: value})


def test_detection_bbox_must_lie_in_original_image():
    frame = T.VisionDetectionFrame.from_dict(_load("VisionDetectionFrame__docs10_example.json"))
    det = dataclasses.replace(frame.detections[0], bbox_xyxy_px=(1200.0, 10.0, 1300.0, 50.0))
    with pytest.raises(ContractViolationError, match="letterbox"):
        dataclasses.replace(frame, detections=(det,))


def test_inference_time_is_not_capture_time():
    frame = T.VisionDetectionFrame.from_dict(_load("VisionDetectionFrame__docs10_example.json"))
    ok = dataclasses.replace(
        frame, inference_started_ns=frame.stamp_ns + 5, inference_finished_ns=frame.stamp_ns + 9
    )
    assert ok.stamp_ns == frame.stamp_ns
    with pytest.raises(ContractViolationError):
        dataclasses.replace(
            frame, inference_started_ns=frame.stamp_ns - 1, inference_finished_ns=frame.stamp_ns
        )


def test_candidate_status_shape_rules():
    cand = T.FusionCandidate.from_dict(_load("FusionCandidate__camera_only.json"))
    with pytest.raises(ContractViolationError):
        dataclasses.replace(cand, lidar_cluster_ids=("c003",))
    with pytest.raises(ContractViolationError):
        dataclasses.replace(
            cand,
            status=T.FusionStatus.CONFIRMED_FUSED,
            lidar_cluster_ids=("c003",),
            tf_available=False,
        )


def test_calibration_rejects_reflection_and_synthetic_validation():
    calib = T.CalibrationRecord.from_dict(_load("CalibrationRecord__synthetic.json"))
    flipped = tuple(
        tuple(-v if i < 3 and j == 0 else v for j, v in enumerate(row))
        for i, row in enumerate(calib.T_camera_laser)
    )
    with pytest.raises(ContractViolationError):
        dataclasses.replace(calib, T_camera_laser=flipped)
    with pytest.raises(ContractViolationError):
        dataclasses.replace(calib, is_validated=True, extrinsic_heldout_residual_px=1.0)


def test_calibration_hash_tracks_geometry_only():
    calib = T.CalibrationRecord.from_dict(_load("CalibrationRecord__synthetic.json"))
    assert dataclasses.replace(calib, notes="x").geometry_sha256() == calib.geometry_sha256()
    moved = dataclasses.replace(calib, images_rectified=True)
    assert moved.geometry_sha256() != calib.geometry_sha256()


def test_laser_scan_sample_keeps_raw_values_and_copies_input():
    raw = [1.0, float("nan"), float("inf"), 0.0, -1.0]
    sample = T.LaserScanSample(
        session_id="S",
        scan_id="scan_0",
        frame_id="laser",
        stamp_first_ray_ns=10,
        time_domain=T.TimeDomain.SIM_TIME,
        angle_min_rad=-3.14,
        angle_increment_rad=0.01,
        time_increment_s=0.0,
        scan_time_s=0.1,
        range_min_m=0.05,
        range_max_m=12.0,
        ranges_m=raw,
    )
    raw[0] = 99.0
    assert sample.ranges_m[0] == 1.0  # 외부 변경이 원본 사본에 새지 않음
    assert sample.ranges_m[3] == 0.0 and sample.ranges_m[4] == -1.0  # 정규화하지 않음
    ref = sample.to_ref("mock:scan_0")
    assert ref.ray_count == 5 and not ref.has_per_ray_timing
