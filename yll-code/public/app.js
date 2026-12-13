import { canRenderMarkdown, markdownBody } from "./markdown.js";

// All repository content is inserted as text or safe, locally-created nodes.
const $ = (id) => document.getElementById(id);
const view = $("view"), loading = $("loading"), error = $("error");
const state = { meta: null, routeNumber: 0, displayedText: null };
const h = (tag, className, text) => {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== undefined && text !== null) element.textContent = String(text);
  return element;
};
const text = (value, fallback = "—") => value === null || value === undefined || value === "" ? fallback : String(value);
const encoded = (params) => new URLSearchParams(params).toString();
const route = (name, params = {}) => `#/${name}?${encoded(params)}`;
function link(label, href, className) { const a = h("a", className, label); a.href = href; return a; }
function button(label, handler, className = "button") { const b = h("button", className, label); b.type = "button"; b.addEventListener("click", handler); return b; }
function dateLabel(value) {
  const d = new Date(value); return Number.isNaN(d.getTime()) ? text(value) : new Intl.DateTimeFormat("ko-KR", {year:"numeric",month:"short",day:"numeric",hour:"2-digit",minute:"2-digit"}).format(d);
}
function sizeLabel(n) { return !Number.isFinite(n) ? "" : n < 1024 ? `${n} B` : n < 1048576 ? `${(n/1024).toFixed(1)} KB` : `${(n/1048576).toFixed(1)} MB`; }
function fail(message) { error.hidden = false; error.textContent = message; }
async function api(name, params = {}) {
  const response = await fetch(`/api/${name}?${encoded(params)}`, {headers:{Accept:"application/json"}});
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.json();
}
function toolbar() { return h("div", "toolbar"); }
function crumb(commit, path, isFile = false) {
  const nav = h("nav", "breadcrumbs"); nav.setAttribute("aria-label", "파일 경로");
  nav.append(link("YLL", route("tree", {commit}), "crumb-root"));
  const parts = path ? path.split("/") : [];
  parts.forEach((part, i) => {
    nav.append(h("span", "sep", "/"));
    if (i === parts.length - 1) nav.append(h("strong", "", part));
    else nav.append(link(part, route("tree", {commit,path:parts.slice(0,i+1).join("/")})));
  });
  return nav;
}
function panelHeader(leftText, rightText) {
  const el = h("div", "panel-header"); el.append(h("strong", "", leftText), h("span", "muted", rightText)); return el;
}
function setTab(isHistory) {
  $("tab-code").classList.toggle("active", !isHistory);
  $("tab-commits").classList.toggle("active", isHistory);
}
function commitId(record) { return text(record.short_sha || record.sha?.slice(0, 7), "—"); }
function authorLabel(value) { return typeof value === "object" && value ? text(value.name) : text(value); }
function showTree(data, readme) {
  const commit = data.commit || state.meta.head, path = data.path || "";
  view.append(crumb(commit,path));
  const bar = toolbar(), left = h("div","toolbar-left"), right = h("div","toolbar-right");
  left.append(h("span","pill",`⑂ ${text(state.meta.default_branch,"main")}`), h("span","toolbar-note",`기준 ${commit.slice(0,7)}`));
  right.append(link(`◷ ${text(state.meta.commit_count)} commits`,route("commits"),"button")); bar.append(left,right); view.append(bar);
  const panel = h("div","panel"); panel.append(panelHeader(path || "저장소 파일",`${(data.entries || []).length}개 항목`));
  const list = h("ul","file-list");
  if (path) { const li=h("li","file-row"), icon=h("span","file-icon folder","↰"), parent=path.split("/").slice(0,-1).join("/"); li.append(icon,link("상위 폴더",route("tree",{commit,path:parent})),h("span","file-size","")); list.append(li); }
  for (const entry of data.entries || []) {
    const li=h("li","file-row"), isDir=entry.type === "tree", icon=h("span",`file-icon${isDir?" folder":""}`,isDir?"▣":"◇");
    li.append(icon,link(text(entry.name),route(isDir?"tree":"blob",{commit,path:entry.path})),h("span","file-size",sizeLabel(entry.size)));
    list.append(li);
  }
  if (!(data.entries || []).length) { const li=h("li","empty","이 폴더는 비어 있습니다.");list.append(li); }
  panel.append(list);view.append(panel);
  if (canRenderMarkdown(readme)) {
    const readmePanel = h("section", "panel readme-panel");
    const header = h("div", "panel-header");
    header.append(h("strong", "", "README.md"), link("파일 보기", route("blob", {commit,path:readme.path}), "button"));
    readmePanel.append(header, markdownBody(readme));
    view.append(readmePanel);
  }
}

