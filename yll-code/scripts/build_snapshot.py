"""마지막 원격 추적 커밋의 Git 객체만 정적 열람 데이터로 복제한다."""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "yll-code" / "public" / "data"


def git(*args: str) -> bytes:
    return subprocess.run(
        ["git", *args], cwd=ROOT, stdout=subprocess.PIPE, check=True
    ).stdout


def decode(value: bytes) -> str:
    return value.decode("utf-8")


def public_path(path: str) -> bool:
    name = path.rsplit("/", 1)[-1]
    return (
        name != "간단 발표.md"
        and Path(name).suffix.lower() not in {".doc", ".docx", ".hwp", ".hwpx", ".ppt", ".pptx"}
        and not (path.startswith("docs/") and "_REPORT_" in name)
    )


def build(ref: str) -> None:
    head = decode(git("rev-parse", "--verify", f"{ref}^{{commit}}").strip())
    commits = decode(git("rev-list", "--topo-order", head)).splitlines()
    records = []
    trees: dict[str, dict[str, dict[str, object]]] = {}
    blobs: set[str] = set()
    for sha in commits:
        fields = git("show", "-s", "--format=%H%x00%P%x00%an%x00%aI%x00%s%x00%b", sha)
        parts = fields.rstrip(b"\n").split(b"\0", 5)
        commit, parents, author, date, subject, body = map(decode, parts)
        changes = git(
            "diff-tree", "--root", "--no-commit-id", "--name-status", "--no-renames",
            "-r", "-z", sha
        ).split(b"\0")
        files = [
            {"status": decode(changes[i]), "path": path}
            for i in range(0, len(changes) - 1, 2)
            if public_path(path := decode(changes[i + 1]))
        ]
        records.append({"sha": commit, "short_sha": commit[:7], "parents": parents.split(),
                        "author": author, "date": date, "subject": subject, "body": body,
                        "files": files})
        tree: dict[str, dict[str, object]] = {}
        for entry in git("ls-tree", "-r", "-l", "-z", "--full-tree", sha).split(b"\0"):
            if not entry:
                continue
            info, raw_path = entry.split(b"\t", 1)
            path = decode(raw_path)
            if not public_path(path):
                continue
            mode, kind, blob, size = info.split()
            if kind != b"blob":
                raise ValueError(f"Unsupported Git object {decode(kind)} in commit {sha}")
            oid = decode(blob)
            blobs.add(oid)
            tree[path] = {"oid": oid, "size": int(size), "mode": decode(mode)}
        trees[sha] = tree

    blob_dir = DATA / "blobs"
    blob_dir.mkdir(parents=True, exist_ok=True)
    # Batch mode avoids platform-dependent filename quoting and reads Git objects, not worktree.
    query = b"".join(oid.encode("ascii") + b"\n" for oid in sorted(blobs))
    packed = subprocess.run(["git", "cat-file", "--batch"], cwd=ROOT, input=query,
                            stdout=subprocess.PIPE, check=True).stdout
    pos = 0
    for oid in sorted(blobs):
        end = packed.index(b"\n", pos)
        header = packed[pos:end].split()
        if len(header) != 3 or header[0].decode("ascii") != oid or header[1] != b"blob":
            raise ValueError("Unexpected Git object batch header")
        size = int(header[2])
        start = end + 1
        contents = packed[start:start + size]
        if len(contents) != size or packed[start + size:start + size + 1] != b"\n":
            raise ValueError("Incomplete Git object batch")
        (blob_dir / f"{oid}.bin").write_bytes(contents)
        pos = start + size + 1

    manifest = {"name": "YLL", "description": "YOLO · LiDAR · Lightweight AI 연구 저장소",
                "default_branch": "main", "head": head, "commit_count": len(records),
                "commits": records, "trees": trees}
    (DATA / "repository.json").write_text(
        json.dumps(manifest, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )
    for asset in blob_dir.glob("*.bin"):
        if asset.stem not in blobs:
            asset.unlink()
    print(f"기준 커밋: {head}\n커밋 {len(records)}개, 고유 파일 객체 {len(blobs)}개")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--ref", default="origin/main", help="스냅샷을 만들 Git 커밋 또는 ref")
    args = parser.parse_args()
    build(args.ref)
