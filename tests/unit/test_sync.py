from __future__ import annotations

import pytest

from yll.config import TimeConfig
from yll.exceptions import TimeDomainError
from yll.lidar import TimingQuality
from yll.sync import ScanWindow, pair_camera_frame
from yll.timebase import ms_to_ns
from yll.types import ReasonCode, TimeDomain

CFG = TimeConfig(
    time_domain=TimeDomain.SIM_TIME,
    max_pair_skew_ms=50.0,
    max_observation_age_ms=100.0,  # 테스트용 명시값
    object_ttl_ms=100.0,
)
T0 = 10_000_000_000


def _scan(scan_id, first_ms, *, timing=TimingQuality.PER_RAY, domain=TimeDomain.SIM_TIME):
    first = T0 + ms_to_ns(first_ms)
    return ScanWindow(scan_id, domain, first, first + ms_to_ns(99.8), timing)


def _pair(cam_ms, scans, now_ms, **kw):
    args = dict(
        camera_frame_id="cam_1",
        camera_stamp_ns=T0 + ms_to_ns(cam_ms),
        camera_time_domain=TimeDomain.SIM_TIME,
        scans=scans,
        now_ns=T0 + ms_to_ns(now_ms),
        time_cfg=CFG,
        clock_offset_camera_minus_lidar_ns=0,
        tf_available=True,
        static_scene_only=False,
    )
    args.update(kw)
    return pair_camera_frame(**args)


def test_camera_inside_scan_interval_has_zero_skew_and_is_usable():
    d = _pair(50, [_scan("s0", 0)], now_ms=120)
    assert d.scan_id == "s0" and d.pair_skew_ms == 0.0
    assert d.usable_for_fusion and d.reason_codes == ()


def test_covering_scan_is_preferred_over_newer_one():
    d = _pair(150, [_scan("s0", 0), _scan("s1", 100), _scan("s2", 200)], now_ms=300)
    assert d.scan_id == "s1" and d.pair_skew_ms == 0.0


def test_processing_too_late_expires_even_with_zero_skew():
    d = _pair(50, [_scan("s0", 0)], now_ms=210)  # 촬영 160 ms 후 판정
    assert d.pair_skew_ms == 0.0 and d.reason_codes == (ReasonCode.EXPIRED,)


def test_skew_beyond_gate_is_rejected():
    d = _pair(260, [_scan("s0", 0)], now_ms=270)  # 끝 광선(99.8 ms) 이후 160 ms
    assert d.pair_skew_ms == pytest.approx(160.2)
    assert ReasonCode.TIME_SKEW_EXCEEDED in d.reason_codes and not d.usable_for_fusion


def test_old_camera_result_is_not_a_new_observation():  # F03
    d = _pair(50, [_scan("s0", 0)], now_ms=300)
    assert d.camera_age_ms == pytest.approx(250.0)
    assert ReasonCode.EXPIRED in d.reason_codes and not d.usable_for_fusion


def test_lidar_dropout_leaves_no_fresh_scan():  # F02
    d = _pair(900, [_scan("s0", 0)], now_ms=920)
    assert d.scan_age_ms > CFG.max_observation_age_ms
    assert ReasonCode.EXPIRED in d.reason_codes
    empty = _pair(900, [], now_ms=920)
    assert empty.scan_id is None and empty.reason_codes == (ReasonCode.EXPIRED,)


def test_missing_transform_blocks_fusion():  # F04
    d = _pair(50, [_scan("s0", 0)], now_ms=110, tf_available=False)
    assert d.reason_codes == (ReasonCode.TF_UNAVAILABLE,)


def test_unknown_clock_offset_blocks_fusion():
    d = _pair(50, [_scan("s0", 0)], now_ms=110, clock_offset_camera_minus_lidar_ns=None)
    assert not d.clock_offset_known and not d.usable_for_fusion


def test_clock_offset_is_applied_explicitly():
    # 카메라 시계가 LiDAR보다 300 ms 빠르다 → 보정 후 50 ms
    d = _pair(350, [_scan("s0", 0)], now_ms=110, clock_offset_camera_minus_lidar_ns=ms_to_ns(300))
    assert d.pair_skew_ms == 0.0 and d.usable_for_fusion


def test_scan_without_per_ray_timing_needs_static_scene_mode():
    scans = [_scan("s0", 0, timing=TimingQuality.MISSING)]
    assert not _pair(50, scans, now_ms=110).usable_for_fusion
    assert _pair(50, scans, now_ms=110, static_scene_only=True).usable_for_fusion


def test_mixed_time_domains_raise():
    with pytest.raises(TimeDomainError):
        _pair(50, [_scan("s0", 0, domain=TimeDomain.ROS_TIME)], now_ms=110)


def test_tie_prefers_newer_scan_deterministically():
    a, b = _scan("s0", 0), _scan("s1", 0)
    b = ScanWindow("s1", b.time_domain, b.first_ns, b.end_ns + 1, b.timing_quality)
    assert _pair(50, [a, b], now_ms=110).scan_id == "s1"
    assert _pair(50, [b, a], now_ms=110).scan_id == "s1"
