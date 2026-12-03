"""Local display state for physical ROS observations. Never publishes ROS messages."""

from __future__ import annotations

import math
import threading
import time
from collections import deque
from dataclasses import dataclass
from uuid import uuid4

from ..association import associate
from ..config import FusionConfig
from ..lidar.preprocess import NormalizedScan, normalize_scan
from ..sync import ScanWindow, pair_camera_frame
from ..types import (
    CalibrationRecord,
    FusionStatus,
    LaserScanSample,
    RangeSource,
    TimeDomain,
    VisionDetectionFrame,
)

SOURCE_LABEL = "실시간 ROS 2 · Pi 로컬 관측"
DISPLAY_STALE_S = 1.5
SECTOR_COUNT = 24
BINS_PER_SECTOR = 5


@dataclass(frozen=True)
class CameraPacket:
    sequence: int
    stamp_ns: int
    received_at: float
    jpeg: bytes | None
    payload: dict
    objects: tuple[dict, ...]
    association_checked: bool


@dataclass(frozen=True)
class ScanPacket:
    scan: NormalizedScan
    received_at: float
    payload: dict
    risk_sectors: dict


class LiveState:
    def __init__(
        self,
        config: FusionConfig,
        *,
        weights_enabled: bool = False,
        calibration: CalibrationRecord | None = None,
        clock_offset_ns: int | None = None,
        near_range_m: float = 1.0,
    ) -> None:
        if calibration is not None and (calibration.is_synthetic or calibration.images_rectified):
            raise ValueError("Requires physical calibration for raw camera images")
        if config.time.time_domain is not TimeDomain.ROS_TIME:
            raise ValueError("Live mode requires ROS_TIME")
        self.session_id = f"pi-live-{uuid4().hex}"
        self.calibration_id = calibration.calibration_id if calibration else None
        self._calibration = calibration
        self._clock_offset_ns = clock_offset_ns
        self._config = config
        self._weights_enabled = weights_enabled
        self._near_range_m = near_range_m
        self._lock = threading.Lock()
        self._window: deque[tuple[LaserScanSample, float]] = deque(maxlen=64)
        self._recent: deque[LaserScanSample] = deque(maxlen=config.sync.scan_buffer_size)
        self._scan: ScanPacket | None = None
        self._camera: deque[CameraPacket] = deque(maxlen=4)
        self._sequence = 0

    def status(self) -> dict:
        return {"available": True, "data_kind": "physical_live", "source_label": SOURCE_LABEL}

    def update_scan(self, scan: LaserScanSample) -> None:
        """Keep an immutable copy supplied by the adapter for each received scan."""
        with self._lock:
            if self._recent and (
                self._recent[-1].frame_id != scan.frame_id
                or self._recent[-1].stamp_first_ray_ns > scan.stamp_first_ray_ns
            ):
                self._window.clear()
                self._recent.clear()
            self._window.append((scan, time.monotonic()))
            self._recent.append(scan)

    def _normalize(self, scan: LaserScanSample) -> NormalizedScan:
        return normalize_scan(
            scan, span_tolerance_ratio=self._config.lidar.timing_span_tolerance_ratio,
        )

    def sample_scans(self) -> None:
        """Reduce each receive-time window into angular minima at the display sampling rate."""
        with self._lock:
            window = tuple(self._window)
            self._window.clear()
        if not window:
            return
        raw, received_at = window[-1]
        scans = [self._normalize(sample) for sample, _ in window]
        rays, sectors = _range_summary(scans, near_range_m=self._near_range_m)
        latest = scans[-1]
        payload = {
            "frame_id": raw.frame_id,
            "range_max_m": raw.range_max_m,
            "ray_count": raw.ray_count,
            "valid_count": latest.valid_count,
            "scan_count": len(scans),
            "min_range_m": min((ray["range_m"] for ray in rays), default=None),
            "timing_quality": latest.timing_quality.value,
            "window_first_ray_ns": str(scans[0].stamp_first_ray_ns),
            "rays": rays,
        }
        with self._lock:
            self._scan = ScanPacket(latest, received_at, payload, sectors)

    def sample_until(self, stop: threading.Event, hz: float) -> None:
        while not stop.wait(1 / hz):
            self.sample_scans()

    def _association(self, frame: VisionDetectionFrame, now_ns: int) -> tuple[bool, dict]:
        calibration = self._calibration
        offset = self._clock_offset_ns
        if calibration is None or not calibration.is_validated or offset is None:
            return False, {}
        if not 0 <= frame.stamp_ns - offset <= now_ns:
            return False, {}
        with self._lock:
            recent = tuple(self._recent)
        scans = {
            raw.scan_id: self._normalize(raw)
            for raw in recent
            if raw.frame_id == calibration.source_frame and raw.time_domain is frame.time_domain
        }
        scans = {scan_id: scan for scan_id, scan in scans.items() if scan.scan_end_ns <= now_ns}
        pair = pair_camera_frame(
            camera_frame_id=frame.frame_id,
            camera_stamp_ns=frame.stamp_ns,
            camera_time_domain=frame.time_domain,
            scans=[ScanWindow.from_scan(scan) for scan in scans.values()],
            now_ns=now_ns,
            time_cfg=self._config.time,
            clock_offset_camera_minus_lidar_ns=offset,
            tf_available=(frame.camera_optical_frame == calibration.target_frame
                          and frame.image_size_px == calibration.image_size_px
                          and frame.calibration_id == calibration.calibration_id),
            static_scene_only=False,
        )
        if not pair.usable_for_fusion or pair.scan_id is None:
            return False, {}
        matched = associate(
            scans[pair.scan_id], frame, calibration,
            # Candidate grouping only. A grouped return never becomes a camera object's range.
            max_gap_m=self._config.lidar.cluster_max_gap_m,
            min_cluster_size=self._config.lidar.cluster_min_size,
            max_ray_skew_ms=self._config.time.max_pair_skew_ms,
            max_observation_age_ms=self._config.time.max_observation_age_ms,
            now_lidar_ns=now_ns,
            clock_offset_camera_minus_lidar_ns=offset,
        )
        candidates = {
            item.camera_detection_id: item for item in matched.candidates
            if item.status in (FusionStatus.CAMERA_ONLY, FusionStatus.AMBIGUOUS)
        }
        return bool(candidates), candidates

    def update_camera(
        self,
        frame: VisionDetectionFrame | None,
        jpeg: bytes | None,
        *,
        stamp_ns: int,
        frame_id: str,
        width: int,
        height: int,
        vision_error: str | None = None,
    ) -> None:
        if frame is not None and (frame.stamp_ns != stamp_ns or frame.frame_id != frame_id):
            raise ValueError("Camera preview and detections must have the same acquisition")
        checked, candidates = self._association(frame, time.time_ns()) if frame else (False, {})
        objects = []
        for detection in frame.detections if frame else ():
            candidate = candidates.get(detection.detection_id)
            ambiguous = candidate is not None and candidate.status is FusionStatus.AMBIGUOUS
            status = FusionStatus.AMBIGUOUS if ambiguous else FusionStatus.CAMERA_ONLY
            objects.append({
                "object_id": detection.detection_id,
                "camera_detection_id": detection.detection_id,
                "class_name": detection.class_name,
                "status": status.value,
                "range_m": None,
                "measured_range_m": None,
                "estimated_range_m": None,
                "range_source": RangeSource.UNKNOWN.value,
                "stamp_ns": str(stamp_ns),
                "calibration_id": self.calibration_id if ambiguous else None,
                "decision": "WARNING",
            })
        detection_status = "error" if vision_error else "ready" if frame is not None else "disabled"
        camera = {
            "width": width, "height": height,
            "frame_id": frame_id,
            "preview_available": jpeg is not None,
            "model_id": frame.model_id if frame else None,
            "detections": [det.to_dict() for det in frame.detections] if frame else [],
            "detection_status": detection_status,
        }
        with self._lock:
            self._sequence += 1
            camera["seq"] = self._sequence
            self._camera.append(CameraPacket(
                self._sequence, stamp_ns, time.monotonic(), jpeg, camera, tuple(objects), checked,
            ))

    def preview(self, sequence: int) -> bytes | None:
        now = time.monotonic()
        now_ns = time.time_ns()
        with self._lock:
            item = next((item for item in self._camera if item.sequence == sequence), None)
        if item is None:
            return None
        if _age(now, now_ns, item.received_at, item.stamp_ns) <= DISPLAY_STALE_S:
            return item.jpeg
        return None

    def snapshot(self) -> dict:
        with self._lock:
            scan = self._scan
            camera = self._camera[-1] if self._camera else None
        now = time.monotonic()
        now_ns = time.time_ns()
        camera_age = _age(now, now_ns, camera.received_at, camera.stamp_ns) if camera else None
        scan_age = _age(now, now_ns, scan.received_at, scan.scan.scan_end_ns) if scan else None
        camera_stale = camera_age is None or camera_age > DISPLAY_STALE_S
        lidar_stale = scan_age is None or scan_age > DISPLAY_STALE_S
        association_current = bool(
            camera and camera.association_checked and camera_age is not None
            and camera_age * 1000 <= self._config.time.object_ttl_ms
        )
        objects = camera.objects if camera and not camera_stale else ()
        if not association_current:
            objects = tuple(
                {**obj, "status": "camera_only", "calibration_id": None} for obj in objects
            )
        return {
            **self.status(),
            "session_id": self.session_id,
            "calibration_id": self.calibration_id,
            "calibration_validated": bool(self._calibration and self._calibration.is_validated),
            "timestamps": {
                "camera_capture_ns": str(camera.stamp_ns) if camera else None,
                "scan_first_ray_ns": str(scan.scan.stamp_first_ray_ns) if scan else None,
                "scan_end_ns": str(scan.scan.scan_end_ns) if scan else None,
                "time_domain": TimeDomain.ROS_TIME.value,
            },
            "camera": {
                "seq": None, "width": None, "height": None, "preview_available": False,
                "detections": [],
                "detection_status": "pending" if self._weights_enabled else "disabled",
                **(camera.payload if camera else {}),
                "stale": camera_stale, "age_ms": _ms(camera_age),
            },
            "lidar": {
                "range_max_m": None, "rays": [], "ray_count": 0, "valid_count": 0,
                **(scan.payload if scan else {}),
                "stale": lidar_stale, "age_ms": _ms(scan_age),
            },
            "fusion": {
                "mode": "association" if association_current else "independent",
                "objects": objects,
            },
            "risk_sectors": scan.risk_sectors if scan and not lidar_stale else None,
            "summary": {
                "warning_count": len(objects),
                "camera_only_count": sum(obj["status"] == "camera_only" for obj in objects),
                "hold_count": sum(obj["status"] == "ambiguous" for obj in objects),
                "fused_count": 0,
            },
        }


