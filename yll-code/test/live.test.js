import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { createHash } from "node:crypto";

const base = process.env.YLL_CODE_URL;
if (!base) throw new Error("YLL_CODE_URL is required");
const repo = JSON.parse(await readFile(new URL("../public/data/repository.json", import.meta.url), "utf8"));
const get = (path) => fetch(new URL(path, base));

test("배포된 스냅샷과 커밋 기록", async () => {
  const meta = await (await get("/api/meta")).json();
  assert.equal(meta.head, repo.head);
  assert.equal(meta.commit_count, repo.commits.length);
  const history = await (await get("/api/commits?offset=0")).json();
  assert.deepEqual(history.commits.map((item) => item.sha), repo.commits.map((item) => item.sha));
  assert.equal((await get("/data/repository.json")).status, 404);
});

test("배포된 텍스트와 이미지 파일 다운로드의 Git 해시", async () => {
  const tree = repo.trees[repo.head];
  for (const path of ["README.md", Object.keys(tree).find((name) => name.endsWith(".png"))]) {
    const res = await get(`/api/download?commit=${repo.head}&path=${encodeURIComponent(path)}`);
    assert.equal(res.status, 200);
    const bytes = Buffer.from(await res.arrayBuffer());
    const hash = createHash("sha1").update(`blob ${bytes.length}\0`).update(bytes).digest("hex");
    assert.equal(hash, tree[path].oid);
  }
});

test("Markdown 파서와 순서도·AI ON/OFF PNG 인라인 응답", async () => {
  const index = await get("/");
  assert.equal(index.status, 200);
  assert.match(await index.text(), /<script src="\/app\.js" type="module">/);
  assert.equal((await get("/vendor/marked.js")).status, 200);
  const folder = "results/summaries/bench/pi_20261214_dashboard";
  const images = ["docs/diagrams/yll-system-architecture.png", `${folder}/ai-on.png`, `${folder}/ai-off.png`];
  const tree = repo.trees[repo.head];
  const readme = await get(`/api/blob?${new URLSearchParams({ commit: repo.head, path: "README.md" })}`);
  assert.equal(readme.status, 200);
  const { text } = await readme.json();
  for (const path of images.filter((image) => text.includes(`](${image})`))) {
    assert.ok(Object.hasOwn(tree, path));
    const params = new URLSearchParams({ commit: repo.head, path });
    const preview = await get(`/api/image?${params}`);
    assert.equal(preview.status, 200);
    assert.equal(preview.headers.get("content-type"), "image/png");
    assert.equal(preview.headers.get("content-disposition"), null);
    const bytes = Buffer.from(await preview.arrayBuffer());
    const hash = createHash("sha1").update(`blob ${bytes.length}\0`).update(bytes).digest("hex");
    assert.equal(hash, tree[path].oid);
  }
});
