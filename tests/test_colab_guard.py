import json

import pytest

from yll.colab_guard import require_dataset_config, require_run_identity


def test_dataset_identity_rejects_different_or_missing_config():
    expected = {"splits": ["validation", "test"], "max_images_per_class": 400}
    require_dataset_config({"config": expected}, expected)
    with pytest.raises(ValueError):
        require_dataset_config({"config": {**expected, "max_images_per_class": 50}}, expected)
    with pytest.raises(ValueError):
        require_dataset_config({}, expected)


def test_run_identity_requires_matching_record(tmp_path):
    run = tmp_path / "run"
    identity = {"epochs": 100, "dataset_sha256": "a"}
    assert require_run_identity(run, identity) == identity
    assert json.loads((run / "yll_run_identity.json").read_text(encoding="utf-8")) == identity
    assert require_run_identity(run, identity) == identity
    with pytest.raises(ValueError):
        require_run_identity(run, {**identity, "epochs": 10})
    with pytest.raises(ValueError):
        require_run_identity(run, {**identity, "dataset_sha256": "b"})


def test_old_run_without_identity_is_not_assumed_safe(tmp_path):
    run = tmp_path / "old"
    (run / "weights").mkdir(parents=True)
    (run / "weights" / "last.pt").touch()
    with pytest.raises(ValueError):
        require_run_identity(run, {"epochs": 100})


def test_notebook_rejects_existing_dataset_with_different_config(tmp_path):
    from pathlib import Path

    repo = Path(__file__).resolve().parents[1]
    notebook = repo / "archive/notebooks/YLL_colab_train_obstacles.ipynb"
    nb = json.loads(notebook.read_text(encoding="utf-8"))
    source = "".join(nb["cells"][10]["source"])
    dataset = tmp_path / "datasets" / "oi_obstacles"
    dataset.mkdir(parents=True)
    (dataset / "manifest.json").write_text('{"config": {}}', encoding="utf-8")
    source = source.replace('"/content/datasets/oi_obstacles"', repr(str(dataset)))
    namespace = {
        "CUSTOM_DATA_YAML": None,
        "REPO_DIR": str(repo),
        "DATASET_CONFIG": "configs/datasets/openimages_obstacles.yaml",
        "SPLITS": ["validation", "test"],
        "MAX_IMAGES_PER_CLASS": 400,
        "DRIVE_ROOT": str(tmp_path / "drive"),
        "pathlib": __import__("pathlib"),
        "json": json,
    }
    with pytest.raises(ValueError, match="Dataset configuration"):
        exec(compile(source, "dataset_cell", "exec"), namespace)