// The tokenizer never interprets a source line as HTML. It emits text nodes and spans.
const keywords = new Set(("and as assert async await break class continue def del elif else except False finally for from global if import in is lambda None nonlocal not or pass raise return True try while with yield match case type let const var function return if else for while do switch case break continue class extends new this super throw try catch finally async await import export default from of in typeof instanceof void delete true false null undefined interface enum public private static readonly package func struct interface map range defer go chan select const var class public private protected static void int float double bool auto namespace using include template typename return if else elif fi then do done for while function echo set local export true false null None True False self").split(/\s+/));
function language(path) {
  const name=path.split("/").pop().toLowerCase(), ext=name.includes(".")?name.split(".").pop():"";
  const types={py:"Python",js:"JavaScript",mjs:"JavaScript",cjs:"JavaScript",ts:"TypeScript",tsx:"TypeScript",jsx:"JavaScript",json:"JSON",jsonl:"JSON",ipynb:"JSON",yaml:"YAML",yml:"YAML",toml:"TOML",sh:"Shell",bash:"Shell",ps1:"PowerShell",html:"HTML",xml:"XML",svg:"XML",css:"CSS",md:"Markdown",c:"C",h:"C",cpp:"C++",hpp:"C++",rs:"Rust",go:"Go",sql:"SQL"};
  return types[ext] || (name === "dockerfile" ? "Dockerfile" : "텍스트");
}
function syntaxLine(line, lang, lexState) {
  const fragment=document.createDocumentFragment();
  if (lang === "텍스트") { fragment.append(document.createTextNode(line)); return fragment; }
  if (lang === "Markdown" && /^\s{0,3}#{1,6}\s/.test(line)) { fragment.append(h("span","tok-markup",line)); return fragment; }
  if (lang === "Python" && lexState.triple) {
    const end=line.indexOf(lexState.triple);
    if (end === -1) { fragment.append(h("span","tok-string",line)); return fragment; }
    fragment.append(h("span","tok-string",line.slice(0,end+3)));
    lexState.triple=null;
    fragment.append(syntaxLine(line.slice(end+3),lang,lexState));
    return fragment;
  }
  const hashComment = ["Python","Shell","PowerShell","YAML","TOML","Dockerfile"].includes(lang);
  const dashComment = lang === "SQL";
  const slashComment = ["JavaScript","TypeScript","C","C++","Rust","Go","CSS"].includes(lang);
  const regex = /(?:"""|''')|(?:"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`)|(?:#[^\n]*|\/\/[^\n]*|--[^\n]*|<!--.*?-->)|\b(?:0x[0-9a-fA-F]+|\d+(?:\.\d+)?)\b|\b[A-Za-z_$][\w$]*\b|<\/?[A-Za-z][^>]*>/g;
  let position=0, match;
  while ((match=regex.exec(line)) !== null) {
    const token=match[0], start=match.index;
    if(start>position)fragment.append(document.createTextNode(line.slice(position,start)));
    if (lang === "Python" && (token === '"""' || token === "'''")) {
      const end=line.indexOf(token,regex.lastIndex);
      if (end === -1) { fragment.append(h("span","tok-string",line.slice(start))); lexState.triple=token; return fragment; }
      fragment.append(h("span","tok-string",line.slice(start,end+3)));
      regex.lastIndex=end+3;position=regex.lastIndex;continue;
    }
    let cls="";
    if (/^["'`]/.test(token)) cls="tok-string";
    else if ((token.startsWith("#") && hashComment)||(token.startsWith("//") && slashComment)||(token.startsWith("--") && dashComment)||token.startsWith("<!--")) cls="tok-comment";
    else if (/^(?:#|\/\/|--)/.test(token)) {
      // A comment marker belonging to another language must not swallow the line.
      fragment.append(document.createTextNode(token)); position=regex.lastIndex; continue;
    } else if (/^(?:0x[0-9a-f]+|\d)/i.test(token)) cls="tok-number";
    else if (token.startsWith("<") && ["HTML","XML"].includes(lang)) cls="tok-markup";
    else if (keywords.has(token)) cls="tok-keyword";
    else if (/^\s*\(/.test(line.slice(regex.lastIndex))) cls="tok-function";
    else if (["JSON","YAML","TOML"].includes(lang) && /^\s*[:=]/.test(line.slice(regex.lastIndex))) cls="tok-key";
    if(cls){const span=h("span",cls,token);fragment.append(span);}else fragment.append(document.createTextNode(token));
    position=regex.lastIndex;
  }
  if(position<line.length)fragment.append(document.createTextNode(line.slice(position)));
  return fragment;
}
function downloadLink(commit,path) { const a=link("다운로드",`/api/download?${encoded({commit,path})}`,"button"); a.setAttribute("download",path.split("/").pop()); return a; }
async function copyText(value, buttonElement) {
  try { await navigator.clipboard.writeText(value); buttonElement.textContent="복사 완료"; }
  catch (_) { buttonElement.textContent="복사 실패"; }
  setTimeout(()=>{buttonElement.textContent="코드 복사";},2000);
}
function showBlob(data) {
  const commit=data.commit || state.meta.head, path=data.path || "", lang=language(path);
  view.append(crumb(commit,path,true));
  const panel=h("div","panel"), head=h("div","panel-header file-head"), left=h("div"), actions=h("div","file-actions");
  left.append(h("strong","file-name",path.split("/").pop()),h("div","file-meta",`${lang} · ${sizeLabel(data.size)} · ${commit.slice(0,7)}`));
  if(data.encoding === "utf-8" && typeof data.text === "string") { const copy=button("코드 복사",()=>copyText(data.text,copy)); actions.append(copy); }
  const preview = canRenderMarkdown(data) ? markdownBody(data) : null;
  const source = h("div");
  if (preview) {
    source.hidden = true;
    const toggle = button("원문 보기", () => {
      if (!source.hasChildNodes()) showSource(source, data, lang);
      preview.hidden = !preview.hidden;
      source.hidden = !preview.hidden;
      toggle.textContent = preview.hidden ? "미리보기" : "원문 보기";
    });
    actions.append(toggle);
  }
  actions.append(downloadLink(commit,path)); head.append(left,actions);panel.append(head);
  if (preview) panel.append(preview, source);
  else if (data.encoding === "utf-8" && typeof data.text === "string") showSource(panel, data, lang);
  else if (/\.png$/i.test(path) && data.size <= 8 * 1024 * 1024) {
    const image = h("img");
    image.alt = path.split("/").pop();
    image.addEventListener("error", () => image.replaceWith(h("div", "notice", "이미지를 미리 볼 수 없습니다. 다운로드하여 확인하세요.")), {once: true});
    image.src = `/api/image?${encoded({commit,path})}`;
    const figure = h("figure", "image-preview");
    figure.append(image);
    panel.append(figure);
  } else panel.append(h("div","notice","이 파일은 바이너리이거나 텍스트로 표시할 수 없습니다. 다운로드하여 확인하세요."));
  view.append(panel);
}
function showSource(panel, data, lang) {
    const wrap=h("div","code-wrap"), table=h("table","code-table"), body=h("tbody"); table.setAttribute("aria-label","소스 코드");
    const lines=data.text.split("\n"), encoder=new TextEncoder(), ranges=[];
    let first=0, used=0;
    for (let i=0;i<lines.length;i++) {
      const bytes=encoder.encode(lines[i]).length+1;
      if(i>first && (used+bytes>80000 || i-first>=500)){ranges.push([first,i]);first=i;used=0;}
      used+=bytes;
    }
    ranges.push([first,lines.length]);
    const navigation=h("div","pagination"), info=h("span","toolbar-note"), previous=button("이전 코드 페이지",()=>draw(page-1)), next=button("다음 코드 페이지",()=>draw(page+1));
    let page=0;
    function draw(index) {
      page=index;const [from,to]=ranges[page], batch=document.createDocumentFragment(), lexState={triple:null};
      // Earlier Python pages may end inside a multiline string. Carry the tokenizer state.
      if(lang === "Python") for(let i=0;i<from;i++) syntaxLine(lines[i],lang,lexState);
      for(let i=from;i<to;i++) {
        const line=lines[i].endsWith("\r")?lines[i].slice(0,-1):lines[i],tr=h("tr","line"),num=h("td","line-number",i+1),cell=h("td","code-cell");
        num.setAttribute("aria-hidden","true");
        if(line.length>8000)cell.textContent=line;else cell.append(syntaxLine(line,lang,lexState));
        tr.append(num,cell);batch.append(tr);
      }
      body.replaceChildren(batch);previous.disabled=page===0;next.disabled=page===ranges.length-1;
      info.textContent=`${page+1} / ${ranges.length} 페이지 · ${from+1}–${to}행 / 전체 ${lines.length}행`;
    }
    table.append(body);wrap.append(table);panel.append(wrap);
    navigation.append(previous,info,next);if(ranges.length>1)panel.append(navigation);draw(0);
}
function historyHeading(title,subtitle) { const d=h("div","history-header");d.append(h("h2","section-title",title),h("p","section-subtitle",subtitle));return d; }
function showCommits(data) {
  view.append(historyHeading("커밋 내역",`선택한 기록 ${text(data.total,state.meta.commit_count)}개 · 최신순`));
  const panel=h("div","panel"), entries=data.commits || [];
  if(!entries.length)panel.append(h("div","empty","표시할 커밋이 없습니다."));
  for(const item of entries) {
    const row=h("article","commit-row"), body=h("div"), commitLink=route("commit",{sha:item.sha});
    body.append(link(text(item.subject,"제목 없음"),commitLink,"commit-title"),h("div","commit-meta",`${authorLabel(item.author)} · ${dateLabel(item.date)}`));
    row.append(h("span","commit-mark","●"),body,link(commitId(item),commitLink,"sha"));panel.append(row);
  }
  view.append(panel);
  const offset=Number(data.offset)||0, pageSize=Number(data.limit)||entries.length||20, pages=h("div","pagination");
  if(offset>0)pages.append(link("이전",route("commits",{offset:Math.max(0,offset-pageSize)}),"button"));
  if(offset+entries.length<Number(data.total))pages.append(link("다음",route("commits",{offset:offset+entries.length}),"button"));
  if(pages.childNodes.length)view.append(pages);
}
function showCommit(data) {
  const bar=toolbar();bar.append(link("커밋 내역",route("commits"),"button"),link("이 커밋의 파일 보기",route("tree",{commit:data.sha}),"button"));view.append(bar);
  const panel=h("div","panel"), detail=h("div","commit-detail");detail.append(h("h2","",text(data.subject,"제목 없음")),h("p","commit-meta",`${authorLabel(data.author)} · ${dateLabel(data.date)} · ${text(data.sha)}`));
  if(data.body)detail.append(h("pre","commit-body",data.body));panel.append(detail);
  panel.append(panelHeader("변경된 파일",`${(data.files || []).length}개`));
  const list=h("ul","changed-list");for(const file of data.files || []) {const li=h("li"),status=text(file.status),target=status.startsWith("D") && data.parents?.length ? data.parents[0] : data.sha;li.append(h("span","change-status",status),link(text(file.path),route("blob",{commit:target,path:file.path})));list.append(li);}
  if(!(data.files || []).length)list.append(h("li","muted","변경된 파일 정보가 없습니다."));panel.append(list);view.append(panel);
}
async function render() {
  const current=++state.routeNumber, raw=location.hash.replace(/^#\/?/,""), [nameRaw,query=""]=raw.split("?",2), name=nameRaw || "tree", params=new URLSearchParams(query);
  error.hidden=true;error.textContent="";view.replaceChildren();loading.hidden=false;setTab(name === "commits" || name === "commit");
  try {
    let data, readme;
    const commit = params.get("commit") || state.meta.head;
    const path = params.get("path") || "";
    if (name === "tree" && !path) {
      [data, readme] = await Promise.all([
        api("tree", {commit,path}), api("blob", {commit,path:"README.md"}).catch(() => null),
      ]);
    }
    else if(name === "tree" || name === "blob") data=await api(name,{commit,path});
    else if(name === "commits") data=await api("commits",{offset:params.get("offset") || "0"});
    else if(name === "commit") data=await api("commit",{sha:params.get("sha") || ""});
    else throw new Error("unknown route");
    if(current!==state.routeNumber)return;
    loading.hidden=true;
    if(name === "tree")showTree(data,readme);else if(name === "blob")showBlob(data);else if(name === "commits")showCommits(data);else showCommit(data);
    const section = params.get("section");
    if (section) [...view.querySelectorAll("[data-section]")].find((element) => element.dataset.section === section)?.scrollIntoView();
  } catch (_) { if(current===state.routeNumber){loading.hidden=true;fail("요청한 기록을 불러올 수 없습니다. 경로 또는 커밋을 확인해 주세요.");} }
}
async function start() {
  try {state.meta=await api("meta");$("description").textContent=text(state.meta.description,"YOLO · LiDAR · Lightweight AI 융합 연구");$("head-label").textContent=text(state.meta.head).slice(0,12);$("commit-count").textContent=text(state.meta.commit_count);await render();}
  catch (_){loading.hidden=true;fail("저장소 데이터를 불러올 수 없습니다. 잠시 후 다시 시도해 주세요.");}
}
window.addEventListener("hashchange",()=>{if(state.meta)render();});
start();
