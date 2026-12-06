# 19. Architecture Decision Records / 변경 이력

## ADR-001 (2026-11-17) — 후기/의사결정 융합을 MVP로 선택
- 맥락: 2인, 1–2주, 단일 2D LiDAR, 실시간 융합 검증.
- 결정: YOLO26n 시각 검출 + 기하학적 대응 + 구조화 특징의 규칙/LR/MLP 후기 융합.
- 이유: 데이터 수집과 학습 부담, 이해 가능성, 테스트 가능성.
- 대안: end-to-end 영상+LaserScan 조기 융합, 대규모 BEV/Transformer는 2주 내 검증이 어렵고 실제 3D 깊이 정보가 부족.
- 추후 검토: 1D CNN 또는 객체 mask, 거리 추정 별도 평가.

## ADR-002 — 카메라 전용 객체 폐기 금지
- 결정: `camera_only` / `range=null`을 1급 상태로 유지.
- 이유: LiDAR 스캔 평면 밖에 있는 **주요 연구 대상**이기 때문.
- 결과: 물리 거리와 가상 위험 정보를 별도 관리; 잘못된 거리 대응 테스트 필수.

## ADR-003 — Jev는 필수 경로에서 제외
- 결정: 로컬 tiny model을 핵심 경로로 사용, 원격 Jev는 사용자가 명시 허용한 경우만 shadow 비교.
- 이유: 네트워크 의존성·지연·개인 영상 외부 전송·API 비용.
- 결과: Jev가 없어도 전체 MVP 평가/시연 가능.

## ADR-004 — Pi 수집 + 노트북 YOLO
- 결정: 기존 Pi ROS2 환경 우선 유지. RTX 노트북에서 영상 추론/평가.
- 이유: 초기 파인튜닝/추론 시간 단축과 개발기간 안정성.
- 대안: Pi-only 최적화는 별도 논문 확장으로 보류.

## ADR-005 — 학습과 시험은 세션 단위 분리
- 결정: adjacent frames random split 금지, group-split.
- 이유: 연속 프레임의 데이터 누수와 과장된 정확도 방지.

## 변경 기록 템플릿

```text
날짜 | ADR ID | 기존 -> 변경 | 증거/테스트 | 장단점 | 승인/구현 담당
```

문서 변경으로 데이터 계약·라벨·시스템 출력을 바꾸는 경우, 관련 `docs/09_*`, tests, 모델 버전 및 평가 결과를 함께 수정한다.

## ADR-006 (2026-11-24) — 계약 타입은 표준 라이브러리 dataclass + 자체 엄격 검증기
- 결정: pydantic 없이 `@dataclass(frozen=True, kw_only=True)` + `src/yll/_record.py` 검증기. 같은 정의에서 JSON Schema(`schemas/`)를 생성한다.
- 이유: ROS Humble(Python 3.10)과 Colab 양쪽에서 의존성 충돌 없이 import. bool≠int, 문자열 숫자·NaN 거부 같은 엄격성 필요. Codex 등 다른 구현과 언어 중립 계약 공유.
- 결과: 필수 의존성은 PyYAML뿐. `python -m yll.schema --check`와 테스트가 스키마 파일 드리프트를 막는다.

## ADR-007 (2026-11-24) — 데이터 계약 v1 확정 (docs/09 예시 대비 추가 사항)
- 추가 필드: `VisionDetectionFrame.calibration_id/inference_started_ns/inference_finished_ns`(선택), `ScanFrameRef.ray_count`(선택), `FusedObject.decision`(선택), `EvaluationEvent.schema_version/time_domain`(필수).
- 새 계약: `LidarCluster`, `FusionCandidate`, `FeatureLabel`, `CalibrationRecord`, 메모리 전용 `LaserScanSample`.
- 불변식: 상태별 허용 거리 출처 표(docs/09 부록). 기본값이 `None`인 필드만 JSON에서 생략 가능.
- 이유: docs/06·08의 출력 계약과 공통 규칙(모든 시각에 `time_domain`, `schema_version` 보존)을 v1에 반영. 아직 v1 산출물이 없어 버전 증가 없이 확정.

