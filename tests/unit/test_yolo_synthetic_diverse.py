"""사전 외관 계열 분할 및 미검출 감사 시험."""

from __future__ import annotations

import copy
import hashlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from yll.config import load_yaml
from yll.training import TrainingConfig
from yll.yolo_synthetic_experiment import make_plan, plan_splits, run_experiment

CONFIG = Path(__file__).resolve().parents[2] / "configs" / "yolo_synthetic_diverse.yaml"


def training_config(c):
    return TrainingConfig(
        seed=c["seed"],
        epochs=c["epochs"],
        learning_rate=c["learning_rate"],
        l2=c["l2"],
        train_fraction=c["train_fraction"],
        validation_fraction=c["validation_fraction"],
    )


def test_appearance_groups_are_preset_and_have_both_ground_truth_types():
    c = load_yaml(CONFIG)
    plan = make_plan(c)
    split = plan_splits(plan, training_config(c), appearance_families=c["appearance_families"])
    assert len(plan) == 72
    expected_counts = {
        name: list(split.values()).count(name) for name in ("train", "validation", "test")
    }
    assert expected_counts == {"train": 42, "validation": 12, "test": 18}
    for family in {spec.physical_object_id for spec in plan}:
        scenes = [spec for spec in plan if spec.physical_object_id == family]
        assert len({split[spec.scene_id] for spec in scenes}) == 1
        labels = {
            spec.object_min_z_m < spec.robot_max_z_m and spec.object_max_z_m > spec.robot_min_z_m
            for spec in scenes
        }
        assert labels == {True, False}
    assert {spec.object_texture for spec in plan} == {
        "solid",
        "vertical_stripes",
        "horizontal_stripes",
        "checker",
        "speckle",
    }
    assert plan == make_plan(c)


def test_texture_background_pairs_cannot_cross_splits():
    c = copy.deepcopy(load_yaml(CONFIG))
    c["appearance_families"][-1]["object_texture"] = c["appearance_families"][0]["object_texture"]
    c["appearance_families"][-1]["background_pattern"] = c["appearance_families"][0][
        "background_pattern"
    ]
    with pytest.raises(ValueError, match="cannot span splits"):
        make_plan(c)


def test_frozen_plan_written_before_inference_and_misses_remain(tmp_path, monkeypatch):
    pytest.importorskip("numpy")
    pytest.importorskip("PIL")
    pytest.importorskip("torch")
    c = load_yaml(CONFIG)
    c["appearance_families"] = [c["appearance_families"][i] for i in (0, 1, 7, 8, 9, 10)]
    c["groups"] = 6
    c["object_palette"] = c["object_palette"][:6]
    c["scenarios"] = [c["scenarios"][0], c["scenarios"][-1]]
    model = tmp_path / "model.pt"
    model.write_bytes(b"synthetic test model")
    c["weights"] = str(model)
    c["weights_sha256"] = hashlib.sha256(model.read_bytes()).hexdigest()
    out = tmp_path / "run"

    class Tensor:
        def tolist(self):
            return []

    class EmptyYOLO:
        names = {0: "obstacle", 1: "person"}

        def __init__(self, path):
            assert Path(path).is_file()
            assert (out / "plan.json").is_file()

        def predict(self, **kwargs):
            boxes = SimpleNamespace(xyxy=Tensor(), conf=Tensor(), cls=Tensor())
            return [SimpleNamespace(boxes=boxes, names=self.names)]

    monkeypatch.setitem(
        sys.modules, "ultralytics", SimpleNamespace(YOLO=EmptyYOLO, __version__="test")
    )
    result = run_experiment(c, out)
    assert result["training"]["status"] == "not_trained"
    plan = json.loads((out / "plan.json").read_text(encoding="utf-8"))
    assert len(plan["scene_specs"]) == 12
    assert (
        hashlib.sha256((out / "plan.json").read_bytes()).hexdigest() == result["frozen_plan_sha256"]
    )
    assert sum(v["missed_ground_truth"] for v in result["counts_by_split"].values()) == 12
    assert not (out / "model.json").exists()
