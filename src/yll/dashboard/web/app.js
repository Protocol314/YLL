"use strict";

const $ = (id) => document.getElementById(id);
const token = new URLSearchParams(location.hash.slice(1)).get("token") || "";
const state = { session: null, frame: null, timer: null, request: 0, index: 0, busy: false, verificationId: null };
const labels = { camera_only: "영상 단독", lidar_only: "LiDAR 단독", confirmed_fused: "융합", ambiguous: "대응 불확실", stale: "오래된 관측", WARNING: "경고", UNKNOWN: "판단 미확정", CLEAR_IN_TESTED_AREA: "검사 영역 내 특이사항 없음" };
const reasonLabels = { NO_VALID_LIDAR_ASSOCIATION: "유효한 LiDAR 대응 없음", BACKGROUND_AMBIGUITY: "배경 반사 가능성", STALE: "관측 시각 경과", MISSING_TRANSFORM: "변환 정보 없음", VALID_LIDAR_OBSTACLE: "유효한 LiDAR 근거리 장애물" };
const safeText = (value, fallback = "—") => value === null || value === undefined || value === "" ? fallback : String(value);
const finite = (value) => typeof value === "number" && Number.isFinite(value);
function setText(id, value) { $(id).textContent = safeText(value); }
function node(tag, text, cls) { const el = document.createElement(tag); if (text !== undefined) el.textContent = text; if (cls) el.className = cls; return el; }
function showError(message) { const el = $("notice"); el.textContent = message; el.classList.add("error"); }
function showNotice(message) {
  const notice = $("notice");
  notice.classList.remove("error");
  if (notice.textContent !== message) notice.textContent = message;
}
async function getJson(path) {
  const response = await fetch(path, { headers: { "X-YLL-Token": token }, cache: "no-store" });
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.json();
}
function setEnabled(enabled) { for (const id of ["play", "previous", "next", "timeline"]) $(id).disabled = !enabled; }
function stop() { if (state.timer) clearInterval(state.timer); state.timer = null; $("play-icon").textContent = "▶"; $("play-label").textContent = "재생"; $("play").setAttribute("aria-label", "재생"); }
function timestamp(value) { return value === null || value === undefined ? "미제공" : `${String(value)} ns`; }
function displayRange(object) {
  if (finite(object.measured_range_m)) return [`${object.measured_range_m.toFixed(2)} m`, "합성 LiDAR 관측 거리"];
  if (finite(object.estimated_range_m)) return [`${object.estimated_range_m.toFixed(2)} m`, "추정 거리"];
  return ["거리 미확정", "출처: UNKNOWN"];
}
function renderObjects(frame) {
  const objects = Array.isArray(frame.fusion?.objects) ? frame.fusion.objects : [];
  const body = $("objects-body"); body.replaceChildren();
  setText("object-count", `${objects.length}개`);
  if (!objects.length) { const tr = node("tr"); const td = node("td", "이 장면에 표시할 융합 객체가 없습니다."); td.colSpan = 4; tr.append(td); body.append(tr); return; }
  for (const object of objects) {
    const tr = node("tr"), who = node("td"), decision = node("td"), distance = node("td", undefined, "range"), reason = node("td", undefined, "reason");
    who.append(node("span", safeText(object.class_name, "객체"), "object-name"), node("span", labels[object.status] || safeText(object.status), "state"));
    const verdict = object.decision === "UNKNOWN" ? "판단 미확정" : (labels[object.decision] || safeText(object.decision));
    decision.textContent = verdict;
    const [rangeText, source] = displayRange(object); distance.append(document.createTextNode(rangeText), node("small", source));
    if (object.status === "camera_only" && !finite(object.bearing_laser_rad)) {
      distance.append(node("small", "LiDAR 방향 미확정"));
    }
    const reasons = Array.isArray(object.reason_codes) ? object.reason_codes.map((value) => reasonLabels[value] || String(value)) : [];
    const age = finite(object.observation_age_ms) ? `관측 경과 ${object.observation_age_ms.toFixed(1)} ms` : "";
    reason.textContent = [...reasons, age].filter(Boolean).join(" · ") || "—";
    tr.append(who, decision, distance, reason); body.append(tr);
  }
}
function renderCamera(camera, verification) {
  const wrap = $("camera-wrap"), img = $("camera-image"), svg = $("boxes"); svg.replaceChildren();
  const fixtureBoxes = verification && camera?.detection_source === "synthetic_fixture";
  img.alt = fixtureBoxes ? "LiDAR 스캔 평면 아래의 낮은 장애물과 모의 박스"
    : verification ? "0.8 m 장애물이 있는 검증용 합성 영상" : "합성 카메라 장면과 YOLO 검출 영역";
  const detections = (!verification || fixtureBoxes) && Array.isArray(camera?.detections)
    ? camera.detections : [];
  setText("camera-model", verification ? "YOLO 추론 미실행" : camera?.model_id || "모델 정보 미제공");
  const detectionSummary = fixtureBoxes ? `모의 박스 ${detections.length}개`
    : verification ? "검증용 합성 영상" : `검출 ${detections.length}개`;
  setText("detection-count", detectionSummary);
  const width = camera?.width, height = camera?.height;
  const uri = camera?.image_data_uri;
  if (typeof uri !== "string" || !/^data:image\/png;base64,[A-Za-z0-9+/=]+$/.test(uri) || !finite(width) || !finite(height) || width <= 0 || height <= 0) {
    img.removeAttribute("src"); wrap.classList.remove("has-image"); return;
  }
  img.src = uri; wrap.classList.add("has-image");
  svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
  for (const detection of detections) {
    const box = detection.bbox_xyxy_px;
    if (!Array.isArray(box) || box.length !== 4 || !box.every(finite)) continue;
    const [x1,y1,x2,y2] = box;
    if (x2 <= x1 || y2 <= y1) continue;
    const rect = document.createElementNS("http://www.w3.org/2000/svg", "rect");
    for (const [key, value] of Object.entries({ x: x1, y: y1, width: x2-x1, height: y2-y1, fill: "none", stroke: "#ffffff", "stroke-width": Math.max(2, width/350) })) rect.setAttribute(key, value);
    if (fixtureBoxes) {
      rect.setAttribute("class", "fixture-box");
      rect.setAttribute("stroke-dasharray", "8 4");
    }
    const label = fixtureBoxes ? "모의 박스"
      : `${safeText(detection.class_name, "객체")} ${finite(detection.confidence) ? Math.round(detection.confidence*100)+"%" : ""}`;
    const title = document.createElementNS("http://www.w3.org/2000/svg", "title"); title.textContent = label; rect.append(title); svg.append(rect);
    const text = document.createElementNS("http://www.w3.org/2000/svg", "text"); text.setAttribute("x", String(x1+3)); text.setAttribute("y", String(Math.max(14,y1-5))); text.setAttribute("font-size", String(Math.max(14,width/48))); text.setAttribute("font-weight", "bold"); text.setAttribute("fill", "#fff"); text.setAttribute("paint-order", "stroke"); text.setAttribute("stroke", "#000"); text.setAttribute("stroke-width", "3"); text.textContent = label; svg.append(text);
  }
}
function renderLidar(lidar) {
  const canvas = $("lidar-plot"), bounds = canvas.getBoundingClientRect(), ratio = window.devicePixelRatio || 1;
  if (!bounds.width || !bounds.height) return;
  canvas.width = Math.round(bounds.width*ratio); canvas.height = Math.round(bounds.height*ratio);
  const ctx = canvas.getContext("2d"); ctx.scale(ratio,ratio);
  const w = bounds.width, h = bounds.height, cx = w/2, cy = h/2, radius = Math.max(1,Math.min(w,h)*0.39);
  ctx.strokeStyle = "#3d3d3d"; ctx.lineWidth = 1;
  for (let i=1;i<=4;i++) { ctx.beginPath(); ctx.arc(cx,cy,radius*i/4,0,Math.PI*2); ctx.stroke(); }
  ctx.beginPath(); ctx.moveTo(cx-radius,cy); ctx.lineTo(cx+radius,cy); ctx.moveTo(cx,cy-radius); ctx.lineTo(cx,cy+radius); ctx.stroke();
  const max = finite(lidar?.range_max_m) && lidar.range_max_m>0 ? lidar.range_max_m : null;
  if (max && Array.isArray(lidar.rays)) {
    ctx.fillStyle = "#f0f0f0";
    for (const ray of lidar.rays) { if (!ray.valid || !finite(ray.range_m) || !finite(ray.angle_rad) || ray.range_m < 0 || ray.range_m > max) continue; const r=radius*ray.range_m/max, x=cx-Math.sin(ray.angle_rad)*r, y=cy-Math.cos(ray.angle_rad)*r; ctx.beginPath(); ctx.arc(x,y,2.1,0,Math.PI*2); ctx.fill(); }
    ctx.fillStyle="#aaa"; ctx.font="12px Arial"; ctx.fillText(`${max.toFixed(1)} m`,cx+7,cy-radius+12);
  }
  ctx.fillStyle="#fff"; ctx.beginPath(); ctx.arc(cx,cy,3.5,0,Math.PI*2); ctx.fill();
  setText("lidar-count", `유효 ${safeText(lidar?.valid_count)} / 전체 ${safeText(lidar?.ray_count)}`);
}
const riskStates = new Map([
  ["WARNING", { label: "경고", style: "risk-warning" }],
  ["OBSERVATION_UNKNOWN", { label: "관측 미확정", style: "risk-unknown" }],
  ["OBSERVED", { label: "유효 반사 있음", style: "risk-observed" }],
]);

