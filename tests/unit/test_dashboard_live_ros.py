"""ROS 설치 없이 라이브 카메라·LiDAR 어댑터의 계약을 확인한다."""

from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path
from threading import Event
from types import ModuleType, SimpleNamespace

import pytest

from yll.dashboard import live_ros
from yll.dashboard.live import LiveControls
from yll.io import sha256_file


def test_latest_worker_replaces_pending_messages() -> None:
    first_started, finish_first, second_done = Event(), Event(), Event()
    seen = []

    def process(msg: int) -> None:
        seen.append(msg)
        if msg == 0:
            first_started.set()
            finish_first.wait(timeout=2.0)
        else:
            second_done.set()

    worker = live_ros._LatestCameraWorker(process, 30.0)
    worker.start()
    try:
        worker.submit(0)
        assert first_started.wait(timeout=2.0)
        worker.submit(1)
        worker.submit(2)
        finish_first.set()
        assert second_done.wait(timeout=2.0)
        assert seen == [0, 2]
    finally:
        finish_first.set()
        worker.close()


def test_preview_cadence_does_not_accumulate_timer_jitter(monkeypatch) -> None:
    now = 1.0
    starts = []

    class TestCondition:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            pass

        def wait_for(self, ready):
            assert ready()

        def wait(self, *, timeout):
            nonlocal now
            now += timeout + 0.005

        def notify(self):
            pass

    def process(msg):
        nonlocal now
        starts.append(now)
        if msg == 2:
            now += 0.350
        if msg < 4:
            worker.submit(msg + 1)
        else:
            worker._closed = True

    worker = live_ros._LatestCameraWorker(process, 10.0, fixed_cadence=True)
    worker._condition = TestCondition()
    monkeypatch.setattr(live_ros, "time", SimpleNamespace(monotonic=lambda: now))
    worker.submit(0)
    worker._run()
    assert starts == pytest.approx([1.0, 1.105, 1.205, 1.555, 1.660])


@pytest.mark.parametrize(("encoding", "channels"), (("rgb8", 3), ("bgr8", 3), ("mono8", 1)))
def test_preview_shrinks_padded_image_before_color_conversion(encoding, channels) -> None:
    np = pytest.importorskip("numpy")
    cv2 = pytest.importorskip("cv2")
    step = 7 * channels + 1
    msg = SimpleNamespace(
        width=7, height=5, step=step, encoding=encoding,
        data=np.arange(5 * step, dtype=np.uint8).tobytes(),
    )
    original = live_ros._decode_image(msg, cv2, np)
    preview = live_ros._decode_image(msg, cv2, np, preview_width=4)
    assert original.shape == (5, 7, 3)
    expected = cv2.resize(original, (4, 3), interpolation=cv2.INTER_AREA)
    np.testing.assert_array_equal(preview, expected)


def test_local_artifact_validation(tmp_path: Path) -> None:
    pt = tmp_path / "best.pt"
    with pytest.raises(ValueError, match="로컬"):
        live_ros.model_artifact_sha256(pt)
    pt.write_bytes(b"checkpoint")
    assert live_ros.model_artifact_sha256(pt) == sha256_file(pt)

    directory = tmp_path / "best_ncnn_model"
    directory.mkdir()
    for name in live_ros.NCNN_FILES:
        (directory / name).write_bytes(b"model component")
    before = live_ros.model_artifact_sha256(directory)
    (directory / "model.ncnn.bin").write_bytes(b"new model component")
    assert live_ros.model_artifact_sha256(directory) != before
    (directory / "another.param").touch()
    with pytest.raises(ValueError, match="로컬"):
        live_ros.model_artifact_sha256(directory)


