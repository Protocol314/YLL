from __future__ import annotations

import os
import sys
from ipaddress import IPv4Address
from types import SimpleNamespace

import pytest
from tools.pi import run_sensors


def test_camera_commands_keep_image_topic_and_rgb8(monkeypatch, tmp_path):
    def package_prefix(args, *, text, timeout):
        assert args[:3] == ["ros2", "pkg", "prefix"]
        return str(tmp_path) + "\n"

    monkeypatch.setattr(run_sensors.subprocess, "check_output", package_prefix)
    device = tmp_path / "video0"
    v4l2 = run_sensors.camera_command("v4l2_camera", device, 640, 480)
    usb = run_sensors.camera_command("usb_cam", device, 640, 480)
    assert v4l2[0].endswith("v4l2_camera_node")
    assert "output_encoding:=rgb8" in v4l2
    assert usb[0].endswith("usb_cam_node_exe")
    assert {"io_method:=mmap", "pixel_format:=mjpeg2rgb"}.issubset(usb)
    for command in (v4l2, usb):
        assert "__ns:=/camera" in command
        assert f"video_device:={device}" in command


@pytest.mark.parametrize(
    ("failed_name", "exit_code", "log_entry"), [
        ("receive", 1, "Failed mapping device memory"),
        ("camera", -11, "Failed mapping device memory"),
        ("dashboard", 1, "Address already in use"),
    ],
)
def test_child_failure_reports_log_and_stops_own_processes(
    monkeypatch, tmp_path, capsys, failed_name, exit_code, log_entry,
):
    processes = []
    cleaned = []

    def spawn(command, *, cwd, env, stdout, stderr, start_new_session):
        assert env["ROS_LOCALHOST_ONLY"] == "1"
        assert start_new_session
        name = command[0]
        assert cwd == (run_sensors.REPO_ROOT if name == "dashboard" else None)
        if name == ("camera" if failed_name == "receive" else failed_name):
            stdout.write(log_entry.encode() + b"\n")
        status = exit_code if failed_name == name else None
        process = SimpleNamespace(poll=lambda: status)
        processes.append(process)
        return process

    fake_signals = SimpleNamespace(SIGINT=2, SIGTERM=15, SIGHUP=1, signal=lambda *_: None)
    monkeypatch.setattr(run_sensors, "signal", fake_signals)
    monkeypatch.setattr(run_sensors.subprocess, "Popen", spawn)
    monkeypatch.setattr(run_sensors, "stop_drivers", cleaned.extend)
    commands = {name: [name] for name in ("lidar", "camera", "receive")}
    if failed_name == "dashboard":
        commands["dashboard"] = ["dashboard"]

    assert run_sensors.supervise(commands, {"ROS_LOCALHOST_ONLY": "1"}, tmp_path) == 1
    assert cleaned == processes
    captured = capsys.readouterr()
    assert f"{failed_name} 실패 (exit={exit_code})" in captured.err
    assert log_entry in captured.err
    assert "시작 확인" not in captured.out


@pytest.mark.parametrize(("bind", "clients", "error"), [
    ("0.0.0.0", ["192.168.43.176"], "사설 IPv4 또는 127.0.0.1"),
    ("8.8.8.8", ["192.168.43.176"], "사설 IPv4 또는 127.0.0.1"),
    ("192.168.43.180", [], "--allow-client로 지정"),
    ("192.168.43.180", ["1.1.1.1"], "사설 IPv4를 16개까지"),
    ("192.168.43.180", ["192.168.43.176"] * 17, "사설 IPv4를 16개까지"),
    (None, ["192.168.43.176"], "--dashboard-bind를 지정"),
])
def test_invalid_web_settings_fail_before_start(bind, clients, error, capsys):
    args = ["/dev/ttyUSB0", "/dev/video0"]
    if bind is not None:
        args.extend(("--dashboard-bind", bind))
    for client in clients:
        args.extend(("--allow-client", client))
    with pytest.raises(SystemExit) as exc:
        run_sensors.main(args)
    assert exc.value.code == 2
    assert error in capsys.readouterr().err


def test_loopback_web_has_no_client_arguments():
    command = run_sensors.dashboard_command(IPv4Address("127.0.0.1"), [])
    assert command is not None
    assert command[4:6] == ["--bind", "127.0.0.1"]
    assert "--allow-client" not in command


@pytest.mark.parametrize(
    ("include_web", "include_models"), [(False, False), (True, False), (True, True)],
)
def test_launcher_uses_local_topics_and_loads_web_from_checkout(
    monkeypatch, tmp_path, include_web, include_models,
):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ROS_DISTRO", "humble")
    monkeypatch.delenv("ROS_DOMAIN_ID", raising=False)
    monkeypatch.setenv("PYTHONPATH", "ros-modules")
    fake_sys = SimpleNamespace(platform="linux", executable=sys.executable)
    monkeypatch.setattr(run_sensors, "sys", fake_sys)
    monkeypatch.setattr(run_sensors.Path, "is_char_device", lambda _: True)
    monkeypatch.setattr(run_sensors.Path, "home", lambda: tmp_path)
    monkeypatch.setattr(run_sensors.os, "access", lambda *_: True)
    monkeypatch.setattr(run_sensors.os, "umask", lambda _: None)
    fake_fcntl = SimpleNamespace(LOCK_EX=1, LOCK_NB=2, flock=lambda *_: None)
    monkeypatch.setitem(sys.modules, "fcntl", fake_fcntl)
    monkeypatch.setattr(run_sensors, "camera_command", lambda *_: ["camera"])
    detector = tmp_path / "detect_ncnn_model"
    segmenter = tmp_path / "semantic_ncnn_model"
    if include_models:
        detector.mkdir()
        segmenter.mkdir()

    def supervise(commands, env, _log_dir):
        assert env["ROS_LOCALHOST_ONLY"] == "1"
        assert env["ROS_DOMAIN_ID"] == "35"
        assert commands["receive"][-4:] == ["--warmup", "8", "--duration", "3"]
        if include_web:
            assert list(commands) == ["lidar", "camera", "receive", "dashboard"]
            repo = run_sensors.REPO_ROOT
            assert env["PYTHONPATH"].split(os.pathsep) == [str(repo / "src"), "ros-modules"]
            expected = [
                sys.executable, "-m", "yll.dashboard.server", "--live", "--bind", "192.168.43.180",
                "--port", "8765", "--fusion-config", str(repo / "configs/fusion.yaml"),
                "--allow-client", "192.168.43.176", "--allow-client", "192.168.43.177",
                "--preview-hz", "20.0", "--preview-width", "320", "--camera-hz", "4.0",
            ]
            if include_models:
                expected.extend((
                    "--weights", str(detector), "--semantic-weights", str(segmenter), "--ai-off",
                ))
            assert commands["dashboard"] == expected
        else:
            assert list(commands) == ["lidar", "camera", "receive"]
            assert env["PYTHONPATH"] == "ros-modules"
        return 0

    monkeypatch.setattr(run_sensors, "supervise", supervise)
    args = [str(tmp_path / "ttyUSB0"), str(tmp_path / "video0")]
    if include_web:
        args.extend((
            "--dashboard-bind", "192.168.43.180", "--allow-client", "192.168.43.176",
            "--allow-client", "192.168.43.177",
            "--preview-hz", "20", "--preview-width", "320", "--camera-hz", "4",
        ))
    if include_models:
        args.extend(("--weights", str(detector), "--semantic-weights", str(segmenter)))
    assert run_sensors.main(args) == 0
