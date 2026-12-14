"use strict";

const $ = (id) => document.getElementById(id);
const token = new URLSearchParams(location.hash.slice(1)).get("token") || "";
const state = { session: null, frame: null, timer: null, request: 0, index: 0, busy: false, verificationId: null };
const live = {
  preview: null, raw: null, rawExpiry: null, rawTimes: [], fastPreview: false,
  rawSource: null, rawPending: null, rawRequests: 0, rawDecoding: false,
  controls: null, controlToken: null, controlError: "", saving: false, sessionId: null, lidarView: null,
};
const sensorClock = { sessionId: null, timeDomain: null, originNs: null };
const nanosecondsPerMillisecond = 1_000_000n;
const millisecondsPerSecond = 1_000n;
const nanosecondsPerMinute = 60n * millisecondsPerSecond * nanosecondsPerMillisecond;
const livePollMs = 500;
const rawPollMs = 40;
const maxRawRequests = 2;
const rawStaleMs = 1500;
const fpsWindowMs = 2000;
const mainCameraView = { image: "camera-image", wrap: "camera-wrap", boxes: "boxes", empty: "empty-image" };
const analysisCameraView = { image: "analysis-image", wrap: "analysis-wrap", boxes: "analysis-boxes", empty: "analysis-empty" };
const comparisonInputs = { camera: "compare-camera", lidar: "compare-lidar", ai: "compare-ai" };
const defaultLidarView = { range: 3, near: 0.5, mid: 1.5 };
const distanceColors = { near: "#ff6b78", mid: "#f5ce59", far: "#6bdaa5" };
const distanceLabels = { near: "가까움", mid: "중간", far: "멀리", outside: "표시 범위 밖", unknown: "거리 미확정" };
const labels = { camera_only: "영상 단독", lidar_only: "LiDAR 단독", confirmed_fused: "융합", ambiguous: "대응 불확실", stale: "오래된 관측", WARNING: "경고", UNKNOWN: "판단 미확정", CLEAR_IN_TESTED_AREA: "검사 영역 내 특이사항 없음" };
const reasonLabels = { NO_VALID_LIDAR_ASSOCIATION: "유효한 LiDAR 대응 없음", BACKGROUND_AMBIGUITY: "배경 반사 가능성", STALE: "관측 시각 경과", MISSING_TRANSFORM: "변환 정보 없음", VALID_LIDAR_OBSTACLE: "유효한 LiDAR 근거리 장애물" };
const safeText = (value, fallback = "—") => value === null || value === undefined || value === "" ? fallback : String(value);
const finite = (value) => typeof value === "number" && Number.isFinite(value);
function setText(id, value) {
  const el = $(id), text = safeText(value);
  if (el.textContent !== text) el.textContent = text;
}
function node(tag, text, cls) { const el = document.createElement(tag); if (text !== undefined) el.textContent = text; if (cls) el.className = cls; return el; }
function showError(message) { const el = $("notice"); el.textContent = message; el.classList.add("error"); }
function showNotice(message) {
  const notice = $("notice");
  notice.classList.remove("error");
  if (notice.textContent !== message) notice.textContent = message;
}
function request(path, timeoutMs = 3000) {
  const isLive = path.startsWith("/api/live/");
  const headers = !isLive && token ? { "X-YLL-Token": token } : {};
  const options = { headers, cache: "no-store" };
  if (isLive) options.signal = AbortSignal.timeout?.(timeoutMs);
  return fetch(path, options);
}
async function getJson(path, missing = undefined) {
  const response = await request(path);
  if (response.status === 404 && missing !== undefined) return missing;
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.json();
}
function setEnabled(enabled) { for (const id of ["play", "previous", "next", "timeline"]) $(id).disabled = !enabled; }
function stop() { if (state.timer) clearInterval(state.timer); state.timer = null; $("play-icon").textContent = "▶"; $("play-label").textContent = "재생"; $("play").setAttribute("aria-label", "재생"); }
function parseSensorStamp(value) {
  if (typeof value === "string" && /^\d+$/.test(value)) return BigInt(value);
  if (Number.isSafeInteger(value) && value >= 0) return BigInt(value);
  return null;
}

function updateSensorClock(sessionId, timeDomain, stamps) {
  let earliest = null;
  for (const stamp of stamps) {
    if (stamp !== null && (earliest === null || stamp < earliest)) earliest = stamp;
  }
  if (earliest === null) return;
  if (sensorClock.originNs !== null && sensorClock.sessionId === sessionId && sensorClock.timeDomain === timeDomain) return;
  sensorClock.sessionId = sessionId;
  sensorClock.timeDomain = timeDomain;
  sensorClock.originNs = earliest - earliest % nanosecondsPerMinute;
}

