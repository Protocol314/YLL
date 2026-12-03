"""합성 입력에서 학습 산출물까지 연결하는 회귀 시험."""

import json
from pathlib import Path

import pytest

from yll.config import load_yaml
from yll.synthetic_training import main, make_examples
from yll.training import TrainingConfig, score_model, train_model

CONFIG = Path(__file__).resolve().parents[2] / "configs" / "synthetic_training.yaml"


def test_synthetic_examples_include_independent_labels_and_missing_ranges():
    config = load_yaml(CONFIG)
    examples = make_examples(config)
    assert len(examples) == config["sessions"] * config["frames_per_session"]
    assert {e.vector.label.is_true_hazard for e in examples} == {True, False}
    assert any(e.vector.features["projected_nearest_range_m"] is None for e in examples)
    assert len({e.vector.sample_id for e in examples}) == len(examples)


def test_synthetic_train_artifact_and_group_splits_are_reproducible(tmp_path):
    first, second = tmp_path / "first.json", tmp_path / "second.json"
    assert main(["--config", str(CONFIG), "--out", str(first)]) == 0
    assert main(["--config", str(CONFIG), "--out", str(second)]) == 0
    one = json.loads(first.read_text(encoding="utf-8"))
    two = json.loads(second.read_text(encoding="utf-8"))
    assert one == two
    assert one["score_is_calibrated"] is False
    assert "synthetic only" in one["data_provenance"]
    assert "reuse scene templates" in one["synthetic_limitations"]
    assert len(one["source_sha256"]) > 0
    split = one["splits"]
    for field in ("session_ids", "scene_ids", "physical_object_ids"):
        train = set(split["train"][field])
        validation = set(split["validation"][field])
        test = set(split["test"][field])
        assert not (train & validation or train & test or validation & test)
    with pytest.raises(FileExistsError):
        main(["--config", str(CONFIG), "--out", str(first)])


def test_feature_version_checked_at_inference():
    config = load_yaml(CONFIG)
    examples = make_examples(config)
    settings = TrainingConfig(
        seed=config["seed"],
        epochs=config["epochs"],
        learning_rate=config["learning_rate"],
        l2=config["l2"],
        train_fraction=config["train_fraction"],
        validation_fraction=config["validation_fraction"],
    )
    artifact = train_model(
        examples,
        tuple(examples[0].vector.features),
        settings,
        git_commit="test",
        git_dirty=True,
        license_notes="synthetic",
    )
    assert 0 <= score_model(artifact, examples[0].vector) <= 1
    artifact["feature_order_version"] = "different"
    with pytest.raises(ValueError, match="version"):
        score_model(artifact, examples[0].vector)


def test_colab_notebook_cells_run_locally_with_workspace_paths(tmp_path):
    repo = CONFIG.parents[1]
    path = repo / "archive/notebooks/YLL_colab_synthetic_fusion_train.ipynb"
    notebook = json.loads(path.read_text(encoding="utf-8"))
    scope = {}
    for cell in notebook["cells"]:
        if cell["cell_type"] != "code":
            continue
        source = "".join(cell["source"])
        source = source.replace("'/content/YLL'", repr(str(repo)))
        source = source.replace(
            "'/content/yll_synthetic_model.json'", repr(str(tmp_path / "notebook-model.json"))
        )
        exec(compile(source, "synthetic_colab_cell", "exec"), scope)
    assert (tmp_path / "notebook-model.json").is_file()
