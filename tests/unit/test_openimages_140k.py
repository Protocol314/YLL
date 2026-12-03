import csv
import hashlib
import json
import urllib.request
from io import BytesIO
from pathlib import Path
from urllib.error import HTTPError
from zipfile import ZipFile

import pytest
import yaml

from yll.datasets.openimages import load_config
from yll.datasets.openimages_140k import _targets, plan_images

ROOT = Path(__file__).resolve().parents[2]
CLASS_MAP = {"Box": "obstacle", "Chair": "obstacle", "Person": "person"}
COLUMNS = ("ImageID", "LabelName", "XMin", "XMax", "YMin", "YMax", "IsGroupOf", "IsDepiction")


def _split(image_id):
    interval = int(hashlib.sha256(f"42:{image_id}".encode()).hexdigest()[:8], 16)
    return "val" if interval / 2**32 < 0.15 else "train"


def _write(path, rows):
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(COLUMNS)
        writer.writerows(rows)


@pytest.fixture
def source(tmp_path):
    classes = tmp_path / "classes.csv"
    classes.write_text(
        "LabelName,DisplayName\na,Box\nb,Chair\nc,Person\nd,Unmapped\n",
        encoding="utf-8",
    )
    ids = {"train": [], "val": []}
    index = 0
    while min(map(len, ids.values())) < 110:
        image_id = f"{index:016x}"
        ids[_split(image_id)].append(image_id)
        index += 1
    coords = ("0", "1", "0.25", "0.75")
    rows = []
    for values in ids.values():
        for label, start, end in (("a", 0, 30), ("b", 30, 60), ("c", 60, 90), ("d", 90, 106)):
            for image_id in values[start:end]:
                row = (image_id, label, *coords, "0", "0")
                rows.extend((row, row))
        rows.append((values[106], "a", *coords, "1", "0"))
        rows.append((values[107], "b", *coords, "0", "1"))
        rows.append((values[107], "c", *coords, "0", "0"))
        rows.append((values[108], "a", "nan", "1", "0", "1", "0", "0"))
        rows.append((values[109], "b", "0", "0", "0", "1", "0", "0"))
    annotations = tmp_path / "boxes.csv"
    _write(annotations, rows)
    return annotations, classes, rows, ids


def test_plan_has_exact_targets_distinct_splits_and_reserved_candidates(source):
    annotations, classes, rows, ids = source
    plan = plan_images(annotations, classes, CLASS_MAP, total_images=80)
    assert plan["targets"] == {
        "train_positive": 65,
        "val_positive": 11,
        "train_background": 3,
        "val_background": 1,
    }
    assert plan["eligible"] == {
        "train_positive": 90,
        "val_positive": 90,
        "train_background": 16,
        "val_background": 16,
    }
    assert plan["excluded_marked_images"] == 4
    assert plan["excluded_invalid_only_images"] == 4
    seen = set()
    for bucket, entries in plan["buckets"].items():
        split, kind = bucket.split("_")
        quota = plan["targets"][bucket]
        assert len(entries) == quota + (quota + 19) // 20
        for image_id, label in entries:
            assert image_id not in seen
            assert _split(image_id) == split
            assert image_id not in ids[split][106:]
            seen.add(image_id)
            if kind == "positive":
                cls = int(image_id in ids[split][60:90])
                assert label == f"{cls} 0.500000 0.500000 1.000000 0.500000\n"
            else:
                assert label == ""
    for split in ("train", "val"):
        first_each_source = plan["buckets"][f"{split}_positive"][:3]
        for group, (image_id, _) in enumerate(first_each_source):
            assert image_id in ids[split][30 * group : 30 * (group + 1)]
    _write(annotations, reversed(rows))
    assert plan_images(annotations, classes, CLASS_MAP, total_images=80) == plan


