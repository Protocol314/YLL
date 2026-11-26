"""실제 YOLO가 미검출해도 합성 정답을 검출로 위조하지 않는지 확인한다."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from yll.config import load_yaml
from yll.training import TrainingConfig
from yll.yolo_synthetic_experiment import (
    assert_disjoint_image_hashes,
    make_plan,
    plan_splits,
    run_experiment,
)

CONFIG = Path(__file__).resolve().parents[2] / "configs" / "yolo_synthetic_experiment.yaml"


def _config():
    return load_yaml(CONFIG)


def _training_config(config):
    return TrainingConfig(
        seed=config["seed"],
        epochs=config["epochs"],
        learning_rate=config["learning_rate"],
        l2=config["l2"],
        train_fraction=config["train_fraction"],
        validation_fraction=config["validation_fraction"],
    )


def test_plan_splits_group_scenes_before_detection_and_are_deterministic():
    config = _config()
    specs = make_plan(config)
    splits = plan_splits(specs, _training_config(config))
    assert splits == plan_splits(make_plan(config), _training_config(config))
    assert len(splits) == config["groups"] * len(config["scenarios"])
    assert set(splits.values()) == {"train", "validation", "test"}
    for group in {s.physical_object_id for s in specs}:
        assert len({splits[s.scene_id] for s in specs if s.physical_object_id == group}) == 1


def test_same_image_bytes_in_multiple_splits_are_rejected():
    assert_disjoint_image_hashes([("abc", "train"), ("abc", "train"), ("def", "test")])
    with pytest.raises(ValueError, match="identical"):
        assert_disjoint_image_hashes([("abc", "train"), ("abc", "test")])


def test_empty_detector_does_not_create_pseudo_labels_or_a_model(tmp_path, monkeypatch):
    pytest.importorskip("numpy")
    pytest.importorskip("PIL")
    pytest.importorskip("torch")

    class EmptyTensor:
        def tolist(self):
            return []

    class FakeYOLO:
        names = {0: "obstacle", 1: "person"}

        def __init__(self, path):
            assert Path(path).is_file()

        def predict(self, *, source, **kwargs):
            assert source.shape == (480, 640, 3)
            assert source.flags.c_contiguous
            assert kwargs["rect"] is False
            boxes = SimpleNamespace(xyxy=EmptyTensor(), conf=EmptyTensor(), cls=EmptyTensor())
            return [SimpleNamespace(boxes=boxes, names=self.names)]

    monkeypatch.setitem(
        sys.modules, "ultralytics", SimpleNamespace(YOLO=FakeYOLO, __version__="test")
    )
    config = _config()
    weights = tmp_path / "weights.pt"
    weights.write_bytes(b"fake local weights")
    config["weights"] = str(weights)
    config["weights_sha256"] = hashlib.sha256(weights.read_bytes()).hexdigest()
    result = run_experiment(config, tmp_path / "run")
    assert result["training"]["status"] == "not_trained"
    assert "no YOLO detections" in result["training"]["reason"]
    assert not (tmp_path / "run" / "model.json").exists()
    logs = [
        json.loads(line)
        for line in (tmp_path / "run" / "scenes.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert len(logs) == config["groups"] * len(config["scenarios"])
    assert all(len(log["audit"]["gt_missed_ids"]) == 1 for log in logs)
    assert all(not log["labeled_features"] for log in logs)
    assert sum(x["missed_ground_truth"] for x in result["counts_by_split"].values()) == len(logs)


def test_mocked_detection_trains_fixed_splits_without_changing_rule_outputs(tmp_path, monkeypatch):
    np = pytest.importorskip("numpy")
    pytest.importorskip("PIL")
    pytest.importorskip("torch")
    config = _config()
    config["groups"] = 6
    config["scenarios"] = [config["scenarios"][0], config["scenarios"][-1]]
    wall = np.array(config["wall_rgb"][::-1])
    floor = np.array(config["floor_rgb"][::-1])

    class Tensor:
        def __init__(self, value):
            self.value = value

        def tolist(self):
            return self.value

    class FakeYOLO:
        names = {0: "obstacle", 1: "person"}

        def __init__(self, path):
            assert Path(path).is_file()

        def predict(self, *, source, **kwargs):
            mask = (~(source == wall).all(axis=2)) & (~(source == floor).all(axis=2))
            ys, xs = np.where(mask)
            box = [float(xs.min()), float(ys.min()), float(xs.max() + 1), float(ys.max() + 1)]
            boxes = SimpleNamespace(xyxy=Tensor([box]), conf=Tensor([0.9]), cls=Tensor([0]))
            return [SimpleNamespace(boxes=boxes, names=self.names)]

    monkeypatch.setitem(
        sys.modules, "ultralytics", SimpleNamespace(YOLO=FakeYOLO, __version__="test")
    )
    weights = tmp_path / "weights.pt"
    weights.write_bytes(b"fake local weights")
    config["weights"] = str(weights)
    config["weights_sha256"] = hashlib.sha256(weights.read_bytes()).hexdigest()
    result = run_experiment(config, tmp_path / "run")
    assert result["training"]["status"] == "trained_on_matched_synthetic_candidates_only"
    rows = [
        json.loads(line)
        for line in (tmp_path / "run" / "decisions.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert len(rows) == 12
    assert all(row["safety_decision_changed_by_model"] is False for row in rows)
    assert all(row["scored_rule_output"]["decision"] == row["rule_decision"] for row in rows)
