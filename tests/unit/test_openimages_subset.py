"""Open Images 부분집합 구성기 (네트워크 없이 가짜 fetch로 시험)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from yll.datasets import openimages as oi
from yll.exceptions import ConfigError

ROOT = Path(__file__).resolve().parents[2]
CLASSES = "LabelName,DisplayName\n/m/box,Box\n/m/chair,Chair\n/m/person,Person\n/m/cat,Cat\n"
HEADER = "ImageID,Source,LabelName,Confidence,XMin,XMax,YMin,YMax,IsOccluded,IsTruncated,IsGroupOf,IsDepiction,IsInside\n"  # noqa: E501
VALIDATION = HEADER + "".join(
    [
        "img_a,xclick,/m/box,1,0.1,0.3,0.5,0.9,0,0,0,0,0\n",
        "img_a,xclick,/m/person,1,0.5,0.9,0.0,1.0,0,0,0,0,0\n",
        "img_b,xclick,/m/chair,1,-0.1,0.4,0.2,1.2,0,0,0,0,0\n",  # 범위 밖 → 잘림
        "img_c,xclick,/m/box,1,0.0,1.0,0.0,1.0,0,0,1,0,0\n",  # 묶음 박스 → 이미지 제외
        "img_d,xclick,/m/chair,1,0.2,0.4,0.2,0.4,0,0,0,1,0\n",  # 그림 속 → 이미지 제외
        "img_e,xclick,/m/cat,1,0.2,0.4,0.2,0.4,0,0,0,0,0\n",  # 매핑 밖 클래스 → 배경 후보
        "img_f,xclick,/m/box,1,0.3,0.3,0.2,0.4,0,0,0,0,0\n",  # 면적 0
    ]
)
TEST = HEADER + "img_t,xclick,/m/box,1,0.1,0.2,0.1,0.2,0,0,0,0,0\n"


def _cfg(**overrides) -> oi.OpenImagesSubsetConfig:
    data = {
        "schema_version": 1,
        "names": ["obstacle", "person"],
        "class_map": {"Box": "obstacle", "Chair": "obstacle", "Person": "person"},
        "splits": ["validation", "test"],
        "max_images_per_class": 10,
        "background_fraction": 0.2,
        "val_fraction": 0.3,
        "seed": 7,
        "exclude_group_of": True,
        "exclude_depiction": True,
    }
    data.update(overrides)
    return oi.OpenImagesSubsetConfig.from_dict(data)


def _fake_fetch(calls: list[str]):
    files = {
        oi.CSV_URLS["classes"]: CLASSES,
        oi.CSV_URLS["validation"]: VALIDATION,
        oi.CSV_URLS["test"]: TEST,
    }

    def fetch(url: str, dest: Path) -> None:
        calls.append(url)
        dest.parent.mkdir(parents=True, exist_ok=True)
        if url in files:
            dest.write_text(files[url], encoding="utf-8")
        elif "img_b" in url:
            raise OSError("404 simulated")
        else:
            dest.write_bytes(b"\xff\xd8fake-jpeg")

    return fetch


def test_shipped_config_loads_and_names_exist_in_class_list():
    cfg = oi.load_config(ROOT / "configs/datasets/openimages_obstacles.yaml")
    assert cfg.names == ("obstacle", "person")
    assert cfg.class_map["Person"] == "person"
    assert cfg.splits == ("validation", "test")


def test_unknown_class_name_is_an_error_not_silently_dropped():
    with pytest.raises(ConfigError, match="Ball"):
        oi.resolve_label_map(_cfg(class_map={"Ball": "obstacle"}), {"/m/box": "Box"})


def test_class_map_target_must_be_declared():
    with pytest.raises(Exception, match="not in names"):
        _cfg(class_map={"Box": "wall"})


def test_split_is_stable_and_roughly_proportional():
    ids = [f"id{i:05d}" for i in range(4000)]
    parts = [oi.split_for(i, 42, 0.15) for i in ids]
    assert parts == [oi.split_for(i, 42, 0.15) for i in ids]
    assert 0.12 < parts.count("val") / len(ids) < 0.18


def test_yolo_lines_clip_and_drop_degenerate():
    b = oi.Box("x", "validation", "Chair", "obstacle", -0.1, 0.4, 0.2, 1.2)
    zero = oi.Box("x", "validation", "Box", "obstacle", 0.3, 0.3, 0.2, 0.4)
    assert oi.yolo_lines([b, zero], ("obstacle", "person")) == [
        "0 0.200000 0.600000 0.400000 0.800000"
    ]


def test_dry_run_counts_without_downloading_images(tmp_path):
    calls: list[str] = []
    summary = oi.build(
        _cfg(),
        tmp_path / "out",
        cache_dir=tmp_path / "cache",
        fetch=_fake_fetch(calls),
        dry_run=True,
    )
    assert summary["positive_images"] == 4  # a, b, f(면적0이어도 박스 있음), t
    assert summary["excluded_images"] == 2  # c(묶음), d(그림)
    assert summary["background_images"] == 1  # e (round(4*0.2/0.8)=1)
    assert not any("open-images-dataset" in u for u in calls)
    assert not (tmp_path / "out").exists()


def test_build_writes_yolo_dataset_and_manifest(tmp_path):
    calls: list[str] = []
    out = tmp_path / "out"
    manifest = oi.build(_cfg(), out, cache_dir=tmp_path / "cache", fetch=_fake_fetch(calls))
    assert manifest["download_failures"] == 1  # img_b 404
    assert manifest["kept_images"] == 4
    ids = (out / "image_ids.txt").read_text(encoding="utf-8").split()
    assert "validation/img_a" in ids and "test/img_t" in ids and "validation/img_e" in ids
    assert not any("img_b" in i for i in ids)
    label_a = next(out.glob("labels/*/img_a.txt")).read_text(encoding="utf-8").splitlines()
    assert sorted(line.split()[0] for line in label_a) == ["0", "1"]
    assert next(out.glob("labels/*/img_e.txt")).read_text(encoding="utf-8") == ""  # 배경
    assert any(u.endswith("/test/img_t.jpg") for u in calls)  # 원본 분할 경로로 요청
    data_yaml = (out / "data.yaml").read_text(encoding="utf-8")
    assert "names:\n  0: obstacle\n  1: person\n" in data_yaml
    saved = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    assert saved["sources"]["validation"]["sha256"] and "CC BY" in saved["license"]


def test_existing_output_is_not_overwritten_without_resume(tmp_path):
    out = tmp_path / "out"
    oi.build(_cfg(), out, cache_dir=tmp_path / "cache", fetch=_fake_fetch([]))
    with pytest.raises(FileExistsError):
        oi.build(_cfg(), out, cache_dir=tmp_path / "cache", fetch=_fake_fetch([]))
    again = oi.build(_cfg(), out, cache_dir=tmp_path / "cache", fetch=_fake_fetch([]), resume=True)
    assert again["kept_images"] == 4


def test_selection_is_deterministic_for_a_seed(tmp_path):
    a = oi.build(_cfg(), tmp_path / "a", cache_dir=tmp_path / "c", fetch=_fake_fetch([]))
    b = oi.build(_cfg(), tmp_path / "b", cache_dir=tmp_path / "c", fetch=_fake_fetch([]))
    assert a["image_ids_sha256"] == b["image_ids_sha256"]