## ADR-008 (2026-11-24) — 프로젝트명 YLL, 패키지 `yll`
- 기존 -> 변경: `Vertical Blind-Spot Fusion` / `src/vertical_fusion` -> `YLL (YOLO–LiDAR–Lightweight AI)` / `src/yll`.
- 이유: 사용자 지시, GitHub 저장소 `Protocol314/YLL`과 이름 일치. 로컬 최상위 폴더 이름은 바꾸지 않았다.

## ADR-009 (2026-11-24) — YOLO26n 학습·추론은 Colab 우선, 결과는 manifest로 인계
- 결정: GPU 연동 실험은 [`YLL_colab_yolo26n_lidar.ipynb`](../archive/notebooks/YLL_colab_yolo26n_lidar.ipynb)에서 하고 `handoff_manifest.json`으로 돌려받는다. 템플릿의 현재 보관 위치와 장애물 학습 실행본은 [docs/21](21_COLAB_HANDOFF.md)에 있다.
- 이유: 로컬 Python 3.14의 torch가 CPU 전용(2.15.0+cpu). Colab 작업은 Claude/Codex 밖에서도 진행될 수 있으므로 계약 변환을 `yll.vision.frame_from_arrays` 하나로 고정.
- 결과: 노트북 산출물은 촬영 시각이 있을 때만 계약 JSONL이 된다. Colab 처리 시간은 실시간 지연으로 쓰지 않는다.

## ADR-010 (2026-11-24) — ROS 없는 세션 디렉터리 형식과 도착 시각 기준 재생
- 결정: `session.json`(SessionManifest, 파일별 SHA256) + `scans.jsonl`(ScanFrameRef) + `scans.f32`(원본 ranges float32 LE) + `vision.jsonl` + 선택 `calibration.json`. 기존 세션 디렉터리는 덮어쓰지 않는다.
- 원본 보존: LaserScan ranges는 float32이므로 float32로 손실 없이 저장. float32로 표현되지 않는 값은 기록 거부. NaN/±Inf도 그대로. 스캔별 `ranges_sha256`과 파일 SHA256을 재생 시 검증.
- 재생 순서: 도착 시각(스캔 = 끝 광선 시각, 검출 = `inference_finished_ns`) 기준, LiDAR 시계로 환산. 센서별 촬영 시각 역행은 기록은 하되(`stamp_reversals`) 재생에서 거부.
- 짝짓기: 촬영 시각을 덮는 스캔이 도착할 때까지 기다리고, `max_observation_age_ms`가 지나면 그 시각에 판정(EXPIRED). 처음 구현(도착 즉시 판정)은 덮는 스캔이 끝나기 전에 판정해 잘못된 TIME_SKEW_EXCEEDED가 나왔다(테스트로 발견).
- 이유: rosbag2는 ROS 환경이 필요하고 Colab·Windows에서 읽기 어렵다. 같은 형식으로 mock·rosbag2·직접 수집을 모두 받는다.
- 결과: `python -m yll.mock.session`, `python -m yll.capture.replay`. rosbag2 → 세션 변환(`tools/rosbag_to_session.py`)은 ROS 환경에서 미검증.

