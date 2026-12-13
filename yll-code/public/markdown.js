import { lexer } from "./vendor/marked.js";

const repositoryOrigin = "https://repository.invalid";
const badgeOrigin = "https://img.shields.io";
const markdownLimit = 150_000;
const entities = { amp: "&", apos: "'", gt: ">", lt: "<", nbsp: "\u00a0", quot: '"' };

function decodeEntities(text) {
  return text.replace(/&(#x[0-9a-f]+|#\d+|amp|apos|gt|lt|nbsp|quot);/gi, (original, reference) => {
    const key = reference.toLowerCase();
    if (key[0] !== "#") return entities[key] ?? original;
    const hex = key.startsWith("#x");
    const value = Number.parseInt(key.slice(hex ? 2 : 1), hex ? 16 : 10);
    return value > 0 && value <= 0x10ffff && (value < 0xd800 || value > 0xdfff)
      ? String.fromCodePoint(value) : "\ufffd";
  });
}

export function markdownUrl(reference, { commit, path }, image = false) {
  if (typeof reference !== "string" || reference.length > 2048) return null;
  const cleaned = decodeEntities(reference).trim();
  if (!cleaned || /[\\\x00-\x1f\x7f]/.test(cleaned)) return null;
  try {
    const base = new URL(`/${path.split("/").map(encodeURIComponent).join("/")}`, repositoryOrigin);
    const url = new URL(cleaned, base);
    if (!["http:", "https:"].includes(url.protocol) || url.username || url.password) return null;
    if (url.origin !== repositoryOrigin) {
      return !image || url.origin === badgeOrigin ? url.href : null;
    }
    const target = decodeURIComponent(url.pathname.slice(1));
    if (/[\\\x00-\x1f\x7f]/.test(target)) return null;
    const params = new URLSearchParams({ commit, path: target.replace(/\/$/, "") });
    if (image) return /\.png$/i.test(target) ? `/api/image?${params}` : null;
    if (url.hash) params.set("section", decodeURIComponent(url.hash.slice(1)));
    return `#/${!target || target.endsWith("/") ? "tree" : "blob"}?${params}`;
  } catch {
    return null;
  }
}

export function canRenderMarkdown(data) {
  return data?.encoding === "utf-8" && /\.md$/i.test(data.path)
    && typeof data.text === "string" && data.text.length <= markdownLimit;
}

const make = (tag, ...children) => {
  const node = document.createElement(tag);
  node.append(...children);
  return node;
};

function headingId(text, ids) {
  const base = text.toLowerCase().trim().replace(/[^\p{L}\p{M}\p{N}_\-\s]/gu, "").replace(/\s/g, "-") || "section";
  let id = base;
  for (let suffix = 1; ids.has(id); suffix++) id = `${base}-${suffix}`;
  ids.add(id);
  return id;
}

function renderTable(token, render) {
  const body = make("tbody");
  for (const row of token.rows) body.append(make("tr", ...row.map((cell) => make("td", render(cell.tokens)))));
  const header = token.header.map((cell) => {
    const element = make("th", render(cell.tokens));
    element.scope = "col";
    return element;
  });
  const container = make("div", make("table", make("thead", make("tr", ...header)), body));
  container.className = "markdown-table";
  return container;
}

function renderToken(token, data, ids, render) {
  switch (token.type) {
    case "space": return null;
    case "heading": {
      const heading = make(`h${Math.min(token.depth + 1, 6)}`, render(token.tokens));
      heading.dataset.section = headingId(heading.textContent, ids);
      return heading;
    }
    case "paragraph": return make("p", render(token.tokens));
    case "blockquote": return make("blockquote", render(token.tokens));
    case "strong": return make("strong", render(token.tokens));
    case "em": return make("em", render(token.tokens));
    case "del": return make("del", render(token.tokens));
    case "br": return make("br");
    case "hr": return make("hr");
    case "codespan": return make("code", token.text);
    case "code": return make("pre", make("code", token.text));
    case "list": {
      const list = make(token.ordered ? "ol" : "ul");
      if (token.ordered && Number.isSafeInteger(token.start)) list.start = token.start;
      for (const item of token.items) list.append(make("li", render(item.tokens)));
      return list;
    }
    case "table": return renderTable(token, render);
    case "link": {
      const children = render(token.tokens);
      const href = markdownUrl(token.href, data);
      if (!href) return children;
      const link = make("a", children);
      link.href = href;
      return link;
    }
    case "image": {
      const src = markdownUrl(token.href, data, true);
      const alt = decodeEntities(token.text);
      if (!src) return alt;
      const image = make("img");
      image.alt = alt;
      image.loading = "lazy";
      image.decoding = "async";
      image.referrerPolicy = "no-referrer";
      image.src = src;
      return image;
    }
    case "text":
    case "escape": return token.tokens ? render(token.tokens) : decodeEntities(token.text);
    default: return token.raw || "";
  }
}

export function markdownBody(data) {
  const ids = new Set();
  const render = (tokens) => {
    const fragment = document.createDocumentFragment();
    for (const token of tokens) {
      const node = renderToken(token, data, ids, render);
      if (node !== null) fragment.append(node);
    }
    return fragment;
  };
  const body = make("article", render(lexer(data.text, { gfm: true })));
  body.className = "markdown-body";
  return body;
}
