"""기록된 합성 장면과 실제 YOLO 검출 결과를 재생하는 읽기 전용 공급자.

장면 간 시간적 연속성은 없다. 기록된 합성 시각과 거리만 사용하며, 카메라
이미지의 복원 바이트를 검증한다. LiDAR 원본은 불변 사본에서 별도 정규화한다.
"""

from __future__ import annotations

import base64
import copy
import hashlib
import io
import json
from pathlib import Path

from ..lidar.preprocess import normalize_scan, ranges_sha256
from ..synthetic_scene import SyntheticSceneSpec, render_scene
from ..types import FusedObject, LaserScanSample, TimeDomain
from .risk import build_risk_sectors

_DEFAULT_DATA = (
    Path(__file__).resolve().parents[3]
    / "results/summaries/yolo_synthetic/20261127_diverse_v2"
)


class ReplayProvider:
    """같은 순서와 내용으로 독립적인 기존 합성 장면을 반환한다."""

    def __init__(self, data_dir: str | Path | None = None) -> None:
        root = Path(data_dir) if data_dir is not None else _DEFAULT_DATA
        audit = json.loads((root / "audit.json").read_text(encoding="utf-8"))
        payload = (root / "scenes.jsonl").read_bytes()
        if hashlib.sha256(payload).hexdigest() != audit["scenes_jsonl_sha256"]:
            raise ValueError("합성 장면 기록의 SHA-256이 감사 기록과 일치하지 않습니다")
        self._records = tuple(json.loads(line) for line in payload.splitlines() if line.strip())
        if not self._records:
            raise ValueError("재생할 합성 장면이 없습니다")
        self._tolerance = float(audit["config"]["timing_span_tolerance_ratio"])
        self._source_label = "합성 장면 · 기록된 YOLO 검출 · 규칙 기반 융합"
        self._model_id = self._records[0]["vision_frame"]["model_id"]

    def session(self) -> dict:
        return {
            "frame_count": len(self._records),
            "source_label": self._source_label,
            "model_id": self._model_id,
            "data_kind": "synthetic_replay",
            "scenes_note": "독립 합성 장면 모음이며 연속 촬영 영상이나 실제 센서 측정이 아닙니다.",
        }

    def snapshot(self, index: int) -> dict:
        if not isinstance(index, int) or isinstance(index, bool):
            raise ValueError("장면 번호는 정수여야 합니다")
        if index < 0 or index >= len(self._records):
            raise IndexError("장면 번호가 재생 범위를 벗어났습니다")
        record = self._records[index]
        spec = dict(record["spec"])
        for key in ("object_rgb", "wall_rgb", "floor_rgb"):
            spec[key] = tuple(spec[key])
        scene = render_scene(SyntheticSceneSpec(**spec))
        image_hash = hashlib.sha256(scene.image_rgb.tobytes()).hexdigest()
        if image_hash != record["image_rgb_bytes_sha256"]:
            raise ValueError("복원한 합성 이미지가 원본 YOLO 입력과 일치하지 않습니다")

        scan_ref = record["raw_scan_ref"]
        ranges = tuple(float(value) for value in record["raw_scan_ranges_m"])
        if (
            len(ranges) != scan_ref["ray_count"]
            or ranges_sha256(ranges) != scan_ref["ranges_sha256"]
        ):
            raise ValueError("합성 LiDAR 원본 범위의 해시가 일치하지 않습니다")
        scan = LaserScanSample(
            session_id=scan_ref["session_id"],
            scan_id=scan_ref["scan_id"],
            frame_id=scan_ref["frame_id"],
            stamp_first_ray_ns=scan_ref["stamp_first_ray_ns"],
            time_domain=TimeDomain(scan_ref["time_domain"]),
            angle_min_rad=scan_ref["angle_min_rad"],
            angle_increment_rad=scan_ref["angle_increment_rad"],
            time_increment_s=scan_ref["time_increment_s"],
            scan_time_s=scan_ref["scan_time_s"],
            range_min_m=scan_ref["range_min_m"],
            range_max_m=scan_ref["range_max_m"],
            ranges_m=ranges,
        )
        normalized = normalize_scan(scan, span_tolerance_ratio=self._tolerance)
        rays = [
            {
                "index": i,
                "angle_rad": angle,
                "range_m": distance,
                "stamp_ns": str(normalized.ray_stamps_ns[i]) if normalized.ray_stamps_ns else None,
                "valid": distance is not None,
                "status": normalized.status[i].value,
            }
            for i, (angle, distance) in enumerate(
                zip(normalized.angles_rad, normalized.ranges_m, strict=True)
            )
        ]
        # 이미지 입력 의존성은 기존 renderer와 동일하며 추론 모델이나 GPU는 필요 없다.
        from PIL import Image

        image_bytes = io.BytesIO()
        Image.fromarray(scene.image_rgb).save(image_bytes, format="PNG")
        encoded_png = base64.b64encode(image_bytes.getvalue()).decode("ascii")
        image_data_uri = "data:image/png;base64," + encoded_png
        vision = record["vision_frame"]
        objects = copy.deepcopy(record["rule_outputs"])
        candidates = copy.deepcopy(record["candidates"])
        risk_sectors = build_risk_sectors(
            normalized, (FusedObject.from_dict(item) for item in objects)
        )
        # JavaScript number로 nanosecond 정수가 반올림되지 않도록 문자열로 직렬화한다.
        for item in [*objects, *candidates]:
            for key in ("stamp_ns", "expires_at_ns"):
                if item.get(key) is not None:
                    item[key] = str(item[key])
        summary = {
            "warning_count": sum(item["decision"] == "WARNING" for item in objects),
            "hold_count": sum(item["decision"] == "UNKNOWN" for item in objects),
            "fused_count": sum(item["status"] == "confirmed_fused" for item in objects),
            "camera_only_count": sum(item["status"] == "camera_only" for item in objects),
            "lidar_only_count": sum(item["status"] == "lidar_only" for item in objects),
        }
        return {
            "index": index,
            "frame_count": len(self._records),
            "scene_id": record["audit"]["scene_id"],
            "session_id": record["audit"]["session_id"],
            "split": record["split"],
            "source_label": self._source_label,
            "calibration_id": record["calibration"]["calibration_id"],
            "calibration_validated": record["calibration"]["is_validated"],
            "timestamps": {
                "camera_capture_ns": str(vision["stamp_ns"]),
                "scan_first_ray_ns": str(normalized.stamp_first_ray_ns),
                "scan_end_ns": str(normalized.scan_end_ns),
                "time_domain": vision["time_domain"],
            },
            "camera": {
                "width": vision["image_size_px"][0],
                "height": vision["image_size_px"][1],
                "image_data_uri": image_data_uri,
                "model_id": vision["model_id"],
                "detections": copy.deepcopy(vision["detections"]),
            },
            "lidar": {
                "frame_id": scan.frame_id,
                "range_min_m": scan.range_min_m,
                "range_max_m": scan.range_max_m,
                "ray_count": scan.ray_count,
                "valid_count": normalized.valid_count,
                "invalid_count": scan.ray_count - normalized.valid_count,
                "timing_quality": normalized.timing_quality.value,
                "rays": rays,
            },
            "fusion": {"candidates": candidates, "objects": objects},
            "risk_sectors": risk_sectors,
            "summary": summary,
        }
