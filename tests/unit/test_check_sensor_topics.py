from __future__ import annotations

import runpy
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize(
    ("camera_mode", "expected"), [("active", 0), ("stopped", 1), ("frozen", 1), ("duplicate", 1)]
)
def test_both_topics_must_advance_in_each_shared_second(
    camera_mode: str, expected: int, capsys: pytest.CaptureFixture[str],
) -> None:
    script = Path(__file__).resolve().parents[2] / "tools" / "pi" / "check_sensor_topics.py"
    observer = runpy.run_path(str(script))
    scan = observer["TopicSamples"]()
    image = observer["TopicSamples"]()
    duration = 3

    def header(sec: int, frame: str) -> SimpleNamespace:
        return SimpleNamespace(stamp=SimpleNamespace(sec=sec, nanosec=4), frame_id=frame)

    for window, sec in enumerate(range(20, 23)):
        scan.observe(header(sec, "laser"), window + 0.1, duration)
        if window == 0 or camera_mode != "stopped":
            stamp = 20 if camera_mode == "frozen" else sec
            image.observe(header(stamp, "camera_optical_frame"), window + 0.4, duration)
    image.observe(header(50, "ignored"), duration, duration)

    samples = {"/scan": scan, "/camera/image_raw": image}
    publishers = {"/scan": 1, "/camera/image_raw": 2 if camera_mode == "duplicate" else 1}
    assert observer["report"](samples, duration, publishers) == expected
    output = capsys.readouterr().out
    assert "20.000000004 (frame_id='camera_optical_frame')" in output
    assert "ignored" not in output
    if camera_mode in ("stopped", "frozen"):
        assert "원본 시각 갱신 없는 1초 창 2, 3" in output
    if camera_mode == "duplicate":
        assert "/camera/image_raw 퍼블리셔 2개" in output