function formatSensorStamp(stamp) {
  if (stamp === null || sensorClock.originNs === null) return "미제공";
  const offset = stamp - sensorClock.originNs;
  const elapsedMs = (offset < 0n ? -offset : offset) / nanosecondsPerMillisecond;
  const sign = offset < 0n && elapsedMs !== 0n ? "-" : "";
  const seconds = elapsedMs / millisecondsPerSecond;
  const milliseconds = String(elapsedMs % millisecondsPerSecond).padStart(3, "0");
  return `${sign}${seconds}s ${milliseconds}ms`;
}
function displayRange(object, isLive) {
  if (finite(object.measured_range_m)) return [`${object.measured_range_m.toFixed(2)} m`, isLive ? "LiDAR 관측 거리" : "합성 LiDAR 관측 거리"];
  if (finite(object.estimated_range_m)) return [`${object.estimated_range_m.toFixed(2)} m`, "추정 거리"];
  return ["거리 미확정", "출처: UNKNOWN"];
}
function renderObjects(frame, isLive = false) {
  const objects = Array.isArray(frame.fusion?.objects) ? frame.fusion.objects : [];
  const detections = new Map(isLive ? cameraDetections(frame.camera).map((item) => [item.detection_id, item]) : []);
  const body = $("objects-body"); body.replaceChildren();
  setText("object-count", `${objects.length}개`);
  if (!objects.length) { const tr = node("tr"); const td = node("td", isLive ? "표시할 관측 객체가 없습니다." : "이 장면에 표시할 융합 객체가 없습니다."); td.colSpan = 4; tr.append(td); body.append(tr); return; }
  for (const object of objects) {
    const tr = node("tr"), who = node("td"), decision = node("td"), distance = node("td", undefined, "range"), reason = node("td", undefined, "reason");
    who.append(node("span", safeText(object.class_name, "객체"), "object-name"), node("span", labels[object.status] || safeText(object.status), "state"));
    const verdict = object.decision === "UNKNOWN" ? "판단 미확정" : (labels[object.decision] || safeText(object.decision));
    decision.textContent = verdict;
    const [rangeText, source] = displayRange(object, isLive); distance.append(document.createTextNode(rangeText), node("small", source));
    if (object.status === "camera_only" && !finite(object.bearing_laser_rad)) {
      distance.append(node("small", "LiDAR 방향 미확정"));
    }
    const reasons = Array.isArray(object.reason_codes) ? object.reason_codes.map((value) => reasonLabels[value] || String(value)) : [];
    const detection = detections.get(object.camera_detection_id);
    if (finite(detection?.confidence)) reasons.push(`신뢰도 ${Math.round(detection.confidence * 100)}%`);
    const box = detection?.bbox_xyxy_px;
    if (Array.isArray(box) && box.length === 4 && box.every(finite)) {
      const [x1, y1, x2, y2] = box;
      reasons.push(`영상 중심 (${Math.round((x1 + x2) / 2)}, ${Math.round((y1 + y2) / 2)}) px`);
    }
    const score = object.decision_score, threshold = object.decision_threshold;
    if (isLive && finite(score) && score >= 0 && score <= 1) {
      const cutoff = finite(threshold) && threshold >= 0 && threshold <= 1 ? ` / 기준 ${threshold.toFixed(2)}` : "";
      reasons.push(`실험 모델 점수 ${score.toFixed(2)}${cutoff}`);
    }
    const age = finite(object.observation_age_ms) ? `관측 경과 ${object.observation_age_ms.toFixed(1)} ms` : "";
    reason.textContent = [...reasons, age].filter(Boolean).join(" · ") || "—";
    tr.append(who, decision, distance, reason); body.append(tr);
  }
}
function renderCamera(camera, verification) {
  const wrap = $("camera-wrap"), img = $("camera-image"), svg = $("boxes");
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
    img.removeAttribute("src"); svg.replaceChildren(); wrap.classList.remove("has-image"); return;
  }
  img.src = uri; wrap.classList.add("has-image");
  renderBoxes(svg, detections, width, height, fixtureBoxes);
}
function renderBoxes(svg, detections, width, height, fixtureBoxes = false) {
  svg.replaceChildren();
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
function displayMeters(value) {
  return value.toLocaleString("ko-KR", { maximumFractionDigits: 4 });
}

function distanceBand(range, view) {
  if (!finite(range) || range <= 0) return "unknown";
  if (range > view.range) return "outside";
  if (range <= view.near) return "near";
  return range <= view.mid ? "mid" : "far";
}

function updateLidarView() {
  const fields = ["lidar-view-range", "lidar-near-cutoff", "lidar-mid-cutoff"].map($);
  const [range, near, mid] = fields.map((field) => field.valueAsNumber);
  const valid = fields.every((field) => field.validity.valid) && near < mid;
  for (const [index, field] of fields.entries()) {
    field.setAttribute("aria-invalid", String(!field.validity.valid || (index > 0 && near >= mid)));
  }
  setText("lidar-scale-status", valid ? "레이더와 각도별 거리에 공통 적용"
    : "반경 1~5 m, 색상 경계 0.05~5 m · 빨강 상한 < 노랑 상한");
  if (!valid) return;
  live.lidarView = { range, near, mid };
  setText("lidar-legend-near", `빨강 ≤ ${displayMeters(near)} m`);
  setText("lidar-legend-mid", `노랑 ${displayMeters(near)} < 거리 ≤ ${displayMeters(mid)} m`);
  setText("lidar-legend-far", `초록 > ${displayMeters(mid)} m`);
  renderLidar(state.frame?.lidar, live.lidarView);
  renderRiskSectors(state.frame?.risk_sectors, true);
}

function renderLidar(lidar, view = null) {
  const canvas = $("lidar-plot"), bounds = canvas.getBoundingClientRect(), ratio = window.devicePixelRatio || 1;
  if (!bounds.width || !bounds.height) return;
  canvas.width = Math.round(bounds.width*ratio); canvas.height = Math.round(bounds.height*ratio);
  const ctx = canvas.getContext("2d"); ctx.scale(ratio,ratio);
  const w = bounds.width, h = bounds.height, cx = w/2, cy = h/2;
  const radius = Math.max(1, Math.min(w, h) * (view ? 0.42 : 0.39));
  const sensorMax = finite(lidar?.range_max_m) && lidar.range_max_m > 0 ? lidar.range_max_m : null;
  const max = view?.range ?? sensorMax;
  ctx.strokeStyle = "#3d3d3d"; ctx.lineWidth = 1;
  for (let i=1;i<=4;i++) { ctx.beginPath(); ctx.arc(cx,cy,radius*i/4,0,Math.PI*2); ctx.stroke(); }
  ctx.beginPath(); ctx.moveTo(cx-radius,cy); ctx.lineTo(cx+radius,cy); ctx.moveTo(cx,cy-radius); ctx.lineTo(cx,cy+radius); ctx.stroke();
  if (max && Array.isArray(lidar?.rays)) {
    ctx.fillStyle = "#f0f0f0";
    for (const ray of lidar.rays) {
      const { range_m: range, angle_rad: angle } = ray;
      if (!ray.valid || !finite(range) || !finite(angle) || range <= 0 || range > max) continue;
      if (view) ctx.fillStyle = distanceColors[distanceBand(range, view)];
      const r = radius * range / max;
      ctx.beginPath(); ctx.arc(cx-Math.sin(angle)*r, cy-Math.cos(angle)*r, 2.1, 0, Math.PI*2); ctx.fill();
    }
  }
  if (max) {
    ctx.fillStyle = "#ddd"; ctx.font = "12px Arial";
    const ticks = !view ? [4] : radius < 85 ? [2, 4] : [1, 2, 3, 4];
    for (const tick of ticks) {
      ctx.fillText(`${displayMeters(max * tick / 4)} m`, cx + 7, cy - radius * tick / 4 + 12);
    }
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

function renderRiskSectors(risk, isLive = false) {
  const strip = $("risk-strip");
  const body = $("risk-sectors-body");
  strip.replaceChildren();
  body.replaceChildren();
  const sectors = Array.isArray(risk?.sectors) ? [...risk.sectors] : [];
  $("risk-view").hidden = sectors.length === 0;
  $("risk-empty").hidden = sectors.length > 0;
  setText("risk-frame", sectors.length ? safeText(risk.frame_id, "LiDAR") : isLive ? "LiDAR" : "합성 재생");
  if (!sectors.length) {
    setText("risk-empty", isLive ? "현재 각도별 관측 결과가 없습니다." : "이 장면의 각도별 관측을 불러올 수 없습니다.");
    return;
  }

  const count = { "risk-warning": 0, "risk-unknown": 0, "risk-observed": 0 };
  // Display positive bearings on the left, as in the LiDAR plot.
  sectors.sort((a, b) => b.start_deg - a.start_deg);
  for (const sector of sectors) {
    const status = riskStates.get(sector.state) ?? riskStates.get("OBSERVATION_UNKNOWN");
    count[status.style] += 1;
    const bounds = `${formatAngle(sector.start_deg)} ~ ${formatAngle(sector.end_deg)}`;
    const distance = sector.min_observed_range_m;
    const view = isLive ? live.lidarView : null;
    const band = view ? distanceBand(distance, view) : null;
    const nearest = band === "outside" || band === "unknown"
      ? distanceLabels[band] : finite(distance) ? `${distance.toFixed(2)} m` : "미확정";
    const bandStyle = band ? band === "unknown" ? "risk-unknown" : `distance-${band}` : status.style;
    const segment = node("span", undefined, bandStyle);
    if (view && sector.state === "WARNING") segment.classList.add("has-physical-warning");
    segment.title = view ? `${bounds} · ${nearest} · ${status.label}` : `${bounds} · ${status.label}`;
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
    const proximity = node("td", nearest, view ? `risk-distance sector-distance ${bandStyle}` : "risk-distance");
    if (band && band !== "outside" && band !== "unknown") {
      proximity.append(node("small", distanceLabels[band], "risk-evidence"));
    }
    row.append(angle, verdict, observations, proximity);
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

function renderSummary(summary = {}) {
  const counts = { fused: summary.fused_count, camera: summary.camera_only_count, lidar: summary.lidar_only_count, risk: `${safeText(summary.warning_count)} / ${safeText(summary.hold_count)}` };
  for (const [name, value] of Object.entries(counts)) setText(`quick-${name}`, value);
}

function renderDiagnostics(frame) {
  const preview = live.fastPreview ? frame.preview : null;
  const camera = parseSensorStamp(preview?.stamp_ns ?? frame.timestamps?.camera_capture_ns);
  const firstRay = parseSensorStamp(frame.timestamps?.scan_first_ray_ns);
  const lastRay = parseSensorStamp(frame.timestamps?.scan_end_ns);
  updateSensorClock(frame.session_id, frame.timestamps?.time_domain, [camera, firstRay, lastRay]);
  setText("diag-camera", formatSensorStamp(camera));
  const fps = preview?.fps;
  setText("diag-preview-rate", !preview?.stale && finite(fps) && fps >= 0 ? `${fps.toFixed(1)} FPS` : "— FPS");
  setText("diag-scan", `${formatSensorStamp(firstRay)} / ${formatSensorStamp(lastRay)}`);
  setText("diag-domain", frame.timestamps?.time_domain);
  setText("diag-calibration", `${safeText(frame.calibration_id)} / ${frame.calibration_validated === true ? "검증됨" : frame.calibration_validated === false ? "미검증" : "검증 여부 미제공"}`);
}

function render(frame) {
  const verification = isVerification(frame);
  const fixtureBoxes = verification && frame.camera?.detection_source === "synthetic_fixture";
  state.frame = frame;
  if (!verification) {
    state.index = frame.index;
    $("timeline").value = String(frame.index);
  }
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
  renderSummary(frame.summary || {});
  setText("diag-scene", `${safeText(frame.scene_id)} / ${safeText(frame.session_id)}`);
  renderDiagnostics(frame);
  setText("diag-split", verification ? "검증용 합성 장면" : frame.split);
}

const inferenceLabels = {
  ready: "YOLO 추론",
  disabled: "YOLO 가중치 미설정",
  pending: "YOLO 추론 대기",
  error: "YOLO 추론 오류",
};

function renderComparisonControls() {
  const controls = live.controls;
  $("comparison-controls").disabled = live.saving || !live.controlToken || !controls;
  if (live.saving) {
    setText("comparison-status", "비교 설정 적용 중");
    return;
  }
  for (const [key, id] of Object.entries(comparisonInputs)) {
    const button = $(id);
    const active = controls?.[key] === true;
    button.setAttribute("aria-pressed", String(active));
    button.querySelector(".toggle-value").textContent = active ? "ON" : "OFF";
  }
  $("compare-ai").disabled = !controls?.camera || !controls?.ai_available;
  const notes = [];
  if (controls?.lidar === false) notes.push("LiDAR 비교 제외 · 실측 위험 표시 유지");
  if (controls?.ai_available === false) notes.push("AI 가중치 미설정");
  else if (controls?.camera === false) notes.push("카메라를 켜면 AI 비교 가능");
  setText("comparison-status", live.controlError || (!live.controlToken || !controls
    ? "비교 설정을 확인할 수 없습니다."
    : notes.join(" / ") || "비교 설정 적용됨"));
}

function syncComparisonControls(controls) {
  if (!["camera", "lidar", "ai", "ai_available"].every((key) => typeof controls?.[key] === "boolean")
    || !Number.isSafeInteger(controls.revision) || controls.revision < 0) return false;
  if (!live.controls || controls.revision >= live.controls.revision) live.controls = controls;
  renderComparisonControls();
  return true;
}

function readComparisonStatus(status) {
  const value = status?.control_token;
  if (typeof value !== "string" || !/^[A-Za-z0-9_-]{1,128}$/.test(value)) return;
  if (value !== live.controlToken) live.controls = null;
  const fast = status.fast_preview === true;
  if (fast !== live.fastPreview) {
    clearPreview("카메라 프레임을 기다리는 중");
    clearRawPreview("카메라 프레임을 기다리는 중");
    live.fastPreview = fast;
    $("camera-analysis").hidden = true;
    $("camera-fps").hidden = !fast;
    $("diag-preview-rate-item").hidden = !fast;
    setText("camera-detector-heading", fast ? "· 실시간" : "+ YOLO");
  }
  live.controlToken = value;
  syncComparisonControls(status.controls);
}

async function saveComparisonControls(key) {
  const controlToken = live.controlToken;
  if (!controlToken || !live.controls || live.saving) return;
  const { camera, lidar, ai } = live.controls;
  const next = { camera, lidar, ai, [key]: !live.controls[key] };
  if (!next.camera) next.ai = false;
  live.saving = true;
  live.controlError = "";
  renderComparisonControls();
  try {
    const response = await fetch("/api/live/controls", {
      method: "POST", cache: "no-store", mode: "same-origin", redirect: "error",
      headers: { "Content-Type": "application/json", "X-YLL-Control": controlToken },
      body: JSON.stringify(next), signal: AbortSignal.timeout?.(3000),
    });
    if (!response.ok) throw new Error("control update failed");
    const result = await response.json();
    if (controlToken !== live.controlToken) return;
    if (!syncComparisonControls(result.controls)) throw new Error("invalid controls");
    if (!live.controls.camera) {
      renderLiveCamera(null);
      renderCameraPose(null, true);
      sensorLabel("camera-tag", false, false, true);
    }
    if (!live.controls.camera || !live.controls.ai) {
      if (live.fastPreview) {
        clearPreview("추론 대기");
        $("camera-analysis").hidden = true;
      } else if ($("camera-analysis").classList.contains("has-semantic")) {
        clearPreview("카메라 프레임을 기다리는 중");
      } else $("boxes").replaceChildren();
      setText("detection-count", "검출 —");
    }
    if (!live.controls.camera || !live.controls.ai || (lidar && !live.controls.lidar)) {
      renderObjects({}, true);
      renderSummary();
    }
    if (!live.controls.lidar) {
      state.frame = { ...state.frame, lidar: null };
      renderLidar(null, live.lidarView);
      sensorLabel("lidar-tag", false, false, true);
      setText("lidar-note", "레이더 비교 제외");
    }
  } catch (_) {
    if (controlToken === live.controlToken) live.controlToken = null;
    live.controlError = "비교 설정을 적용하지 못했습니다. 서버 상태를 다시 확인합니다.";
  } finally {
    live.saving = false;
    renderComparisonControls();
  }
}

const poseReferences = new Map([["TRUE_NORTH", "진북 기준"], ["LOCAL", "로컬 기준"]]);
const poseDirections = new Map([["N", "북"], ["E", "동"], ["S", "남"], ["W", "서"]]);
const poseUnavailable = new Map([
  ["AMBIGUOUS", "자세 미확정"], ["STALE", "자세 입력 지연"], ["UNAVAILABLE", "자세 입력 없음"],
]);
const poseReasons = new Map([
  ["MARKER_NOT_VISIBLE", "보정 마커 미검출"], ["FRAME_MISMATCH", "보정 프레임 불일치"],
  ["IMAGE_SHAPE_MISMATCH", "보정 해상도 불일치"], ["REPROJECTION_ERROR", "자세 오차 초과"],
  ["INVALID_STAMP", "자세 시각 확인 필요"], ["EXPIRED", "자세 입력 지연"],
  ["INVALID_MARKER_CORNERS", "마커 모서리 확인 필요"], ["DUPLICATE_MARKER", "마커 ID 중복"],
  ["AMBIGUOUS_POSE", "자세 해가 여러 개입니다"], ["NO_VALID_POSE", "유효한 자세 없음"],
  ["POSE_ESTIMATION_FAILED", "자세 계산 오류"],
]);

function renderCameraPose(pose, excluded = false) {
  const reference = poseReferences.get(pose?.reference);
  const valid = !excluded && pose?.status === "VALID" && reference;
  const heading = valid && pose.reference === "TRUE_NORTH" && finite(pose.heading_deg)
    && pose.heading_deg >= 0 && pose.heading_deg < 360;
  const direction = heading ? poseDirections.get(pose.cardinal) : undefined;
  const status = excluded ? "카메라 비교 제외" : valid
    ? reference + (pose.reference === "TRUE_NORTH" && !heading ? " · 방위 미확정" : "")
    : poseReasons.get(pose?.reason) || poseUnavailable.get(pose?.status) || "자세 입력 대기";
  const details = [status];
  if (valid && pose.reason === "RPY_SINGULAR") details.push("롤·요 미확정");
  const error = pose?.reprojection_error_px;
  if (!excluded && finite(error) && error >= 0) details.push(`재투영 오차 ${error.toFixed(2)} px`);
  setText("pose-status", details.join(" · "));
  const hint = excluded ? "" : !pose
    ? "카메라 내부 보정 파일과 실측한 기준 마커 지도를 연결하세요."
    : pose.reason === "MARKER_NOT_VISIBLE" ? "등록한 기준 마커를 카메라 시야에 넣으세요." : "";
  setText("pose-hint", hint);
  $("pose-hint").hidden = !hint;
  for (const axis of ["roll", "pitch", "yaw"]) {
    const degrees = pose?.[`${axis}_deg`];
    setText(`pose-${axis}`, valid && finite(degrees) ? `${degrees.toFixed(1)}°` : "—");
  }
  const bearing = heading ? ((Math.round(pose.heading_deg * 10) % 3600) / 10).toFixed(1) : null;
  setText("pose-heading", heading ? `${bearing}°${direction ? ` ${direction}` : ""}`
    : valid && pose.reference === "LOCAL" ? "진북 기준 필요" : "—");
}

function clearCameraImage(view, frame, message) {
  $(view.image).removeAttribute("src");
  $(view.boxes).replaceChildren();
  $(view.wrap).classList.remove("has-image");
  if (view === mainCameraView) $("capture-camera").disabled = true;
  if (frame) URL.revokeObjectURL(frame.url);
  setText(view.empty, message);
}

function clearPreview(message) {
  clearCameraImage(live.fastPreview ? analysisCameraView : mainCameraView, live.preview, message);
  live.preview = null;
  showSemantic(null);
}

function showSemantic(status) {
  const ready = status === "ready";
  $("semantic-legend").hidden = !ready;
  $("camera-analysis").classList.toggle("has-semantic", ready);
  setText("analysis-label", ready ? "객체 검출 · 의미 분할"
    : status === "error" ? "객체 검출 · 의미 분할 오류" : "YOLO 분석 프레임");
}

function clearRawPreview(message) {
  clearTimeout(live.rawExpiry);
  clearCameraImage(mainCameraView, live.raw, message);
  live.raw = null;
  live.rawSource = null;
  live.rawPending = null;
  live.rawTimes = [];
  setText("camera-fps", "표시 — FPS");
}

function readJpeg(response) {
  if (!response.ok || response.headers.get("Content-Type") !== "image/jpeg") {
    throw new Error("preview unavailable");
  }
  return response.blob();
}

async function decodeJpeg(blob, id, alt) {
  const url = URL.createObjectURL(blob);
  const image = new Image();
  image.id = id;
  image.alt = alt;
  image.src = url;
  try {
    await image.decode();
    return {image, url};
  } catch (error) {
    URL.revokeObjectURL(url);
    throw error;
  }
}

function replaceCameraImage(view, next, previous) {
  $(view.image).replaceWith(next.image);
  $(view.wrap).classList.add("has-image");
  if (view === mainCameraView) $("capture-camera").disabled = false;
  if (previous) URL.revokeObjectURL(previous.url);
}

function drawCapturedFrame(context, view) {
  const image = $(view.image);
  if (!image.naturalWidth || !image.naturalHeight) return;
  const { left, top, width, height } = image.getBoundingClientRect();
  const scale = Math.min(width / image.naturalWidth, height / image.naturalHeight);
  const drawnWidth = image.naturalWidth * scale;
  const drawnHeight = image.naturalHeight * scale;
  context.drawImage(image, left + (width - drawnWidth) / 2, top + (height - drawnHeight) / 2, drawnWidth, drawnHeight);

  const svg = $(view.boxes);
  const matrix = svg.getScreenCTM();
  if (!matrix || !svg.childElementCount) return;
  const viewport = svg.getBoundingClientRect();
  const font = getComputedStyle(svg).fontFamily;
  context.save();
  context.beginPath();
  context.rect(viewport.left, viewport.top, viewport.width, viewport.height);
  context.clip();
  context.transform(matrix.a, matrix.b, matrix.c, matrix.d, matrix.e, matrix.f);
  context.textBaseline = "alphabetic";
  for (const box of svg.querySelectorAll("rect")) {
    context.strokeStyle = box.getAttribute("stroke");
    context.lineWidth = Number(box.getAttribute("stroke-width"));
    context.strokeRect(box.x.baseVal.value, box.y.baseVal.value, box.width.baseVal.value, box.height.baseVal.value);
  }
  for (const label of svg.querySelectorAll("text")) {
    context.font = `bold ${label.getAttribute("font-size")}px ${font}`;
    context.fillStyle = label.getAttribute("fill");
    context.strokeStyle = label.getAttribute("stroke");
    context.lineWidth = Number(label.getAttribute("stroke-width"));
    context.lineJoin = "round";
    const x = Number(label.getAttribute("x")), y = Number(label.getAttribute("y"));
    context.strokeText(label.textContent, x, y);
    context.fillText(label.textContent, x, y);
  }
  context.restore();
}

function drawCapturedAnalysis(context) {
  const analysis = $("camera-analysis");
  if (analysis.hidden) return;
  const bounds = analysis.getBoundingClientRect();
  const style = getComputedStyle(analysis);
  context.fillStyle = style.borderColor;
  context.fillRect(bounds.left, bounds.top, bounds.width, bounds.height);
  const border = parseFloat(style.borderTopWidth);
  context.fillStyle = style.backgroundColor;
  context.fillRect(bounds.left + border, bounds.top + border, bounds.width - 2 * border, bounds.height - 2 * border);
  const wrap = $("analysis-wrap").getBoundingClientRect();
  context.fillStyle = getComputedStyle($("analysis-wrap")).backgroundColor;
  context.fillRect(wrap.left, wrap.top, wrap.width, wrap.height);
  drawCapturedFrame(context, analysisCameraView);

  const drawLabel = (el, inset = 0) => {
    const box = el.getBoundingClientRect();
    const textStyle = getComputedStyle(el);
    context.font = `${textStyle.fontSize} ${textStyle.fontFamily}`;
    context.fillStyle = textStyle.color;
    context.fillText(el.textContent, box.left + inset, box.top + box.height / 2, box.width - inset);
  };
  const label = $("analysis-label");
  drawLabel(label, parseFloat(getComputedStyle(label).paddingLeft));
  if (!$("analysis-image").naturalWidth) drawLabel($("analysis-empty"));
  if (!$("semantic-legend").hidden) {
    for (const item of $("semantic-legend").children) {
      const box = item.getBoundingClientRect();
      const swatch = getComputedStyle(item, "::before");
      const size = parseFloat(swatch.width);
      context.fillStyle = swatch.backgroundColor;
      context.fillRect(box.left, box.top + (box.height - size) / 2, size, size);
      drawLabel(item, size + parseFloat(getComputedStyle(item).columnGap));
    }
  }
}

function captureCamera() {
  const button = $("capture-camera");
  const image = $(mainCameraView.image);
  if (button.disabled || !image.naturalWidth || !image.naturalHeight) return;
  const status = $("capture-status");
  status.textContent = "";
  button.textContent = "캡처";
  const reportFailure = () => {
    button.textContent = "다시 시도";
    status.textContent = "카메라 화면을 저장하지 못했습니다.";
  };
  try {
    const bounds = $(mainCameraView.wrap).getBoundingClientRect();
    const width = Math.max(720, Math.ceil(bounds.width));
    const scale = width / bounds.width;
    const head = 48, foot = 48, body = Math.ceil(bounds.height * scale);
    const canvas = document.createElement("canvas");
    canvas.width = 2 * width;
    canvas.height = 2 * (head + body + foot);
    const context = canvas.getContext("2d", { alpha: false });
    context.scale(2, 2);
    context.textBaseline = "middle";
    const font = getComputedStyle(button).fontFamily;
    context.fillStyle = "#0a0a0a";
    context.fillRect(0, 0, width, head + body + foot);
    context.fillStyle = "#080808";
    context.fillRect(0, head, width, body);

    // Paint the displayed frames before asynchronous encoding can overlap the next preview update.
    context.save();
    context.beginPath();
    context.rect(0, head, width, body);
    context.clip();
    context.translate(-bounds.left * scale, head - bounds.top * scale);
    context.scale(scale, scale);
    drawCapturedFrame(context, mainCameraView);
    drawCapturedAnalysis(context);
    context.restore();

    context.font = `bold 18px ${font}`;
    context.fillStyle = "#ededed";
    context.fillText(`카메라 영상 ${$("camera-detector-heading").textContent}`, 14, head / 2);
    const badge = $("camera-tag"), badgeStyle = getComputedStyle(badge);
    context.font = `14px ${font}`;
    const badgeWidth = context.measureText(badge.textContent).width + 20;
    context.fillStyle = badgeStyle.backgroundColor;
    context.fillRect(width - badgeWidth - 14, 9, badgeWidth, 30);
    context.fillStyle = badgeStyle.color;
    context.fillText(badge.textContent, width - badgeWidth - 4, head / 2);

    const metrics = ["camera-fps", "detection-count"].map($).filter((el) => !el.hidden);
    context.fillStyle = "#bdbdbd";
    let right = width - 14;
    const baseline = head + body + foot / 2;
    for (const element of metrics.reverse()) {
      right -= context.measureText(element.textContent).width;
      context.fillText(element.textContent, right, baseline);
      right -= 16;
    }
    context.fillText($("camera-model").textContent, 14, baseline, right - 14);

    const filename = `yll-camera-${new Date().toISOString().replaceAll(":", "-")}.png`;
    canvas.toBlob((blob) => {
      if (!blob) return reportFailure();
      const link = document.createElement("a");
      link.href = URL.createObjectURL(blob);
      link.download = filename;
      document.body.append(link);
      link.click();
      link.remove();
      setTimeout(() => URL.revokeObjectURL(link.href), 1000);
      status.textContent = "카메라 PNG 다운로드를 시작했습니다.";
    }, "image/png");
  } catch (_) {
    reportFailure();
  }
}

function headerInteger(response, name) {
  const value = response.headers.get(name);
  if (!value || !/^\d{1,16}$/.test(value)) return null;
  const number = Number(value);
  return Number.isSafeInteger(number) ? number : null;
}

function refreshPreviewRate(now) {
  while (live.rawTimes.length && live.rawTimes[0] < now - fpsWindowMs) live.rawTimes.shift();
  const elapsed = now - live.rawTimes[0];
  const rate = live.rawTimes.length >= 2 && elapsed >= 500
    ? ((live.rawTimes.length - 1) * 1000 / elapsed).toFixed(1) : "—";
  setText("camera-fps", `표시 ${rate} FPS`);
}

function isCurrentRawSource(source) {
  return live.rawSource === source && live.fastPreview && !live.saving && live.controls?.camera === true
    && live.controls.revision === source.revision && live.sessionId === source.session;
}

async function displayRawPreviews() {
  live.rawDecoding = true;
  while (live.rawPending) {
    const { source, seq, blob } = live.rawPending;
    live.rawPending = null;
    if (!isCurrentRawSource(source)) continue;
    try {
      const next = await decodeJpeg(blob, mainCameraView.image, "실시간 USB 카메라 영상");
      if (!isCurrentRawSource(source)) {
        URL.revokeObjectURL(next.url);
        continue;
      }
      replaceCameraImage(mainCameraView, next, live.raw);
      live.raw = {seq, url: next.url};
      live.rawTimes.push(performance.now());
      clearTimeout(live.rawExpiry);
      live.rawExpiry = setTimeout(() => clearRawPreview("카메라 영상 갱신 지연"), rawStaleMs);
    } catch (_) {
      // Decode failure does not block the latest frame already in the pending slot.
    }
  }
  live.rawDecoding = false;
}

async function fetchRawPreview(source) {
  live.rawRequests += 1;
  try {
    const query = source.seq >= 0 ? `?after=${source.seq}` : "";
    const response = await request(`/api/live/preview${query}`, 1000);
    if (response.status === 204) return;
    const seq = headerInteger(response, "X-YLL-Preview-Sequence");
    if (!isCurrentRawSource(source) || seq === null || seq <= source.seq || source.reading.has(seq)
      || headerInteger(response, "X-YLL-Control-Revision") !== source.revision
      || response.headers.get("X-YLL-Session-ID") !== source.session) {
      await response.body?.cancel();
      return;
    }
    source.reading.add(seq);
    try {
      const blob = await readJpeg(response);
      if (!isCurrentRawSource(source) || seq <= source.seq) return;
      source.seq = seq;
      live.rawPending = {source, seq, blob};
      if (!live.rawDecoding) void displayRawPreviews();
    } finally {
      source.reading.delete(seq);
    }
  } catch (_) {
    // One dropped request can be followed by a fresh frame before expiry.
  } finally {
    live.rawRequests -= 1;
  }
}

function pollRawPreview() {
  if (live.fastPreview) {
    refreshPreviewRate(performance.now());
    const revision = live.controls?.revision, session = live.sessionId;
    if (live.rawRequests < maxRawRequests && session && live.controls?.camera && !live.saving) {
      if (live.rawSource?.session !== session || live.rawSource.revision !== revision) {
        live.rawSource = {session, revision, seq: -1, reading: new Set()};
      }
      void fetchRawPreview(live.rawSource);
    }
  }
  setTimeout(pollRawPreview, live.fastPreview ? rawPollMs : livePollMs);
}

function cameraDetections(camera) {
  return live.controls?.ai !== false && camera?.detection_status === "ready" && !camera.stale && Array.isArray(camera.detections)
    ? camera.detections : [];
}

async function renderLiveCamera(camera) {
  const fast = live.fastPreview;
  const view = fast ? analysisCameraView : mainCameraView;
  if (live.controls?.camera === false) {
    setText("camera-model", "카메라 비교 제외");
    setText("detection-count", "검출 —");
    $("camera-analysis").hidden = true;
    if (fast) clearRawPreview("카메라 비교 제외");
    return clearPreview("카메라 비교 제외");
  }
  const revision = live.controls?.revision;
  const session = live.sessionId;
  const isCurrent = () => live.fastPreview === fast && live.sessionId === session
    && live.controls?.revision === revision && live.controls?.camera !== false;
  const detections = cameraDetections(camera);
  const stale = camera?.seq != null && camera?.stale === true;
  const aiExcluded = live.controls?.ai_available && !live.controls.ai;
  const inference = stale ? "카메라 관측 지연"
    : aiExcluded ? "AI 비교 제외" : inferenceLabels[camera?.detection_status] || "YOLO 추론 대기";
  setText("camera-model", [inference, camera?.model_id].filter(Boolean).join(" · "));
  const analyzed = !stale && !aiExcluded && camera?.detection_status === "ready";
  const semanticStatus = live.controls?.ai === true ? camera?.semantic_status : null;
  const fps = camera?.inference_fps;
  const rate = analyzed && finite(fps) && fps >= 0 ? ` · 추론 ${fps.toFixed(1)} FPS` : "";
  setText("detection-count", analyzed ? `검출 ${detections.length}개${rate}` : "검출 —");
  $("camera-analysis").hidden = !fast || live.controls?.ai !== true;
  if (fast && !analyzed && semanticStatus !== "ready") {
    return clearPreview(stale ? "결과 갱신 지연" : inference);
  }
  if (stale) return clearPreview("카메라 입력이 지연되었습니다.");
  const { seq, width, height, preview_available: available } = camera || {};
  if (!available || !Number.isSafeInteger(seq) || seq < 0 || !finite(width) || !finite(height) || width <= 0 || height <= 0) {
    return clearPreview(seq == null ? "카메라 프레임을 기다리는 중" : "영상 미리보기 없음");
  }
  if (live.preview?.seq === seq) return;
  try {
    const response = await request(`/api/live/preview?seq=${seq}`);
    if (!isCurrent()) return;
    const alt = semanticStatus === "ready" ? "같은 카메라 프레임의 객체 박스와 의미 분할"
      : "카메라 영상과 같은 프레임의 YOLO 검출 영역";
    const next = await decodeJpeg(await readJpeg(response), view.image, alt);
    if (!isCurrent()) {
      URL.revokeObjectURL(next.url);
      return;
    }
    replaceCameraImage(view, next, live.preview);
    live.preview = {seq, url: next.url};
    renderBoxes($(view.boxes), cameraDetections(camera), width, height);
    showSemantic(semanticStatus);
  } catch (_) {
    if (isCurrent()) clearPreview("프레임을 불러올 수 없습니다.");
  }
}

function sensorLabel(id, available, stale, excluded = false) {
  const badge = $(id);
  badge.textContent = excluded ? "비교 제외" : stale ? "관측 지연" : available ? "수신 중" : "입력 대기";
  badge.dataset.status = excluded ? "pending" : stale ? "stale" : available ? "ready" : "pending";
}

function renderLive(frame, connected = true) {
  const { camera, lidar } = frame;
  const lidarExcluded = live.controls?.lidar === false;
  const currentLidar = lidarExcluded || lidar?.stale ? null : lidar;
  const associated = frame.fusion?.mode === "association";
  const cameraObservation = live.fastPreview ? frame.preview : camera;
  const cameraAvailable = cameraObservation?.seq != null;
  const lidarAvailable = (lidar?.ray_count ?? 0) > 0;
  const lidarDelayed = lidarAvailable && lidar?.stale === true;
  const cameraExcluded = live.controls?.camera === false;
  state.frame = { lidar: currentLidar, risk_sectors: frame.risk_sectors };
  sensorLabel("camera-tag", cameraAvailable, !connected || (cameraAvailable && cameraObservation?.stale === true), cameraExcluded);
  sensorLabel("lidar-tag", lidarAvailable, !connected || lidarDelayed, lidarExcluded);
  if (!connected) showError("라즈베리파이에서 관측 데이터를 받지 못했습니다. 연결을 다시 확인하는 중입니다.");
  else if (!frame.calibration_validated) showNotice("카메라와 LiDAR의 보정 검증이 필요합니다. 영상 박스의 거리는 미확정입니다.");
  else if (!associated) showNotice("센서 간 시간 정합을 확인할 수 없어 개별 관측을 표시합니다.");
  else showNotice("보정과 시간 정합 조건을 충족한 센서 관측을 표시합니다.");
  setText("decision-source", associated ? "보정 기반 센서 대응 · 로컬 규칙 판단" : "독립 센서 관측 · 로컬 규칙 판단");
  const nearest = currentLidar?.min_range_m;
  const scanCount = currentLidar?.scan_count;
  const rangeNote = finite(nearest) ? nearest > live.lidarView.range
    ? "표시 범위 내 유효 반사 없음" : `최근접 ${nearest.toFixed(2)} m` : "";
  const scanDetails = [finite(scanCount) ? `실측 스캔 ${scanCount}회 요약` : "LiDAR 실측 요약", rangeNote].filter(Boolean);
  setText("lidar-note", lidarExcluded ? "레이더 비교 제외"
    : !connected || lidarDelayed ? "최근 관측이 지연되었습니다." : scanDetails.join(" · "));
  renderLidar(currentLidar, live.lidarView);
  renderCameraPose(frame.camera_pose, cameraExcluded);
  renderObjects(frame, true);
  renderRiskSectors(frame.risk_sectors, true);
  renderSummary(frame.summary || {});
  renderDiagnostics(frame);
  setText("diag-scene", safeText(frame.session_id, "라이브 세션"));
}

async function pollLive() {
  const started = performance.now();
  try {
    const frame = await getJson("/api/live/frame");
    if (live.sessionId !== null && frame.session_id !== live.sessionId) {
      clearPreview("새 카메라 세션을 기다리는 중");
      if (live.fastPreview) clearRawPreview("새 카메라 세션을 기다리는 중");
      live.controlToken = null;
      live.controls = null;
    }
    live.sessionId = frame.session_id ?? null;
    if (frame.controls && !live.controlToken && !live.saving) {
      readComparisonStatus(await getJson("/api/live/status").catch(() => null));
    }
    syncComparisonControls(frame.controls);
    if (frame.controls?.revision < live.controls?.revision) return;
    renderLive(frame);
    await renderLiveCamera(frame.camera);
  } catch (_) {
    live.controls = null;
    live.controlToken = null;
    renderComparisonControls();
    renderLive({}, false);
    clearPreview("카메라 연결 확인 중");
    if (live.fastPreview) clearRawPreview("카메라 연결 확인 중");
    $("camera-analysis").hidden = true;
    setText("camera-model", "카메라 상태 확인 중");
    setText("detection-count", "검출 —");
  } finally {
    setTimeout(pollLive, Math.max(0, livePollMs - (performance.now() - started)));
  }
}

function startLive(status) {
  document.title = "YLL | 실시간 센서 관측";
  document.body.classList.add("live-mode");
  live.lidarView = defaultLidarView;
  $("scene-picker").hidden = $("replay-controls").hidden = $("diag-split-item").hidden = true;
  $("capture-camera").hidden = false;
  setText("mode-label", "실시간 관측");
  $("live-controls").hidden = $("camera-pose").hidden = $("lidar-scale-legend").hidden = false;
  setText("risk-heading", "실측 LiDAR 위험");
  setText("lidar-sensor-heading", "실측");
  setText("diag-heading", "센서 정보");
  setText("footer-copy", "실시간 센서 관측 · 연구용");
  $("lidar-plot").setAttribute("aria-label", "2D LiDAR 유효 반사점 분포");
  $("lidar-plot").setAttribute("aria-describedby", "lidar-scale-legend");
  sensorLabel("camera-tag", false, false);
  sensorLabel("lidar-tag", false, false);
  readComparisonStatus(status);
  renderComparisonControls();
  updateLidarView();
  showNotice("실시간 센서 데이터를 받는 중입니다.");
  pollLive();
  pollRawPreview();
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
$("capture-camera").addEventListener("click", captureCamera);
for (const [key, id] of Object.entries(comparisonInputs)) {
  $(id).addEventListener("click", () => saveComparisonControls(key));
}
$("lidar-display-controls").addEventListener("input", updateLidarView);
window.addEventListener("resize", () => {
  if (state.frame || live.lidarView) renderLidar(state.frame?.lidar, live.lidarView);
});
async function start() {
  try {
    const liveStatus = await getJson("/api/live/status", { available: false });
    if (liveStatus.available === true) return startLive(liveStatus);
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
  } catch (_) { setEnabled(false); showError("대시보드에 연결하지 못했습니다. 실행 중인 서버 주소와 재생 접근 링크를 확인해 주세요."); }
}
start();
