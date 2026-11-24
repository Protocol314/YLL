from __future__ import annotations

import math

import pytest

from yll import timebase as tb
from yll.exceptions import TimeDomainError
from yll.mock import TestClock
from yll.types import TimeDomain


def test_ray_stamp_uses_first_ray_plus_increment():
    # docs/09 예시: header.stamp = 첫 광선, time_increment = 0.2 ms
    first = 1_794_890_000_100_000_000
    assert tb.ray_stamp_ns(first, 0, 0.0002) == first
    assert tb.ray_stamp_ns(first, 250, 0.0002) == first + 50_000_000


@pytest.mark.parametrize("increment", [0.0, -0.0002, math.nan, math.inf])
def test_ray_stamp_refuses_missing_per_ray_timing(increment):
    with pytest.raises(TimeDomainError):
        tb.ray_stamp_ns(0, 10, increment)


def test_negative_age_is_an_error_not_a_fresh_observation():
    assert tb.age_ms(1_000_000, 41_000_000) == 40.0
    with pytest.raises(TimeDomainError, match="negative age"):
        tb.age_ms(41_000_000, 1_000_000)


def test_expiry_uses_capture_time():
    stamp = 0
    assert not tb.is_expired(stamp, tb.ms_to_ns(100.0), ttl_ms=100.0)
    assert tb.is_expired(stamp, tb.ms_to_ns(100.001), ttl_ms=100.0)


def test_mixed_time_domains_are_rejected():
    assert tb.require_same_domain(TimeDomain.ROS_TIME, TimeDomain.ROS_TIME) is TimeDomain.ROS_TIME
    with pytest.raises(TimeDomainError, match="mixed"):
        tb.require_same_domain(TimeDomain.ROS_TIME, TimeDomain.SYSTEM_TIME)


def test_pair_skew_is_absolute():
    assert tb.pair_skew_ms(10_000_000, 28_000_000) == 18.0
    assert tb.pair_skew_ms(28_000_000, 10_000_000) == 18.0


def test_test_clock_is_monotonic_unless_reversal_is_explicit():
    clock = TestClock(start_ns=1_000)
    assert clock.advance_ms(1.5) == 1_501_000
    with pytest.raises(TimeDomainError):
        clock.advance_ns(-1)
    with pytest.raises(TimeDomainError):
        clock.set_ns(0)
    clock.set_ns(0, allow_backwards=True)  # 시간 역행 주입은 명시적으로만
    assert clock.now_ns() == 0
    assert clock.domain is TimeDomain.SIM_TIME