## ADR-011 (2026-11-24) — 최종 시연은 보드 단독, Pi 4B 측정 후 가속기 판단
- 결정(사용자): 최종 시연은 노트북 없이 보드만으로 동작해야 한다. ADR-004(Pi 수집 + 노트북 YOLO)는 **개발 단계** 구성으로만 유지.
- 순서: ① 보유한 Pi 4B 8GB에서 YOLO26n NCNN/ONNX(입력 320·640) CPU 추론을 측정 → ② 요구 갱신율에 못 미치면 가속기(Pi 5 + AI HAT, Jetson Orin Nano) 구매 검토. 측정 전 구매하지 않는다.
- 런타임 후보: Ultralytics 가이드는 Pi에서 NCNN을 권장(docs/18 #28). x86 PC CPU에서는 ONNX Runtime이 NCNN보다 빨랐다(입력 320 추론 5.5 ms vs 13.8 ms, `results/summaries/bench/pc_cpu`). ARM에서의 순위는 Pi에서 직접 잰다.
- Pi 환경: Ubuntu 22.04 arm64 / Python 3.10용으로 `tools/pi/requirements-edge.txt` 고정(ultralytics 8.4.218, torch 2.14.1+cpu, ncnn 1.0.20261020, onnxruntime 1.23.2, numpy 2.2.6). PC에서 해석만 했고 Pi 설치는 미검증.
- 발견: Ultralytics는 `.pt` 예측에서만 직사각형 letterbox(`rect`)를 쓴다. 고정 크기로 내보낸 모델과 비교하면 같은 이미지에서 신뢰도가 최대 0.18 달랐다. `rect=False`로 맞추면 PyTorch·ONNX·NCNN 검출이 일치(IoU 1.0, 신뢰도 차 0.0, 이미지 1장). 평가·Colab 추론도 `rect=False`로 통일.
- 우노는 감지 경로에서 제외했다. [초기 하드웨어 검토](../archive/docs/23_HARDWARE_BOM.md)의 메모리·입력 비교와 [구매 목록의 경고 출력 구성](26_HARDWARE_LIST.md)을 참고한다.

## ADR-012 (2026-11-24, 확정) — 배송 대기 중 YOLO 사전학습은 Open Images 부분집합, 2클래스
- 결정(사용자 확정, 1단계 공개 데이터 사전학습): 장비가 오기 전 YOLO26n을 Open Images V7 일부로 사전학습한다. 기본 출력 클래스는 `obstacle`·`person` 2개(`configs/datasets/openimages_obstacles.yaml`). 낮은/매달린 구분은 이미지 클래스가 아니라 LiDAR·기하·판단 모델이 맡는다.
- 이유: 공개 사진으로 "레이저 평면 아래/위"를 라벨할 수 없다(docs/10). 후보 검출기는 놓치지 않는 것이 중요하고 오탐은 융합이 거른다.
- 대안: docs/10의 4클래스안(obstacle_low/obstacle/obstacle_overhang/person). 직접 촬영 데이터로 라벨할 때 다시 판단한다. 직접 촬영 박스는 `obstacle`로 라벨하고 실측 높이·`blind_spot_type`은 ObjectGT에 남기므로, 나중에 4클래스 라벨을 재라벨링 없이 만들 수 있다. 비교는 YOLO mAP가 아니라 장애물 클래스를 합친 사각지대 유형별 미탐률로 한다.
- 결과: 공개 데이터 점수는 우리 장면 성능이 아니다. 직접 촬영 시험 세트에서 개선이 없으면 공개 데이터를 섞지 않는다.

## ADR-013 (2026-11-27) — 실제 YOLO와 합성 기하를 결합한 조건부 학습 시험
- 결정: 사용자 제공 YOLO26n 가중치 SHA-256을 확인하고, 동일한 도식 장면 기하에서 생성한 RGB·2D LiDAR·독립 충돌 정답으로 후보별 로지스틱 회귀를 학습한다. 영상–LiDAR 정합 및 확정 거리·대응 신뢰도를 모델이 직접 학습했다고 주장하지 않는다.
- 이유: 실측 하드웨어가 없을 때도 실제 검출기 출력을 기존 순수 Python 대응·특징 경로와 연결하되, 임의 사진과 무관한 LiDAR/라벨을 이어 붙여 실측처럼 오인하지 않기 위함이다.
- 분할: 검출 전에 세션/장면/합성 물체 계열을 묶어 분할하며 이미지 바이트 중복은 분할 간 거부한다. 유사한 직육면체 렌더러가 모든 분할에 사용되어 실세계 독립 일반화 근거는 아니다. 검출·정답 미매칭과 미검출은 별도 기록한다.
- 환경: 추가 다운로드나 새 필수 core 의존성 없음. 기존 `.[vision]` 환경의 Ultralytics 8.4.218, NumPy 2.5.4, Pillow 13.0.0, Python 3.12.13을 사용했다(설치된 패키지 메타데이터에서 Ultralytics의 NumPy·Pillow 의존성을 확인). 함수 수준 지연 import 및 선택 테스트 skip으로 vision 미설치 core 경로를 유지한다. Python 3.10·ROS·Colab은 미검증.
- 증거: [보관된 v1 실험](../archive/docs/25_YOLO_SYNTHETIC_EXPERIMENT.md), `results/summaries/yolo_synthetic/20261127_cpu_v1/audit.json`과 로컬 raw JSONL; 48개 도식 장면, 후보 37개. 개발 중 test 결과 노출로 blind test 아님.

## ADR-014 (2026-11-27) — 합성 미검출 진단과 외관 조합 사전 분할
- 결정: 기존 학습 분할의 미검출만 진단하고, 별도 개발용 외관 조합과 사전 지정된 최종 시험 조합을 나눠 동일 장면 기하에서 실제 YOLO와 합성 LiDAR·독립 GT를 연결한다. 경량 위험 점수만 재학습하며 YOLO 가중치와 실험 confidence 기준은 유지한다.
- 이유: 기존 단색 도식 렌더의 외관 의존성과 YOLO 미검출을 조사하면서 검출 누락을 모델 평가에서 숨기지 않기 위함이다. 낮은 confidence 재추론은 진단용이며 운용 임계값 변경의 근거로 사용하지 않는다.
- 증거: [docs/23](23_SYNTHETIC_MISS_AND_DIVERSITY.md), 로컬 진단 원본, 고정된 `plan.json`, `audit.json`, 개별 로그 및 두 회 실행 SHA 일치. 같은 렌더러·높이 조건을 공유하고 현장 데이터는 없으므로 실세계 blind/generalization 결과가 아니다.

## ADR-015 (2026-12-03) — Pi 현장 관측과 원본 기록 분리

- 기본 설정은 Pi 내부 ROS 2 Humble과 읽기 전용 LAN 웹이다. 웹용 LiDAR는 0.5초 수신 구간의 방향별 최단 반사를 보존한다. 카메라 추론은 최신 프레임을 골라 Pi에서 실행하며 저속 JPEG와 같은 프레임의 숫자 검출 정보만 브라우저로 간다. rosbag2는 별도 프로세스에서 원본 토픽을 받는다.
- 기하 대응은 외부 보정, 센서 프레임·해상도, 광선별 시간, 실측 시각차를 확인한 경로에서 수행한다. IPPE는 정지 표적의 평면 대응 후보를 적합하고 독립 대응점의 오차를 따로 계산한다. 화면의 근접 기준은 실험 시작값이다.
- Windows 확인 환경은 Python 3.12.13, OpenCV 5.1.0, NumPy 2.5.4, Ultralytics 8.4.218, ncnn 1.0.20261020이다. 코어 의존성은 추가하지 않았다. Pi에서는 Humble의 `rclpy`와 USB 카메라 드라이버를 apt로 설치하고, 이미 고정한 [보드 추론 환경](../tools/pi/requirements-edge.txt)을 사용한다. Pi 패키지 버전과 속도는 [현장 절차](27_PI_FIELD_PROCEDURES.md)에서 확인한다.

## 변경 기록

```text
2026-11-24 | ADR-006/007 | 코드 없음 -> PHASE 01 스캐폴드 | pytest 87 passed, ruff 통과 (Python 3.12.13, pytest 9.2.0, ruff 0.17.6, jsonschema 4.x) | 의존성 최소 / 검증기 자체 유지 필요 | Claude Code
2026-11-24 | ADR-008 | vertical_fusion -> yll | 이름 변경 후 pytest 87 passed | 문서 경로 일괄 수정 | Claude Code (사용자 지시)
2026-11-24 | ADR-009 | — -> Colab 노트북 + yll.vision 변환기 | pytest 92 passed, 노트북 코드 셀 구문 검사 통과(Colab 실행은 미검증) | Colab 환경 차이 위험 | Claude Code (사용자 지시)
2026-11-24 | ADR-009 보완 | 로컬 GPU 없음 -> .venv에 torch 2.14.1+cu126 / torchvision 0.29.1+cu126 / ultralytics 8.4.218 | cuda:0 RTX 4060, YOLO26n 예제 1장 추론 | 드라이버 556.12(CUDA 12.5)에서 cu126 동작, cu130 불가 / 시스템 Python 3.14 환경은 그대로 | Claude Code (사용자 결정)
2026-11-24 | ADR-010 | — -> 세션 기록·재생, LiDAR 광선 정규화, 시간 짝짓기, ROS 메시지 변환(덕 타이핑) | pytest 132 passed, mock 세션 CLI→재생 CLI 실행 | ROS·rosbag2·Pi 스크립트 미검증 | Claude Code
2026-11-24 | ADR-009 보완 | 노트북 셀 ③ `!git`(실패해도 진행) -> subprocess check=True + 예전 clone 감지 + RESET_CLONE | 사용자 Colab 오류 보고, 로컬 셀 10/10 실행 | Colab 런타임 미검증 | Claude Code
2026-11-24 | (제안) | 우노에 YOLO 배치 검토 -> 우노는 경고 출력 전용 권장 | YOLO26n 실측: 파라미터 2,572,280, 1.54 GFLOPs@320 vs 우노 32 KB 플래시/2 KB SRAM (docs/25) | 사용자 결정 대기 | Claude Code
2026-11-24 | ADR-011 | 보드 배치 미정 -> 보드 단독(Pi 4B 측정 우선) | YOLO26n NCNN/ONNX 내보내기, PC CPU 형식 간 검출 일치, Pi 패키지 해석 | Pi 실측 없음 / NCNN 내보내기 중 ultralytics가 pnnx를 20260526으로 자동 조정 | Claude Code (사용자 결정)
2026-11-24 | 문서 정리 | docs 27개 -> 24개: 09(Jev 비교) -> 08 마지막 절, 26(데이터셋 확보) -> 11 마지막 절, 23(실행 로드맵) 삭제 (CUDA 설치 명령 -> README, 개발 환경 -> PROJECT_STATUS, 하드웨어 구성 -> 25), 25의 장비표 -> Hardware-List.md | 사용자 요청(중복 문서 간소화), 링크 검사 | 위 변경 기록 속 "docs/23", "docs/26" 표기는 당시 기록으로 남김. 00–22 핵심 문서는 계약이라 유지 | Claude Code (사용자 요청)
2026-11-24 | 번호 재정렬 | 빈 번호(09·23) 제거: 10→09 DATA_AND_INTERFACE_CONTRACTS, 11→10 DATASET_AND_LABELING, 12→11 EVALUATION_PLAN, 13→12 TESTING_AND_SIMULATION, 14→13 PERFORMANCE_DEPLOYMENT, 15→14 RISKS_SAFETY_LICENSE, 16→15 14_DAY_PLAN, 17→16 ENGINEERING_BACKLOG, 18→17 ACCEPTANCE_CRITERIA, 19→18 ALGORITHMS_PSEUDOCODE, 20→19 REFERENCES, 21→20 ADR_AND_CHANGELOG, 22→21 FINAL_REPORT_TEMPLATE, 24→22 COLAB_HANDOFF, 25→23 HARDWARE_BOM | 사용자 요청, git mv + 저장소 전체 참조 치환(40개 파일), 링크 검사 | **이 줄 위의 기록 속 docs 번호는 재정렬 전 번호다.** DOCUMENT_MANIFEST 원본 해시표도 원본 이름 유지 | Claude Code (사용자 요청)
2026-11-24 | 구매 목록 | Hardware-List.md 부품 내용 -> 견적서(디바이스마트·아이씨뱅큐) 품목·금액으로 교체 | 견적서 원본은 개인정보 포함이라 `/하드웨어 견적/` .gitignore | 견적 Pi 단가 185,000원(상품 페이지 167,000원과 다름) | Claude Code (사용자 요청)
2026-11-24 | ADR-012(제안) | — -> Open Images 장애물 부분집합 구성기 + Colab 학습 노트북 | 단위 테스트 9개, 실제 dry-run, 클래스당 2장 다운로드 + 1 epoch, 노트북 로컬 9/9 | 끝난 학습 재실행 시 Ultralytics가 coco8로 학습하던 문제 → 체크포인트 epoch=-1이면 재학습 안 함 | Claude Code (사용자 요청: 배송 대기 1주 계획)
2026-11-24 | ADR-012 확정 | 제안 -> 확정 (1단계 공개 데이터 사전학습 2클래스) | 기본 설정 dry-run: 이미지 7,169장(학습 6,058 / 검증 1,111), 약 2.2 GB 추정 | Box 이미지 244장으로 적음 → 필요하면 train 분할 추가 | 사용자 결정
2026-12-01 | 14만 장 Colab 본학습 | 원본 실행과 시간 측정에 사용한 Ultralytics 8.4.219로 고정. 해당 버전의 체크포인트로 epoch·옵티마이저를 복원 | 공식 8.4.219 휠, Windows Python 3.12.13·torch 2.14.1+cu126·RTX 4060에서 소형 데이터 중단·재개 시험 통과 | Colab·Drive의 실제 장시간 실행과 14만 장 성능은 미검증 | Codex
```