function formatAngle(angle) {
  if (angle === 0) return "0°";
  const formatted = Math.abs(angle).toLocaleString("ko-KR", { maximumFractionDigits: 2 });
  return `${angle > 0 ? "+" : "−"}${formatted}°`;
}

function renderRiskSectors(risk) {
  const strip = $("risk-strip");
  const body = $("risk-sectors-body");
  strip.replaceChildren();
  body.replaceChildren();
  const sectors = Array.isArray(risk?.sectors) ? [...risk.sectors] : [];
  $("risk-view").hidden = sectors.length === 0;
  $("risk-empty").hidden = sectors.length > 0;
  setText("risk-frame", sectors.length ? safeText(risk.frame_id, "LiDAR") : "합성 재생");
  if (!sectors.length) {
    setText("risk-empty", "이 장면의 각도별 관측을 불러올 수 없습니다.");
    return;
  }

  const count = { "risk-warning": 0, "risk-unknown": 0, "risk-observed": 0 };
  // Display positive bearings on the left, as in the LiDAR plot.
  sectors.sort((a, b) => b.start_deg - a.start_deg);
  for (const sector of sectors) {
    const status = riskStates.get(sector.state) ?? riskStates.get("OBSERVATION_UNKNOWN");
    count[status.style] += 1;
    const bounds = `${formatAngle(sector.start_deg)} ~ ${formatAngle(sector.end_deg)}`;
    const segment = node("span", undefined, status.style);
    segment.title = `${bounds} · ${status.label}`;
    strip.append(segment);

    const row = node("tr");
    const angle = node("th", bounds, "risk-angle");
    angle.scope = "row";
    const indicator = node("span", undefined, `risk-swatch ${status.style}`);
    indicator.setAttribute("aria-hidden", "true");
    const verdict = node("td");
    verdict.append(indicator, document.createTextNode(status.label));
    const evidence = [];
    const sectorWarnings = sector.warning_ids?.length ?? 0;
    const sectorUnknowns = sector.unknown_ids?.length ?? 0;
    if (sectorWarnings) evidence.push(`방향이 확인된 경고 ${sectorWarnings}건`);
    if (sectorUnknowns) evidence.push(`판단 미확정 ${sectorUnknowns}건`);
    if (sector.valid_ray_count === 0) evidence.push("유효 광선 없음");
    if (evidence.length) verdict.append(node("small", evidence.join(" · "), "risk-evidence"));
    const observations = node("td", safeText(sector.valid_ray_count), "risk-ray-count");
    const nearest = finite(sector.min_observed_range_m)
      ? `${sector.min_observed_range_m.toFixed(2)} m`
      : "미확정";
    row.append(angle, verdict, observations, node("td", nearest, "risk-distance"));
    body.append(row);
  }
  for (const [name, num] of Object.entries(count)) setText(`${name}-count`, `${num}구간`);
  const warnings = risk.unlocated_warning_ids?.length ?? 0;
  const unknowns = risk.unlocated_unknown_ids?.length ?? 0;
  setText("risk-unlocated-warning", `${warnings}건`);
  setText("risk-unlocated-unknown", `${unknowns}건`);
  $("risk-unlocated").classList.toggle("has-warning", warnings > 0);
}

