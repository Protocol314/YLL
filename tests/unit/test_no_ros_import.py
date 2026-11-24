"""모든 핵심 모듈이 ROS 2·GPU 패키지 없이 import 되는지 별도 프로세스에서 확인한다."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src"
SCRIPT = """
import importlib, pkgutil, sys
import yll
for m in pkgutil.walk_packages(yll.__path__, "yll."):
    importlib.import_module(m.name)
heavy = {"rclpy", "sensor_msgs", "torch", "ultralytics", "cv2", "numpy"}
print(sorted(heavy & set(sys.modules)))
"""


def test_core_imports_without_ros_or_gpu_stack():
    out = subprocess.run(
        [sys.executable, "-c", SCRIPT],
        capture_output=True,
        text=True,
        check=True,
        env={"PYTHONPATH": str(SRC), "SYSTEMROOT": __import__("os").environ.get("SYSTEMROOT", "")},
    )
    assert out.stdout.strip() == "[]", out.stdout + out.stderr
