"""ROS 메시지 변환을 가짜 메시지로 시험한다 (실제 rclpy 메시지는 미검증)."""

from __future__ import annotations

import math
from types import SimpleNamespace

import pytest

from yll.capture.ros_convert import laser_scan_from_msg, stamp_ns_from_header
from yll.exceptions import SchemaValidationError
from yll.types import TimeDomain


def _msg(**kw):
    header = SimpleNamespace(
        stamp=SimpleNamespace(sec=1794890000, nanosec=100000000), frame_id="laser"
    )
    fields = dict(
        header=header,
        angle_min=-math.pi,
        angle_max=math.pi,
        angle_increment=0.01257,
        time_increment=0.0002,
        scan_time=0.1,
        range_min=0.05,
        range_max=12.0,
        ranges=[1.0, math.inf, math.nan, 0.0],
        intensities=[],
    )
    fields.update(kw)
    return SimpleNamespace(**fields)


def test_header_stamp_becomes_first_ray_time():
    sample = laser_scan_from_msg(_msg(), session_id="S001", scan_id="scan_000122")
    assert sample.stamp_first_ray_ns == 1_794_890_000_100_000_000
    assert sample.time_domain is TimeDomain.ROS_TIME
    assert sample.frame_id == "laser"


def test_ranges_copied_without_normalization():
    sample = laser_scan_from_msg(_msg(), session_id="S", scan_id="s")
    r = sample.ranges_m
    assert r[0] == 1.0 and math.isinf(r[1]) and math.isnan(r[2]) and r[3] == 0.0


def test_negative_time_increment_is_rejected_explicitly():
    with pytest.raises(SchemaValidationError):
        laser_scan_from_msg(_msg(time_increment=-0.0002), session_id="S", scan_id="s")


def test_invalid_ros_time_is_rejected():
    with pytest.raises(ValueError):
        stamp_ns_from_header(SimpleNamespace(stamp=SimpleNamespace(sec=1, nanosec=1_000_000_000)))