const isVerification = (frame) => frame?.data_kind === "synthetic_verification";

function render(frame) {
  const verification = isVerification(frame);
  const fixtureBoxes = verification && frame.camera?.detection_source === "synthetic_fixture";
  state.frame = frame;
  if (!verification) {
    state.index = frame.index;
    $("timeline").value = String(frame.index);
  }
  const verificationLabel = $("scene-select").selectedOptions[0]?.textContent;
  setText("scene-source", verification ? verificationLabel : "합성 장면 재생");
  const sceneDescription = fixtureBoxes ? "LiDAR 스캔 평면 아래 장애물의 영상 경고를 확인합니다."
    : verification ? "근거리 LiDAR 경고와 무반사 구간을 확인합니다."
    : "저장된 YOLO 검출과 규칙 기반 융합 결과를 표시합니다.";
  setText("scene-description", sceneDescription);
  setText("camera-detector-heading", fixtureBoxes ? "· 모의 박스" : verification ? "· 검증용" : "+ YOLO");
  setText("decision-source", fixtureBoxes ? "합성 영상·LiDAR 규칙 판단"
    : verification ? "합성 LiDAR 규칙 판단" : "기록된 규칙 기반 판단");
  setText("position", verification ? "검증 장면" : `${frame.index + 1} / ${frame.frame_count}`);
  setText("control-note", verification ? "정적 합성 장면" : "0.5초 간격 재생");
  showNotice(verification
    ? safeText(frame.source_label, "검증용 합성 장면 · 합성 LiDAR 규칙 판단")
    : `${safeText(state.session.source_label, "합성 재생")} · ${state.session.frame_count}개 장면. ${safeText(state.session.scenes_note, "실제 센서나 실시간 추론 결과가 아닙니다.")}`);
  renderCamera(frame.camera, verification); renderLidar(frame.lidar); renderObjects(frame);
  renderRiskSectors(frame.risk_sectors);
  const summary = frame.summary || {};
  setText("metric-fused", summary.fused_count); setText("metric-camera", summary.camera_only_count); setText("metric-lidar", summary.lidar_only_count);
  setText("metric-risk", `${safeText(summary.warning_count)} / ${safeText(summary.hold_count)}`);
  setText("quick-fused", summary.fused_count); setText("quick-camera", summary.camera_only_count);
  setText("quick-lidar", summary.lidar_only_count);
  setText("quick-risk", `${safeText(summary.warning_count)} / ${safeText(summary.hold_count)}`);
  setText("diag-scene", `${safeText(frame.scene_id)} / ${safeText(frame.session_id)}`);
  setText("diag-camera", timestamp(frame.timestamps?.camera_capture_ns));
  setText("diag-scan", `${timestamp(frame.timestamps?.scan_first_ray_ns)} / ${timestamp(frame.timestamps?.scan_end_ns)}`);
  setText("diag-domain", frame.timestamps?.time_domain);
  setText("diag-calibration", `${safeText(frame.calibration_id)} / ${frame.calibration_validated === true ? "검증됨" : frame.calibration_validated === false ? "미검증" : "검증 여부 미제공"}`);
  setText("diag-split", verification ? "검증용 합성 장면" : frame.split);
}
async function loadScene(index) {
  if (!state.session) return;
  const bounded = Math.max(0, Math.min(state.session.frame_count - 1, Number(index) || 0));
  const verificationId = state.verificationId;
  const path = verificationId
    ? `/api/verification?${new URLSearchParams({ scene: verificationId })}`
    : `/api/frame?index=${bounded}`;
  const request = ++state.request;
  state.busy = true;
  try {
    const frame = await getJson(path);
    if (request !== state.request) return;
    if (isVerification(frame) !== Boolean(verificationId)
        || (verificationId ? frame.scene_id !== verificationId : frame.index !== bounded)) {
      throw new Error("unexpected scene");
    }
    render(frame);
  } catch (_) {
    if (request !== state.request) return;
    stop();
    state.verificationId = isVerification(state.frame) ? state.frame.scene_id : null;
    $("scene-select").value = state.verificationId ?? "archive";
    const context = state.frame ? " 이전 장면을 표시합니다." : " 로컬 재생 서버 상태를 확인해 주세요.";
    showError(`장면을 불러오지 못했습니다.${context}`);
  } finally {
    if (request === state.request) {
      state.busy = false;
      setEnabled(!state.verificationId);
    }
  }
}
$("scene-select").addEventListener("change", (event) => {
  stop();
  state.verificationId = event.target.value === "archive" ? null : event.target.value;
  setEnabled(false);
  showNotice(state.verificationId ? "검증용 합성 장면을 불러오는 중입니다." : "합성 재생 기록으로 돌아가는 중입니다.");
  loadScene(state.index);
});
$("play").addEventListener("click", () => {
  if (state.timer) { stop(); return; }
  $("play-icon").textContent="Ⅱ"; $("play-label").textContent="일시정지"; $("play").setAttribute("aria-label","일시정지");
  state.timer=setInterval(() => { if (!state.busy) loadScene((state.index+1)%state.session.frame_count); },500);
});
$("previous").addEventListener("click", () => { stop(); loadScene(state.index-1); });
$("next").addEventListener("click", () => { stop(); loadScene(state.index+1); });
$("timeline").addEventListener("input", (event) => { stop(); loadScene(event.target.value); });
window.addEventListener("resize", () => { if (state.frame) renderLidar(state.frame.lidar); });
async function start() {
  try {
    if (!token) throw new Error("missing token");
    const session = await getJson("/api/session");
    if (!Number.isInteger(session.frame_count) || session.frame_count < 1) throw new Error("empty session");
    state.session = session;
    $("timeline").max = String(session.frame_count - 1);
    const picker = $("scene-select");
    picker.options[0].textContent = `합성 재생 기록 · ${session.frame_count}개 장면`;
    const verificationScenes = Array.isArray(session.verification_scenes)
      ? session.verification_scenes : [session.verification_scene];
    for (const verification of verificationScenes) {
      if (!verification?.id || !verification.label) continue;
      const option = node("option", verification.label);
      option.value = verification.id;
      picker.append(option);
      picker.disabled = false;
    }
    await loadScene(0);
  } catch (_) { setEnabled(false); showError("재생 정보를 불러오지 못했습니다. 로컬 재생 서버를 다시 실행해 주세요."); }
}
start();
