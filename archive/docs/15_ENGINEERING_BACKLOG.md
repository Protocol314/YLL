# 15. 구현 백로그: 작업 단위·의존 관계

체크박스는 수락 기준의 증거를 확보한 항목에 표시한다. 현장 재개는 2026-12-08의 `CAL-001` 모니터 패턴 표시부터 시작한다. [모니터 내부 보정](27_PI_FIELD_PROCEDURES.md#모니터-내부-보정) · [현재 상태](../../PROJECT_STATUS.md)

## Phase 1 — 기반(P0)

- [x] `CORE-001` 패키지 스캐폴드/pyproject or requirements/pytest/ruff — 의존: 없음 — 수락: `pytest` 실행, import 성공. — 증거: 2026-11-24, Windows/Python 3.12.13, `pytest -q` 92 passed, `ruff check` 통과, `tests/unit/test_no_ros_import.py`.
- [x] `CORE-002` 모듈 공통 dataclass + serialization + schema_version — 의존: CORE-001 — 수락: JSON round trip/invalid input 검증. — 증거: `tests/unit/test_contracts.py`, `test_io.py`; `schemas/` 생성, `fixtures/synthetic/invalid_cases.json` 15건 거부.
- [x] `CORE-003` fixture generator / mock sensor / deterministic seed — 의존: CORE-002 — 수락: ROS 없는 Linux/Windows Python에서 재생. — 증거: `tests/unit/test_mock.py` (Windows만 실행, Linux 미실행).
- [ ] `CAP-001` `/scan` 읽기 전용 수신·rosbag2 기록 — 의존: CORE-002 — 수락: 원본 해시·순서·값 유지. 오프라인 세션 기록·재생에서 원본 보존을 시험했다. Pi의 20초 동시 수신에서 200건·10.00 Hz와 첫·마지막 헤더 시각을 확인했다(사용자 로그). Pi의 rosbag2 기록·재생 대기.
- [ ] `CAP-002` 영상·`CameraInfo` 수집 — 의존: CORE-002 — 수락: 취득 시각 유지. Pi의 `/camera/image_raw` 동시 수신에서 589건·29.45 Hz와 헤더 시각을 확인했다(사용자 로그). 보정된 `CameraInfo` 적용과 원본 영상·보정 정보의 rosbag2 수집 대기.
- [x] `SYNC-001` timestamp pairing / TTL / drop policy — 의존: CAP-001,CAP-002 — 수락: skew/drop simulation 테스트. — 증거: 2026-11-24, `tests/unit/test_sync.py`, `test_session_replay.py`(F01 카메라 dropout, F02 LiDAR dropout, F03 늦은 추론, F04 tf 없음), pytest 132 passed. 합성 입력 기준.

## Phase 2 — 공간 보정(P0)

- [ ] `CAL-001` 카메라 K/D 저장·적용·검증 — 의존: CORE-002 — 수락: 대응점·왜곡 보정 기준 시험과 독립 표적 기록. 2026-12-07에 모니터 패턴 표시 직전에서 작업을 마쳤다. 다음은 촬영·예비 YAML 적용과 실물 표적 확인이다.
- [ ] `CAL-002` sensor transform T_camera_laser save/load + tf2 adapter — 의존: CAL-001 — 수락: frame axes regression.
- [ ] `CAL-003` LiDAR endpoint projection & pixel visualization — 의존: CAL-002,CAP-001 — 수락: known fixture + held-out target log.
- [ ] `CAL-004` calibration report with sample count/quality/ID — 의존: CAL-003 — 수락: calibration quality metadata exists.

## Phase 3 — 관측 추출(P0)

- [ ] `VIS-001` YOLO26n adapter with stub + real runtime — 의존: CORE-002 — 수락: original coords, weights hash, outputs.
- [ ] `VIS-002` test on local obstacles; train only if needed — 의존: VIS-001 — 수락: independent test results.
- [ ] `LID-001` valid scan rays + circular clustering — 의존: CAP-001 — 수락: NaN/Inf/range/angle boundary tests. — 진행: 광선 유효성·각도·시각 품질 완료(`tests/unit/test_lidar_preprocess.py`). 원형 군집화는 PHASE 03.
- [ ] `ASC-001` candidate association by projection/time/overlap — 의존: CAL-003,LID-001,VIS-001,SYNC-001 — 수락: background wall counterexample remains unconfirmed.

## Phase 4 — 융합(P0)

- [ ] `FUS-001` B0 LiDAR-only / B1 YOLO-only / B2 OR fusion — 의존: VIS-001,LID-001 — 수락: 3 outputs same session.
- [ ] `FUS-002` B3 rule fusion with measured-vs-inferred range separation — 의존: ASC-001 — 수락: unmatched camera survives with null range.
- [ ] `FUS-003` safe-output policy, TTL, ambiguity, no fabricated range — 의존: FUS-002 — 수락: F01–F12 fault tests.
- [ ] `FUS-004` risk sectors and source provenance — 의존: FUS-003 — 수락: camera-relative bearing and lidar bearing not conflated.

## Phase 5 — 경량 학습(P1)

- [ ] `DATA-001` data session manifest+split integrity checker — 의존: CORE-002 — 수락: same session/physical object across train/test blocked.
- [ ] `DATA-002` feature generator + missingness masks — 의존: ASC-001,DATA-001 — 수락: feature order version hash, NaN/Inf handling.
- [ ] `ML-001` logreg, tiny MLP and optional GBDT train/eval — 의존: DATA-002 — 수락: repeatable fit, holdout metrics.
- [ ] `ML-002` threshold selection on val, no test tuning — 의존: ML-001 — 수락: frozen configuration + provenance.
- [ ] `ML-003` 실행 중 경량 판단 모델 점수와 규칙 유지 — 의존: ML-002,FUS-003 — 수락: 모델 부재 시 규칙 경로 유지와 지연 측정. 로컬 로지스틱 회귀 점수 표시와 영상 단독 거리·근접 경고 보존을 모의 입력에서 검증했다. 실제 모델을 탑재한 Pi 시험과 지연 측정 대기.

## Phase 6 — 실험·공개(P0/P1)

- [ ] `EVAL-001` per-event GT schema and metrics — 의존: CORE-002 — 수락: synthetic expected TP/FP/FN.
- [ ] `EVAL-002` 5-way ablation replay — 의존: EVAL-001,FUS-002,ML-003 — 수락: same data/labels/version log.
- [ ] `EVAL-003` p50/p95/p99 instrumentation — 의존: SYNC-001 — 수락: capture age vs inference time separated.
- [ ] `EVAL-004` failure injection and source preservation tests — 의존: FUS-003 — 수락: no false measured ranges.
- [ ] `RELEASE-001` setup guide/recording demo/reproducible report — 의존: EVAL-002 — 수락: clean checkout instructions pass.

## Optional (P2)

- [ ] `EXT-001` segmentation mask / ground-contact-only range estimate, separate verified metrics.
- [ ] `EXT-002` 1D sector CNN, only if data size sufficient.
- [ ] `EXT-003` Jev remote API shadow comparison (explicit opt-in, no blocking).
- [ ] `EXT-004` Nav2 custom virtual hazard layer (never clear free-space from inferred rays).
- [ ] `EXT-005` Pi 단독 YOLO 추론과 정확도·지연 평가 — **ADR-011에서 필수 경로로 지정.** NCNN/ONNX 내보내기, PC CPU에서 검출 일치와 지연을 확인했다. Pi의 센서·대시보드 구동 확인을 마쳤고, 추론 속도와 정확도는 Pi에서 측정할 예정이다.

## 개발 로그 요구

각 작업 완료 시 `task_id`, `git_sha`, `files_changed`, `tests_command`, `test_summary`, `input_fixture`, `limitations`를 작업 보고에 기록. 테스트 실패/미실행을 완료로 체크하지 않는다.
