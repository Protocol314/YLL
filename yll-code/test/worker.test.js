import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { createHash } from "node:crypto";
import worker from "../worker.js";

const root = new URL("../public/", import.meta.url);
const assets = { async fetch(req) {
  const path = new URL(req.url).pathname.slice(1);
  try { return new Response(await readFile(new URL(path, root))); }
  catch { return new Response("missing", { status: 404 }); }
} };
const call = (path) => worker.fetch(new Request(`https://yll-code.example${path}`), { ASSETS: assets });
const repo = JSON.parse(await readFile(new URL("data/repository.json", root), "utf8"));

test("공개 PNG 미리보기가 다운로드와 같은 Git 객체를 반환한다", async () => {
  const tree = repo.trees[repo.head];
  const folder = "results/summaries/bench/pi_20261214_dashboard";
  const screenshots = ["ai-on.png", "ai-off.png"].map((name) => `${folder}/${name}`);
  const files = screenshots.every((path) => Object.hasOwn(tree, path)) ? screenshots
    : Object.keys(tree).filter((path) => path.endsWith(".png")).slice(0, 1);
  assert.ok(files.length);
  for (const path of files) {
    const params = new URLSearchParams({ commit: repo.head, path });
    const preview = await call(`/api/image?${params}`);
    assert.equal(preview.status, 200);
    assert.equal(preview.headers.get("content-type"), "image/png");
    assert.equal(preview.headers.get("x-content-type-options"), "nosniff");
    assert.equal(preview.headers.get("content-disposition"), null);
    const download = await call(`/api/download?${params}`);
    assert.deepEqual(await preview.arrayBuffer(), await download.arrayBuffer());
  }
  assert.equal((await call(`/api/image?commit=${repo.head}&path=README.md`)).status, 415);
  assert.equal((await call(`/api/image?commit=${repo.head}&path=..%2FREADME.md`)).status, 400);
  assert.equal((await call(`/api/image?commit=${repo.head}&path=unknown.png`)).status, 404);
});

test("마지막 원격 추적 커밋과 전체 이력을 읽는다", async () => {
  const meta = await (await call("/api/meta")).json();
  assert.equal(meta.head, repo.head);
  const history = await (await call("/api/commits?offset=0")).json();
  assert.equal(history.total, repo.commits.length);
  assert.equal(history.commits[0].sha, repo.head);
  assert.equal((await call("/api/commits?offset=-1")).status, 400);
});

test("커밋별 트리와 과거 파일의 실제 Git blob이 연결된다", async () => {
  for (const commit of [repo.commits[0], repo.commits.at(-1)]) {
    const response = await call(`/api/tree?commit=${commit.sha}&path=`);
    assert.equal(response.status, 200);
    assert.ok((await response.json()).entries.length);
    const [path, expected] = Object.entries(repo.trees[commit.sha])[0];
    const download = await call(`/api/download?commit=${commit.sha}&path=${encodeURIComponent(path)}`);
    const bytes = Buffer.from(await download.arrayBuffer());
    const hash = createHash("sha1").update(`blob ${bytes.length}\0`).update(bytes).digest("hex");
    assert.equal(hash, expected.oid);
    assert.match(download.headers.get("content-disposition"), /^attachment;/);
  }
});

test("과거 학교 자료를 파일 목록과 다운로드에서 제외한다", async () => {
  const path = "간단 발표.md";
  assert.ok(repo.commits.every((commit) => commit.files.every((file) => file.path !== path)));
  assert.ok(Object.values(repo.trees).every((tree) => !Object.hasOwn(tree, path)));
  const archived = repo.commits.find((commit) => commit.sha.startsWith("39b2c53"));
  if (archived) {
    const response = await call(`/api/download?commit=${archived.sha}&path=${encodeURIComponent(path)}`);
    assert.equal(response.status, 404);
  }
});

test("텍스트와 바이너리 확인, 경로 및 직접 자산 접근 제한", async () => {
  const tree = repo.trees[repo.head];
  const textPath = Object.keys(tree).find((path) => path.endsWith(".py"));
  const binaryPath = Object.keys(tree).find((path) => path.endsWith(".png"));
  const blob = await (await call(`/api/blob?commit=${repo.head}&path=${encodeURIComponent(textPath)}`)).json();
  assert.equal(blob.encoding, "utf-8");
  assert.equal(typeof blob.text, "string");
  const binary = await (await call(`/api/blob?commit=${repo.head}&path=${encodeURIComponent(binaryPath)}`)).json();
  assert.equal(binary.encoding, "binary");
  assert.equal(binary.text, null);
  assert.equal((await call(`/api/blob?commit=${repo.head}&path=..%2FREADME.md`)).status, 400);
  assert.equal((await call(`/api/blob?commit=${repo.head}&path=x&path=y`)).status, 400);
  assert.equal((await call("/data/repository.json")).status, 404);
  assert.equal((await call("/api/meta")).headers.get("x-content-type-options"), "nosniff");
});
