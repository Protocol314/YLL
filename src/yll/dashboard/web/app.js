"use strict";

const $ = (id) => document.getElementById(id);
const token = new URLSearchParams(location.hash.slice(1)).get("token") || "";
const state = { session: null, frame: null, timer: null, request: 0, index: 0, busy: false, verificationId: null };
const live = { preview: null };
const livePollMs = 500;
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
function request(path) {
  const isLive = path.startsWith("/api/live/");
  const headers = !isLive && token ? { "X-YLL-Token": token } : {};
  const options = { headers, cache: "no-store" };
  if (isLive) options.signal = AbortSignal.timeout?.(3000);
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
function timestamp(value) { return value === null || value === undefined ? "미제공" : `${String(value)} ns`; }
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

function renderSummary(summary = {}) {
  const counts = { fused: summary.fused_count, camera: summary.camera_only_count, lidar: summary.lidar_only_count, risk: `${safeText(summary.warning_count)} / ${safeText(summary.hold_count)}` };
  for (const [name, value] of Object.entries(counts)) {
    setText(`metric-${name}`, value);
    setText(`quick-${name}`, value);
  }
}

function renderDiagnostics(frame) {
  setText("diag-camera", timestamp(frame.timestamps?.camera_capture_ns));
  setText("diag-scan", `${timestamp(frame.timestamps?.scan_first_ray_ns)} / ${timestamp(frame.timestamps?.scan_end_ns)}`);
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

function clearPreview(message) {
  $("camera-image").removeAttribute("src");
  $("boxes").replaceChildren();
  $("camera-wrap").classList.remove("has-image");
  if (live.preview) URL.revokeObjectURL(live.preview.url);
  live.preview = null;
  setText("empty-image", message);
}

function cameraDetections(camera) {
  return camera?.detection_status === "ready" && !camera.stale && Array.isArray(camera.detections)
    ? camera.detections : [];
}

async function renderLiveCamera(camera) {
  const detections = cameraDetections(camera);
  const stale = camera?.seq != null && camera?.stale === true;
  const inference = stale ? "카메라 관측 지연" : inferenceLabels[camera?.detection_status] || "YOLO 추론 대기";
  setText("camera-model", [inference, camera?.model_id].filter(Boolean).join(" · "));
  setText("detection-count", !stale && camera?.detection_status === "ready" ? `검출 ${detections.length}개` : "검출 —");
  if (stale) return clearPreview("카메라 입력이 지연되었습니다.");
  const { seq, width, height, preview_available: available } = camera || {};
  if (!available || !Number.isSafeInteger(seq) || seq < 0 || !finite(width) || !finite(height) || width <= 0 || height <= 0) {
    return clearPreview(seq == null ? "카메라 프레임을 기다리는 중" : "영상 미리보기 없음");
  }
  if (live.preview?.seq === seq) return;
  let url;
  try {
    const response = await request(`/api/live/preview?seq=${seq}`);
    if (!response.ok || response.headers.get("Content-Type") !== "image/jpeg") throw new Error("preview unavailable");
    url = URL.createObjectURL(await response.blob());
    const image = new Image();
    image.id = "camera-image";
    image.alt = "USB 카메라 미리보기와 같은 프레임의 YOLO 검출 영역";
    image.src = url;
    await image.decode();
    if (live.preview) URL.revokeObjectURL(live.preview.url);
    $("camera-image").replaceWith(image);
    renderBoxes($("boxes"), detections, width, height);
    $("camera-wrap").classList.add("has-image");
    live.preview = { seq, url };
  } catch (_) {
    if (url) URL.revokeObjectURL(url);
    clearPreview("현재 프레임의 미리보기를 불러올 수 없습니다.");
  }
}

function sensorLabel(id, available, stale) {
  const badge = $(id);
  badge.textContent = stale ? "관측 지연" : available ? "수신 중" : "입력 대기";
  badge.dataset.status = stale ? "stale" : available ? "ready" : "pending";
}

function renderLive(frame, connected = true) {
  const { camera, lidar } = frame;
  const currentLidar = lidar?.stale ? null : lidar;
  const associated = frame.fusion?.mode === "association";
  const cameraAvailable = camera?.seq != null;
  const lidarAvailable = (lidar?.ray_count ?? 0) > 0;
  const lidarDelayed = lidarAvailable && lidar?.stale === true;
  state.frame = { lidar: currentLidar };
  sensorLabel("camera-tag", cameraAvailable, !connected || (cameraAvailable && camera?.stale === true));
  sensorLabel("lidar-tag", lidarAvailable, !connected || lidarDelayed);
  setText("scene-description", associated ? "카메라와 LiDAR의 보정 기반 대응을 표시합니다." : "영상 검출과 LiDAR 관측을 각각 표시합니다.");
  if (!connected) showError("라즈베리파이에서 관측 데이터를 받지 못했습니다. 연결을 다시 확인하는 중입니다.");
  else if (!frame.calibration_validated) showNotice("카메라와 LiDAR의 보정 검증이 필요합니다. 영상 박스의 거리는 미확정입니다.");
  else if (!associated) showNotice("센서 간 시간 정합을 확인할 수 없어 개별 관측을 표시합니다.");
  else showNotice("보정과 시간 정합 조건을 충족한 센서 관측을 표시합니다.");
  setText("decision-source", associated ? "보정 기반 센서 대응 · 로컬 규칙 판단" : "독립 센서 관측 · 로컬 규칙 판단");
  const nearest = currentLidar?.min_range_m;
  const scanCount = currentLidar?.scan_count;
  const scanDetails = [finite(scanCount) ? `스캔 ${scanCount}회 요약` : "LiDAR 실측 요약", finite(nearest) ? `최근접 ${nearest.toFixed(2)} m` : ""].filter(Boolean);
  setText("lidar-note", !connected || lidarDelayed ? "최근 관측이 지연되었습니다." : scanDetails.join(" · "));
  renderLidar(currentLidar);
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
    renderLive(frame);
    await renderLiveCamera(frame.camera);
  } catch (_) {
    renderLive({}, false);
    clearPreview("카메라 연결 확인 중");
    setText("camera-model", "카메라 상태 확인 중");
    setText("detection-count", "검출 —");
  } finally {
    setTimeout(pollLive, Math.max(0, livePollMs - (performance.now() - started)));
  }
}

function startLive() {
  document.title = "YLL | 실시간 센서 관측";
  $("scene-picker").hidden = $("replay-controls").hidden = $("diag-split-item").hidden = true;
  setText("mode-label", "실시간 관측");
  setText("mode-heading", "OBSERVATION / LIVE");
  setText("intro-copy", "라즈베리파이의 카메라 영상, YOLO 검출과 2D LiDAR 반사를 확인합니다.");
  setText("scene-source", "라즈베리파이 센서");
  setText("diag-heading", "센서 정보");
  setText("footer-copy", "실시간 센서 관측 · 연구용");
  $("lidar-plot").setAttribute("aria-label", "2D LiDAR 유효 반사점 분포");
  sensorLabel("camera-tag", false, false);
  sensorLabel("lidar-tag", false, false);
  showNotice("실시간 센서 데이터를 받는 중입니다.");
  pollLive();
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
    const liveStatus = await getJson("/api/live/status", { available: false });
    if (liveStatus.available === true) return startLive();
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
