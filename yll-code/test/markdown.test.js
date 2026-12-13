import assert from "node:assert/strict";
import test from "node:test";
import { canRenderMarkdown, markdownUrl } from "../public/markdown.js";

const location = { commit: "a".repeat(40), path: "docs/README.md" };

test("본문 링크와 PNG 경로는 현재 파일의 커밋을 유지한다", () => {
  assert.equal(markdownUrl("../README.md#소개", location),
    `#/blob?commit=${location.commit}&path=README.md&section=%EC%86%8C%EA%B0%9C`);
  assert.equal(markdownUrl("#소개", location),
    `#/blob?commit=${location.commit}&path=docs%2FREADME.md&section=%EC%86%8C%EA%B0%9C`);
  assert.equal(markdownUrl("../results/", location), `#/tree?commit=${location.commit}&path=results`);
  assert.equal(markdownUrl("../results/ai-on.png", location, true),
    `/api/image?commit=${location.commit}&path=results%2Fai-on.png`);
});

test("실행 가능한 URL과 허용되지 않은 이미지 출처를 거부한다", () => {
  for (const target of ["JaVaScRiPt:example", "javascript&#58;example", "data:text/html,example", "file:///x", "https://user@host.invalid/", "https://example.invalid\\x"]) {
    assert.equal(markdownUrl(target, location), null);
  }
  assert.equal(markdownUrl("https://img.shields.io/badge/test", location, true), "https://img.shields.io/badge/test");
  assert.equal(markdownUrl("https://img.shields.io.evil.invalid/badge/test", location, true), null);
  assert.equal(markdownUrl("../results/file.svg", location, true), null);
  assert.equal(markdownUrl("https://github.com/Protocol314/YLL", location), "https://github.com/Protocol314/YLL");
});

test("미리보기에는 크기가 제한된 Markdown 텍스트를 사용한다", () => {
  assert.equal(canRenderMarkdown({ ...location, encoding: "utf-8", text: "# YLL" }), true);
  assert.equal(canRenderMarkdown({ ...location, encoding: "utf-8", text: "x".repeat(150_001) }), false);
  assert.equal(canRenderMarkdown({ ...location, encoding: "binary", text: "# YLL" }), false);
});
