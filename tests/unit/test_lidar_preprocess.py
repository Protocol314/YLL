from __future__ import annotations

import math

import pytest

from yll.lidar import RayStatus, TimingQuality, normalize_scan, ranges_sha256, wrap_angle
from yll.types import LaserScanSample, TimeDomain

RATIO = 1.05  # 테스트용 명시값 (운영값은 configs/fusion.yaml)


def _sample(ranges, *, time_increment_s=0.0002, scan_time_s=0.1, angle_min=-math.pi, n=None):
    n = len(ranges) if n is None else n
    return LaserScanSample(
        session_id="S",
        scan_id="scan_0",
        frame_id="laser",
        stamp_first_ray_ns=1_000_000_000,
        time_domain=TimeDomain.SIM_TIME,
        angle_min_rad=angle_min,
        angle_increment_rad=2 * math.pi / n,
        time_increment_s=time_increment_s,
        scan_time_s=scan_time_s,
        range_min_m=0.05,
        range_max_m=12.0,
        ranges_m=ranges,
    )


BAD = [math.nan, math.inf, -math.inf, 0.0, -1.0, 0.01, 12.5, 0.05, 12.0, 3.0]
EXPECTED = [
    RayStatus.NAN,
    RayStatus.NO_RETURN,
    RayStatus.NEG_INF,
    RayStatus.NON_POSITIVE,
    RayStatus.NON_POSITIVE,
    RayStatus.BELOW_MIN,
    RayStatus.ABOVE_MAX,
    RayStatus.VALID,  # range_min 경계 포함
    RayStatus.VALID,  # range_max 경계 포함
    RayStatus.VALID,
]


def test_invalid_rays_are_flagged_and_never_become_zero():
    scan = normalize_scan(_sample(BAD), span_tolerance_ratio=RATIO)
    assert list(scan.status) == EXPECTED
    for r, s in zip(scan.ranges_m, scan.status, strict=True):
        assert (r is None) == (s is not RayStatus.VALID)
    assert scan.valid_count == 3
    assert scan.status_counts["NO_RETURN"] == 1


def test_raw_scan_is_unchanged_by_preprocessing():
    sample = _sample(BAD)
    before = (repr(sample), ranges_sha256(sample.ranges_m))
    normalize_scan(sample, span_tolerance_ratio=RATIO)
    assert (repr(sample), ranges_sha256(sample.ranges_m)) == before


def test_angles_come_from_index_not_fixed_360_beams():
    scan = normalize_scan(_sample([1.0] * 7, angle_min=-math.pi), span_tolerance_ratio=RATIO)
    assert len(scan.angles_rad) == 7
    assert scan.angles_rad[0] == pytest.approx(-math.pi)
    assert scan.angles_rad[1] == pytest.approx(-math.pi + 2 * math.pi / 7)
    assert all(-math.pi <= a < math.pi for a in scan.angles_rad)
    assert wrap_angle(math.pi) == pytest.approx(-math.pi)


def test_first_ray_stamp_plus_increment_per_ray():
    scan = normalize_scan(_sample([1.0] * 500), span_tolerance_ratio=RATIO)
    assert scan.timing_quality is TimingQuality.PER_RAY
    assert scan.ray_stamps_ns[0] == 1_000_000_000  # header.stamp = 첫 광선
    assert scan.ray_stamps_ns[250] == 1_000_000_000 + 50_000_000
    assert scan.scan_end_ns == scan.ray_stamps_ns[-1]


def test_zero_time_increment_means_no_per_ray_timing():
    scan = normalize_scan(_sample([1.0] * 500, time_increment_s=0.0), span_tolerance_ratio=RATIO)
    assert scan.timing_quality is TimingQuality.MISSING
    assert scan.ray_stamps_ns is None
    assert scan.scan_end_ns == 1_000_000_000 + 100_000_000  # 첫 광선 + scan_time


def test_implausible_time_increment_is_flagged():
    # 500광선 × 1 ms = 0.5 s 인데 scan_time은 0.1 s
    scan = normalize_scan(_sample([1.0] * 500, time_increment_s=0.001), span_tolerance_ratio=RATIO)
    assert scan.timing_quality is TimingQuality.IMPLAUSIBLE
    assert scan.ray_stamps_ns is None


def test_empty_scan_has_no_valid_rays_but_still_normalizes():
    scan = normalize_scan(_sample([math.inf] * 10), span_tolerance_ratio=RATIO)
    assert scan.valid_count == 0
    assert all(r is None for r in scan.ranges_m)
