from dataclasses import replace

import pytest

from yll.training import (
    TrainingConfig,
    TrainingExample,
    assert_no_group_leakage,
    score_model,
    split_examples,
    train_model,
)
from yll.types import BlindSpotType, FeatureLabel, FeatureVector


def examples():
    rows = []
    for group in range(10):
        for label in (False, True):
            vector = FeatureVector(
                sample_id=f"s{group}-{int(label)}",
                feature_order_version="v1",
                features={"confidence": 0.8 if label else 0.3, "range": None if group % 2 else 2.0},
                masks={"confidence": True, "range": group % 2 == 0},
                label=FeatureLabel(
                    is_true_hazard=label,
                    is_valid_association=None,
                    blind_spot_type=BlindSpotType.UNKNOWN,
                ),
            )
            rows.append(
                TrainingExample(f"session-{group}", f"scene-{group}", f"object-{group}", vector)
            )
    return rows


def config():
    return TrainingConfig(
        seed=42, epochs=100, learning_rate=0.2, l2=0.01, train_fraction=0.6, validation_fraction=0.2
    )


def train(rows):
    return train_model(
        rows,
        ("confidence", "range"),
        config(),
        git_commit="synthetic-test",
        git_dirty=True,
        license_notes="synthetic fixture",
    )


def test_reproducible_training_and_unmodified_decision_contract():
    rows = examples()
    model = train(rows)
    assert model == train(rows)
    assert not model["score_is_calibrated"]
    assert model["purpose"] == "research_only_no_safety_policy"
    assert model["environment"]["git_dirty"] is True
    assert model["metrics"]["test"]["tp"] + model["metrics"]["test"]["fn"] == 2
    assert score_model(model, rows[1].vector) > score_model(model, rows[0].vector)
    assert len(model["weights_sha256"]) == 64


def test_connected_groups_prevent_transitive_leakage():
    rows = examples()
    rows[2] = replace(rows[2], scene_id=rows[0].scene_id)
    rows[4] = replace(rows[4], physical_object_id=rows[2].physical_object_id)
    splits = split_examples(rows, config())
    assert_no_group_leakage(splits)
    ownership = {e.vector.sample_id: name for name, items in splits.items() for e in items}
    assert ownership[rows[0].vector.sample_id] == ownership[rows[2].vector.sample_id]
    assert ownership[rows[2].vector.sample_id] == ownership[rows[4].vector.sample_id]
    with pytest.raises(ValueError, match="scene_id"):
        assert_no_group_leakage({"train": [rows[0]], "validation": [rows[2]], "test": [rows[6]]})


def test_test_values_and_labels_do_not_affect_weights_or_threshold():
    rows = examples()
    initial = train(rows)
    test_ids = set(initial["splits"]["test"]["sample_ids"])
    altered = []
    for row in rows:
        if row.vector.sample_id in test_ids:
            v = row.vector
            v = replace(
                v,
                features={**v.features, "confidence": 0.999},
                label=replace(v.label, is_true_hazard=not v.label.is_true_hazard),
            )
            row = replace(row, vector=v)
        altered.append(row)
    new = train(altered)
    assert new["weights"] == initial["weights"]
    assert new["bias"] == initial["bias"]
    assert new["threshold"] == initial["threshold"]
    assert new["preprocessing"] == initial["preprocessing"]


def test_missing_labels_and_unseen_feature_version_rejected():
    rows = examples()
    rows[0] = replace(rows[0], vector=replace(rows[0].vector, label=None))
    with pytest.raises(ValueError, match="label"):
        train(rows)
    rows = examples()
    model = train(rows)
    with pytest.raises(ValueError, match="version"):
        score_model(model, replace(rows[0].vector, feature_order_version="v2"))


def test_fixed_splits_are_preserved_and_must_cover_samples_once():
    rows = examples()
    predefined = split_examples(rows, config())
    model = train_model(
        rows,
        ("confidence", "range"),
        config(),
        git_commit="synthetic-test",
        git_dirty=True,
        license_notes="synthetic fixture",
        preset_splits=predefined,
    )
    for name in ("train", "validation", "test"):
        assert set(model["splits"][name]["sample_ids"]) == {
            e.vector.sample_id for e in predefined[name]
        }
    invalid = {name: list(v) for name, v in predefined.items()}
    invalid["test"].append(invalid["train"][0])
    with pytest.raises(ValueError, match="exactly once"):
        train_model(
            rows,
            ("confidence", "range"),
            config(),
            git_commit="synthetic-test",
            git_dirty=True,
            license_notes="synthetic fixture",
            preset_splits=invalid,
        )