@pytest.mark.parametrize(
    "mode", (
        "default", "ai_off", "camera_off", "toggle_during_predict", "fast_during_predict",
        "semantic", "semantic_error", "toggle_during_semantic",
    ),
)
def test_camera_and_scan_keep_ros_acquisition_data(tmp_path, monkeypatch, mode) -> None:
    np = pytest.importorskip("numpy")
    cv2 = pytest.importorskip("cv2")
    stamp = SimpleNamespace(sec=42, nanosec=123)
    header = SimpleNamespace(stamp=stamp, frame_id="camera_optical_frame")
    # 원본 RGB 빨강에 행 패딩이 있다.
    image = SimpleNamespace(
        header=header,
        width=4,
        height=4,
        step=16,
        encoding="rgb8",
        data=bytes([255, 0, 0] * 4 + [123] * 4) * 4,
    )
    scan_msg = SimpleNamespace(
        header=SimpleNamespace(stamp=stamp, frame_id="laser"),
        range_min=0.15,
        range_max=12.0,
        angle_min=-1.0,
        angle_increment=1.0,
        time_increment=0.01,
        scan_time=0.1,
        ranges=[float("inf"), 0.5],
        intensities=[],
    )
    update = Event()
    changed_controls = Event()
    predict_started, finish_predict = Event(), Event()
    first_raw_ready, raw_frames_ready = Event(), Event()
    controls = LiveControls(mode != "camera_off", True, mode != "ai_off", True, 3)
    semantic_enabled = mode in {
        "ai_off", "toggle_during_predict", "semantic", "semantic_error", "toggle_during_semantic",
    }
    seen: list = []
    fast_frames: list = []
    subscriptions: dict = {}
    submitted = []
    submit = live_ros._LatestCameraWorker.submit

    def on_submit(worker, job) -> None:
        submitted.append(job)
        submit(worker, job)

    monkeypatch.setattr(live_ros._LatestCameraWorker, "submit", on_submit)

    def on_camera(frame, jpeg, **metadata) -> None:
        seen.append((frame, jpeg, metadata))
        update.set()

    def on_preview(jpeg, **metadata) -> None:
        fast_frames.append((jpeg, metadata))
        if len(fast_frames) == 1:
            first_raw_ready.set()
        elif len(fast_frames) == 2:
            raw_frames_ready.set()

    def create_subscription(_type, topic, callback, qos) -> None:
        assert qos.depth == 1
        assert qos.history == "keep_last"
        assert qos.reliability == "best_effort"
        subscriptions[topic] = callback

    node = SimpleNamespace(create_subscription=create_subscription, destroy_node=lambda: None)
    ros = ModuleType("rclpy")
    qos = ModuleType("rclpy.qos")
    executors = ModuleType("rclpy.executors")
    messages = ModuleType("sensor_msgs.msg")
    ros.init = lambda args: None
    ros.try_shutdown = lambda: None
    ros.create_node = lambda _name: node
    qos.QoSProfile = SimpleNamespace
    qos.qos_profile_sensor_data = SimpleNamespace(
        history="keep_last", reliability="best_effort", durability="volatile"
    )
    executors.ExternalShutdownException = RuntimeError
    messages.Image = messages.LaserScan = object
    for module in (ros, qos, executors, messages):
        monkeypatch.setitem(sys.modules, module.__name__, module)

    def spin(_node) -> None:
        subscriptions["/scan"](scan_msg)
        subscriptions["/scan"](scan_msg)
        subscriptions["/image_raw"](image)
        if mode == "fast_during_predict":
            try:
                assert predict_started.wait(timeout=2.0)
                assert first_raw_ready.wait(timeout=2.0)
                next_stamp = SimpleNamespace(sec=42, nanosec=456)
                later_image = SimpleNamespace(**vars(image))
                later_image.header = SimpleNamespace(
                    stamp=next_stamp, frame_id="camera_optical_frame",
                )
                subscriptions["/image_raw"](later_image)
                assert raw_frames_ready.wait(timeout=2.0)
                assert seen == []
            finally:
                finish_predict.set()
            assert update.wait(timeout=2.0)
        elif mode in {"toggle_during_predict", "toggle_during_semantic"}:
            assert changed_controls.wait(timeout=2.0)
        elif mode != "camera_off":
            assert update.wait(timeout=2.0)
            if mode == "semantic":
                assert first_raw_ready.wait(timeout=2.0)

    ros.spin = spin

    def detect(frame, **_kwargs) -> list:
        nonlocal controls
        if mode == "fast_during_predict":
            predict_started.set()
            assert finish_predict.wait(timeout=3.0)
        if mode == "toggle_during_predict":
            controls = replace(controls, ai=False, revision=controls.revision + 1)
            changed_controls.set()
        assert tuple(frame[0, 0]) == (0, 0, 255)
        boxes = SimpleNamespace(
            xyxy=np.array([[0.5, 1.0, 3.5, 3.0]]),
            conf=np.array([0.75]),
            cls=np.array([0]),
        )
        return [SimpleNamespace(orig_shape=(4, 4), boxes=boxes, names={0: "box"})]

    loaded = []

    def segment(frame, **_kwargs) -> list:
        nonlocal controls
        if mode == "toggle_during_semantic":
            controls = replace(controls, ai=False, revision=controls.revision + 1)
            changed_controls.set()
        assert tuple(frame[0, 0]) == (0, 0, 255)
        mask = np.zeros((4, 4), dtype=np.int64)
        mask[:, :2] = 4
        if mode == "semantic_error":
            mask = mask[:, :2]
        return [SimpleNamespace(
            orig_shape=(4, 4),
            names={0: "other", 1: "wall", 2: "floor", 3: "road", 4: "sidewalk"},
            semantic_mask=SimpleNamespace(data=SimpleNamespace(
                cpu=lambda: SimpleNamespace(numpy=lambda: mask),
            )),
        )]

    def load_yolo(path, *, task="detect"):
        loaded.append((path, task))
        return SimpleNamespace(predict=segment if task == "semantic" else detect)

    monkeypatch.setattr(live_ros, "_load_yolo", load_yolo)
    weights = tmp_path / "best.pt"
    weights.write_bytes(b"test checkpoint")
    semantic_weights = tmp_path / "semantic.pt"
    semantic_weights.write_bytes(b"test semantic checkpoint")
    raw_scans = []
    publisher = SimpleNamespace(
        session_id="live",
        calibration_id="cal-v1",
        update_scan=raw_scans.append,
        update_camera=on_camera,
        update_preview=on_preview,
    )
    live_ros.run_ros(
        publisher, weights=weights, preview_width=2,
        semantic_weights=semantic_weights if semantic_enabled else None,
        preview_hz=15.0 if mode in {"fast_during_predict", "semantic"} else None,
        camera_controls=None if mode == "default" else lambda: controls,
    )

    assert len(raw_scans) == 2
    assert raw_scans[0].stamp_first_ray_ns == 42_000_000_123
    assert raw_scans[0].ranges_m == tuple(scan_msg.ranges) == (float("inf"), 0.5)
    assert raw_scans[0].time_increment_s == 0.01
    if mode == "camera_off":
        assert submitted == [] and loaded == [] and seen == []
        return
    if mode == "toggle_during_predict":
        assert loaded == [(weights.resolve(), "detect")]
        assert seen == []
        return
    if mode == "toggle_during_semantic":
        assert loaded == [(weights.resolve(), "detect"), (semantic_weights.resolve(), "semantic")]
        assert seen == []
        return

    frame, jpeg, metadata = seen[0]
    decoded = cv2.imdecode(np.frombuffer(jpeg, dtype=np.uint8), cv2.IMREAD_COLOR)
    assert decoded.shape[:2] == (2, 2)
    if mode == "semantic":
        assert loaded == [(weights.resolve(), "detect"), (semantic_weights.resolve(), "semantic")]
        assert metadata["semantic_status"] == "ready"
        assert metadata["semantic_classes"] == ("sidewalk",)
        raw, raw_metadata = fast_frames[0]
        assert raw != jpeg
        assert raw_metadata["stamp_ns"] == metadata["stamp_ns"]
        raw_image = cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_COLOR)
        assert int(raw_image[0, 0, 1]) < 10 < int(decoded[0, 0, 1])
    else:
        assert int(decoded[0, 0, 2]) > 200
    if mode == "semantic_error":
        assert metadata["semantic_status"] == "error"
        assert "semantic_classes" not in metadata
    if mode == "ai_off":
        assert frame is None and loaded == []
        assert metadata["control_revision"] == 3
        assert "semantic_status" not in metadata
        return
    assert frame.stamp_ns == metadata["stamp_ns"] == 42_000_000_123
    assert frame.frame_id == metadata["frame_id"]
    assert frame.camera_optical_frame == "camera_optical_frame"
    assert frame.calibration_id == "cal-v1"
    assert frame.image_size_px == (metadata["width"], metadata["height"]) == (4, 4)
    assert frame.detections[0].bbox_xyxy_px == (0.5, 1.0, 3.5, 3.0)
    assert frame.stamp_ns <= frame.inference_started_ns <= frame.inference_finished_ns
    if mode == "fast_during_predict":
        assert [entry["stamp_ns"] for _, entry in fast_frames] == [42_000_000_123, 42_000_000_456]
        assert all(entry["control_revision"] == 3 for _, entry in fast_frames)
    elif mode in {"semantic", "semantic_error"}:
        assert metadata["control_revision"] == 3
    else:
        assert "control_revision" not in metadata
