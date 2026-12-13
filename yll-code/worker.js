const SECURITY = {
  "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' https://img.shields.io; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'",
  "X-Content-Type-Options": "nosniff",
  "X-Frame-Options": "DENY",
  "Referrer-Policy": "no-referrer",
  "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
};
const json = (value, status = 200) => new Response(JSON.stringify(value), {
  status, headers: { ...SECURITY, "Content-Type": "application/json; charset=utf-8" },
});
const pngSignature = [137, 80, 78, 71, 13, 10, 26, 10];

function param(url, name, maximum = 2048) {
  const values = url.searchParams.getAll(name);
  if (values.length !== 1 || values[0].length > maximum || /[\u0000-\u001f\u007f]/.test(values[0])) return null;
  return values[0];
}

async function getAsset(env, url, path) {
  return env.ASSETS.fetch(new Request(new URL(path, url.origin), { method: "GET" }));
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (request.method !== "GET") return json({ error: "허용되지 않는 요청입니다." }, 405);
    if (url.pathname.startsWith("/data/")) return json({ error: "찾을 수 없습니다." }, 404);
    if (!url.pathname.startsWith("/api/")) {
      const response = await env.ASSETS.fetch(request);
      const headers = new Headers(response.headers);
      for (const [key, value] of Object.entries(SECURITY)) headers.set(key, value);
      return new Response(response.body, { status: response.status, headers });
    }
    if (url.href.length > 4096) return json({ error: "요청이 너무 깁니다." }, 400);
    try {
      const asset = await getAsset(env, url, "/data/repository.json");
      if (!asset.ok) return json({ error: "저장소 데이터를 사용할 수 없습니다." }, 503);
      const repo = await asset.json();
      if (url.pathname === "/api/meta") {
        return json({ name: repo.name, description: repo.description, default_branch: repo.default_branch,
                      head: repo.head, commit_count: repo.commit_count });
      }
      if (url.pathname === "/api/commits") {
        const rawOffset = url.searchParams.has("offset") ? param(url, "offset", 6) : "0";
        if (rawOffset === null || !/^[0-9]{1,6}$/.test(rawOffset)) return json({ error: "잘못된 요청입니다." }, 400);
        const offset = Number(rawOffset);
        return json({ commits: repo.commits.slice(offset, offset + 50), total: repo.commit_count, offset });
      }
      const sha = param(url, url.pathname === "/api/commit" ? "sha" : "commit", 40);
      if (!sha || !/^[0-9a-f]{40}$/.test(sha) || !Object.hasOwn(repo.trees, sha)) {
        return json({ error: "커밋을 찾을 수 없습니다." }, 404);
      }
      if (url.pathname === "/api/commit") {
        const item = repo.commits.find((entry) => entry.sha === sha);
        return item ? json(item) : json({ error: "커밋을 찾을 수 없습니다." }, 404);
      }
      const path = param(url, "path");
      if (path === null || path.startsWith("/") || path.split("/").some((part) => part === "." || part === "..")) {
        return json({ error: "잘못된 경로입니다." }, 400);
      }
      const tree = repo.trees[sha];
      if (url.pathname === "/api/tree") {
        const prefix = path ? path.replace(/\/$/, "") + "/" : "";
        const children = new Map();
        for (const [file, meta] of Object.entries(tree)) {
          if (!file.startsWith(prefix)) continue;
          const tail = file.slice(prefix.length);
          const slash = tail.indexOf("/");
          const name = slash < 0 ? tail : tail.slice(0, slash);
          if (!name) continue;
          const item = { name, path: prefix + name, type: slash < 0 ? "blob" : "tree" };
          if (slash < 0) item.size = meta.size;
          children.set(name, item);
        }
        if (path && children.size === 0) return json({ error: "폴더를 찾을 수 없습니다." }, 404);
        const entries = [...children.values()].sort((a, b) => a.type === b.type ? a.name.localeCompare(b.name) : a.type === "tree" ? -1 : 1);
        return json({ commit: sha, path, entries });
      }
      if (!["/api/blob", "/api/download", "/api/image"].includes(url.pathname) || !Object.hasOwn(tree, path)) {
        return json({ error: "파일을 찾을 수 없습니다." }, 404);
      }
      const meta = tree[path];
      if (!/^[0-9a-f]{40}$/.test(meta.oid)) return json({ error: "잘못된 데이터입니다." }, 500);
      if (url.pathname === "/api/image" && (!/\.png$/i.test(path) || meta.size > 8 * 1024 * 1024)) {
        return json({ error: "미리보기를 지원하는 PNG가 아닙니다." }, 415);
      }
      const data = await getAsset(env, url, `/data/blobs/${meta.oid}.bin`);
      if (!data.ok) return json({ error: "파일을 사용할 수 없습니다." }, 503);
      if (url.pathname === "/api/download") {
        const basename = path.split("/").pop();
        const encoded = encodeURIComponent(basename).replace(/[!'()*]/g, (c) => `%${c.charCodeAt(0).toString(16).toUpperCase()}`);
        return new Response(data.body, { headers: { ...SECURITY, "Content-Type": "application/octet-stream",
          "Content-Disposition": `attachment; filename="download"; filename*=UTF-8''${encoded}` } });
      }
      const buffer = await data.arrayBuffer();
      if (url.pathname === "/api/image") {
        const bytes = new Uint8Array(buffer);
        if (bytes.length !== meta.size || !pngSignature.every((byte, i) => bytes[i] === byte)) {
          return json({ error: "유효한 PNG가 아닙니다." }, 415);
        }
        return new Response(buffer, { headers: { ...SECURITY, "Content-Type": "image/png" } });
      }
      let content = null;
      try {
        const decoded = new TextDecoder("utf-8", { fatal: true }).decode(buffer);
        if (!decoded.includes("\u0000")) content = decoded;
      } catch { /* Binary files remain downloadable. */ }
      return json({ commit: sha, path, text: content, encoding: content === null ? "binary" : "utf-8", size: meta.size });
    } catch {
      return json({ error: "저장소 데이터를 불러올 수 없습니다." }, 500);
    }
  },
};