def test_plan_fails_before_download_when_candidate_quota_is_impossible(source):
    annotations, classes, _, _ = source
    with pytest.raises(ValueError, match="not enough Open Images candidates for train_positive"):
        plan_images(annotations, classes, CLASS_MAP, total_images=400)


def test_plan_rejects_unsafe_csv_image_id(source):
    annotations, classes, rows, _ = source
    _write(annotations, [("../unsafe", *rows[0][1:]), *rows])
    with pytest.raises(ValueError, match="invalid Open Images image ID"):
        plan_images(annotations, classes, CLASS_MAP, total_images=80)


def test_140k_target_counts():
    assert _targets(140_000) == {
        "train_positive": 113_050,
        "val_positive": 19_950,
        "train_background": 5_950,
        "val_background": 1_050,
    }


def test_colab_archive_resumes_and_uses_reserve(source, tmp_path, monkeypatch):
    image = pytest.importorskip("PIL.Image")
    annotations, classes, _, _ = source
    notebook = ROOT / "notebooks/YLL_colab_openimages_140k_dataset.ipynb"
    cells = ["".join(cell["source"]) for cell in json.loads(notebook.read_text("utf-8"))["cells"]
             if cell["cell_type"] == "code"]
    planner = ROOT / "src/yll/datasets/openimages_140k.py"
    assert cells[1] == planner.read_text("utf-8").rstrip()
    jpeg = BytesIO()
    image.new("RGB", (32, 24), "gray").save(jpeg, format="JPEG")
    jpeg = jpeg.getvalue()
    fetched = []
    missing = set()
    interruption = set()

    def open_fixture(request, *, timeout):
        url = request.full_url
        name = url.rsplit("/", 1)[-1]
        fetched.append(name)
        if name in interruption:
            raise RuntimeError("test session interrupted")
        if name in missing:
            raise HTTPError(url, 404, "missing test image", None, None)
        if name.endswith(".jpg"):
            payload = jpeg
        else:
            payload = (classes if "class-descriptions" in name else annotations).read_bytes()
        response = BytesIO(payload)
        response.headers = {"Content-Length": str(len(payload))}
        return response

    monkeypatch.setattr(urllib.request, "urlopen", open_fixture)
    configuration = cells[0].replace("from google.colab import drive", "")
    configuration = configuration.replace('drive.mount("/content/drive")', "")
    out = tmp_path / "drive/datasets/yll_140k.zip"
    work = out.parent / "yll_140k_work"

    def runtime():
        scope = {}
        exec(configuration, scope)
        expected_map = load_config(ROOT / "configs/datasets/openimages_obstacles.yaml").class_map
        assert scope["CLASS_MAP"] == expected_map
        scope.update(OUT=out, WORK=work, TARGET_IMAGES=80, SHARD_SIZE=8, CLASS_MAP=CLASS_MAP)
        exec(cells[1], scope)
        exec(cells[2], scope)
        return scope

    scope = runtime()
    rows = scope["plan"]["buckets"]["train_positive"]
    missing.add(rows[0][0] + ".jpg")
    interruption.add(rows[8][0] + ".jpg")
    with pytest.raises(RuntimeError, match="test session interrupted"):
        exec(cells[3], scope)
    assert len(list(work.glob("*.zip"))) == 1
    assert not out.exists()

    interruption.clear()
    fetched.clear()
    scope = runtime()
    exec(cells[3], scope)
    exec(cells[4], scope)
    assert missing.isdisjoint(fetched)
    assert all(name.endswith(".jpg") for name in fetched)
    with ZipFile(out) as archive:
        assert archive.testzip() is None
        assert yaml.safe_load(archive.read("data.yaml"))["names"] == {0: "obstacle", 1: "person"}
        manifest = json.loads(archive.read("manifest.json"))
        assert manifest["images_per_part"] == {"train": 68, "val": 12}
        assert len(archive.namelist()) == 163
    fetched.clear()
    scope = runtime()
    exec(cells[3], scope)
    exec(cells[4], scope)
    assert fetched == []