def _ms(seconds: float | None) -> float | None:
    return None if seconds is None else round(seconds * 1000, 1)


def _age(now: float, now_ns: int, received: float, stamp_ns: int) -> float:
    # The physical drivers are on this Pi and use its host clock. Keep headers intact.
    return max(now - received, abs(now_ns - stamp_ns) / 1e9)


def _range_summary(scans: list[NormalizedScan], *, near_range_m: float) -> tuple[list[dict], dict]:
    bins = SECTOR_COUNT * BINS_PER_SECTOR
    minima: dict[int, dict] = {}
    counts = [0] * SECTOR_COUNT
    for scan in scans:
        for i, (angle, distance) in enumerate(zip(scan.angles_rad, scan.ranges_m, strict=True)):
            if distance is None:
                continue
            slot = min(int((angle / math.tau + 0.5) * bins), bins - 1)
            counts[slot // BINS_PER_SECTOR] += 1
            if slot not in minima or distance < minima[slot]["range_m"]:
                stamp = scan.ray_stamps_ns[i] if scan.ray_stamps_ns else None
                minima[slot] = {
                    "angle_rad": angle, "range_m": distance, "valid": True,
                    "scan_id": scan.scan_id, "stamp_ns": str(stamp) if stamp is not None else None,
                }
    sectors = []
    for i, count in enumerate(counts):
        start = i * BINS_PER_SECTOR
        closest = min((minima[j]["range_m"] for j in range(start, start + BINS_PER_SECTOR)
                       if j in minima), default=None)
        warning = closest is not None and closest <= near_range_m
        sectors.append({
            "start_deg": i * 15 - 180, "end_deg": (i + 1) * 15 - 180,
            "state": "WARNING" if warning else "OBSERVED" if count else "OBSERVATION_UNKNOWN",
            "valid_ray_count": count, "min_observed_range_m": closest,
            "warning_ids": [], "unknown_ids": [],
        })
    return list(minima.values()), {
        "frame_id": scans[-1].frame_id, "sectors": sectors,
        "unlocated_warning_ids": [], "unlocated_unknown_ids": [],
    }
