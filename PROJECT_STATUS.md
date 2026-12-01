# 프로젝트 상태

> Claude Code·Codex·사람(Colab)이 같은 저장소를 쓴다. 작업을 시작하기 전에 이 파일과 `git log`를 확인하고,
> 끝나면 아래 로그에 사실만 추가한다. 목표치를 결과로 옮겨 적지 않는다.

- 프로젝트명: YLL (YOLO–LiDAR–Lightweight AI), 패키지 `src/yll`
- 소스 코드: **PHASE 01 완료**, **PHASE 02 오프라인 경로 완료**(세션 기록·재생, 광선 정규화, 시간 짝짓기). ROS 2/rosbag2/Pi 스크립트는 미검증
- YOLO26n 로컬 GPU 동작: **확인** (`.venv` torch 2.14.1+cu126, RTX 4060, 예제 이미지 1장 추론·계약 변환). 현장 장애물 검출 성능은 **미측정**
- Colab: 사용자가 YOLO26n 학습과 별도 평가를 실행하고 복구 인계 기록·가중치를 전달했다. 학습 `results.csv`에는 96개 epoch, `args.yaml`에는 목표 100 epoch·patience 30이 기록돼 있다. 사용자 완료 화면은 66 epoch가 최상이고 조기 종료됐다고 보고한다. 재시작 후 평가 기록의 Open Images val mAP50은 0.4321, mAP50–95는 0.2883이다([평가 manifest](results/summaries/colab/recovery_20261126T155859Z_0014d08c/evaluation_manifest.json)). 이는 자체 촬영 장면 점수가 아니며, 복구된 평가 데이터와 원래 학습 데이터의 동일성은 독립 확인 전이다.
- 인계 검증: `best.pt`와 평가·변환 기록, PT→ONNX/NCNN 4종 해시가 일치했다. PC CPU에서 이미지 한 장의 320·640 각 형식 비교 로그는 [bench 기록](results/summaries/bench/colab_20261127/README.md)에 있다. Pi 성능이나 객체 검출 정확도 평가가 아니다.
- 하드웨어: 2026-12-01 사용자 주문 완료(Pi 4B 8GB, 2D LiDAR, USB 카메라, microSD), 수령 대기. 구매 목록은 [`Hardware-List.md`](Hardware-List.md), 첫 부팅·녹화 절차는 [docs/23 §7](docs/23_HARDWARE_BOM.md#7-도착-당일-첫-센서-기록).
- 개발 PC: Windows 11, RTX 4060 Laptop(드라이버 556.12). 프로젝트 `.venv`는 uv 관리형 CPython 3.12.13이다(py 런처의 3.12 항목은 깨져 있음). 시스템 Python 3.14(torch CPU 전용)는 건드리지 않는다. Python 3.10(ROS Humble) 실행은 미검증
- **보드 단독 결정(ADR-011)**: YOLO26n NCNN/ONNX 내보내기와 PC CPU 검출 일치 확인 완료. **Pi 4B 실측 없음** (docs/23 §6 절차)
- LiDAR·카메라 실측 외부 보정: **미실행**
- 실험 데이터 수집: **미실행**
- 실제 Jev API 테스트: **미실행, 선택**
- 정량 성능: 사용자 인계의 Open Images 검증 결과는 있으나, **자체 현장·Pi 지연·융합 성능 측정값은 없음**

## 다음 작업

### 배송 대기 1주 계획 (2026-11-24 수립)

자금 마련·구매·배송까지 약 1주. 그동안 하드웨어 없이 세 갈래를 진행하고, 장비가 오면 곧바로 Pi + ROS 2 실시간 대시보드로 잇는다.

| 갈래 | 내용 | 담당 | 상태 |
|---|---|---|---|
| A. YOLO26n 장애물 검출기 | `notebooks/YLL_colab_train_obstacles.ipynb`: Open Images 일부(**2클래스 obstacle·person 확정**, ADR-012)로 사전학습 → Pi용 NCNN/ONNX → 인계 (docs/22) | 사람(Colab 실행) | 사용자 인계: 학습·검증 및 변환 기록 확보, 해시 일치, PC 1장 변환 스모크 통과. 실제 리그·Pi 검증은 남음 |
| B. 경량 판단 모델 | PHASE 03(투영·군집·대응) → 05(규칙 B0–B3) → 06(특징·LR/MLP). 배송 전에는 **합성 세션으로 파이프라인·사전학습**, 실제 세션이 오면 재학습. 공개 이미지로는 학습 불가(LiDAR+카메라 동시 특징 필요) | 에이전트 | 합성 미검출 진단 후 72장면 다양화·경량 모델 재학습: 정답 매칭 45·미매칭 27. [docs/26](docs/26_SYNTHETIC_MISS_AND_DIVERSITY.md). 실제 대응 신뢰도 학습 및 PHASE 전체 수락은 미완료 |
| C. 통합 대시보드 | 카메라 영상 + YOLO 박스, LiDAR 점(극좌표), 융합 상태·각도 섹터 위험, 진단을 한 화면에. 지금은 재생 세션으로 만들고, 장비가 오면 ROS 2 실시간 입력으로 바꾼다 | 에이전트 | 합성 72장면과 24개 각도 구간을 표시. 0.8m 근접 경고와 낮은 장애물 영상 단독 경고를 브라우저에서 각각 검증 ([docs/27](docs/27_SYNTHETIC_DASHBOARD.md)). ROS 실시간 입력과 실측 검증 대기 |
| D. 장비 도착 후 | Pi에 Ubuntu 22.04 + ROS 2 Humble, `rplidar_ros` C1, USB 카메라(`v4l2_camera`) → ROS 어댑터 → 대시보드 실시간, Pi YOLO 측정(보류 항목), 첫 보정·촬영 | 함께 | 배송 대기 |

다음 순서: 수령 후 Pi에서 두 센서의 토픽과 QoS를 확인하고, 정지 표적 3장면을 기록한다. 보정·동시 수집·독립 정답이 확보되면 실제 세션으로 모델을 평가하고 경고·미확정 처리를 다시 검증한다.

## 보류 중

- **배송 대기:** 수령 후 LiDAR·카메라의 실제 모델명과 장치 경로를 확인한다.
- **(2026-11-24 보류: 라즈베리파이 미준비)** Pi 4B에서 `tools/pi/setup_edge_env.sh` → `tools/pi/bench_edge.sh` 실행, 결과 커밋 → 가속기 필요 여부 판단 (docs/23 §6). PC 쪽 준비(내보내기·기준값·스크립트)는 끝났다.
- **학습 가중치 경로:** `bash tools/pi/bench_edge.sh "$HOME/yll-edge-venv" 50 colab`으로 Colab 변환본을 같은 `best.pt`에서 나온 PC 기준과 비교한다. 기본 호출은 기존 사전학습 모델을 비교한다. 파일 복사 위치는 [docs/23 §6](docs/23_HARDWARE_BOM.md#6-보드-단독-준비-상태와-pi-측정-절차).
- **(같은 이유로 보류)** Pi에서 `bash tools/pi/inspect_ros_env.sh` 실행(읽기 전용) → `configs/hardware.yaml`·`configs/ros.yaml` TODO 채우기.
- Pi가 준비되면 위 두 작업부터 재개한다. 보류 중에도 가속기 구매는 하지 않는다(ADR-011: 측정 전 구매 금지).

## 작업 로그

```text
YYYY-MM-DD | 수행자/에이전트 | 단계 ID | 커밋 ID | 테스트 명령 | 결과 | 블로커
2026-11-24 | Claude Code | PHASE 01 (CORE-001~003) | 첫 커밋 | .venv\Scripts\python.exe -m pytest -q | 92 passed (Windows, Python 3.12.13) | Python 3.10·Linux 미검증
2026-11-24 | Claude Code | 이름 변경 YLL / Colab 노트북 / yll.vision 변환기 | 첫 커밋 | ruff check src tests | 통과 | Colab 실행 미검증
2026-11-24 | Claude Code | 로컬 GPU 환경 (.venv: torch 2.14.1+cu126, ultralytics 8.4.218) | 39b2c53 이후 | torch.cuda.is_available(); YOLO26n bus.jpg 추론 | GPU 동작 확인(측정 아님) | 드라이버 556.12는 CUDA 13 빌드 불가
2026-11-24 | Claude Code | PHASE 02 (SYNC-001, CAP-001·LID-001 일부) | 이 커밋 | .venv\Scripts\python.exe -m pytest -q | 132 passed, mock→replay CLI 실행 | ROS·rosbag2·Pi 미검증
2026-11-24 | Claude Code | Colab 노트북 셀 ③ 수정 + 로컬 전체 실행 검증, docs/25 장비 목록 | 이 커밋 | tools/check_colab_notebook.py | 코드 셀 10/10 통과 | Colab 런타임 미검증
2026-11-24 | Claude Code | ADR-011 보드 단독: NCNN/ONNX 내보내기, bench 도구, Pi 스크립트 | 이 커밋 | tools/bench_yolo.py (PC CPU) | 형식 간 검출 일치(이미지 1장) | Pi 실측 없음
2026-11-24 | Claude Code | 문서 정리: docs/09→08, docs/26→11 병합, docs/23 삭제(내용은 README·PROJECT_STATUS로), docs/25 장비표→Hardware-List.md | 이 커밋 | pytest -q, 링크 검사 | 문서 27→24개 | —
2026-11-24 | Claude Code | docs 번호 재정렬(00–23 연속, 대응표는 docs/20 변경 기록), Hardware-List를 견적서 품목으로 교체, 견적서 원본 .gitignore | 이 커밋 | pytest -q, ruff, 링크 검사 | 위 줄까지의 docs 번호는 재정렬 전 번호 | —
2026-11-24 | Claude Code | 갈래 A: Open Images 장애물 부분집합 구성기(yll.datasets.openimages) + Colab 학습 노트북 | 이 커밋 | pytest -q (141 passed), 실제 Open Images dry-run(validation), 클래스당 2장 실다운로드 + 로컬 1 epoch, 노트북 셀 9/9 로컬 실행 | 끝난 학습 재실행 시 coco8로 학습되던 버그 수정 | Colab 런타임 미검증
2026-11-26 | Codex | PHASE 03 일부 및 Colab 학습 인계 보호 | 이 커밋 | .venv\Scripts\python.exe -m pytest -q; .venv\Scripts\ruff.exe check src tests; .venv\Scripts\python.exe -m yll.schema --out schemas --check | 152 passed, Ruff·스키마 검사 통과; 합성 광선 영상 투영 및 캐시·학습 기록 일치 검사 추가 | 당시 실제 Colab 및 하드웨어 미검증; 군집·대응·시간 게이트·camera-only 출력·판단 모델 미구현
2026-11-26 | Codex | PHASE 03·05·06 합성 경로 일부 | 이 커밋 | .venv\Scripts\python.exe -m pytest -q; .venv\Scripts\ruff.exe check src tests; .venv\Scripts\python.exe -m yll.schema --out schemas --check; .venv\Scripts\python.exe -m yll.synthetic_training --config configs/synthetic_training.yaml --out results/synthetic/model-v2.json | 177 passed, Ruff·스키마 통과; 합성 48개 예제로 모델 학습·산출물 생성 | 같은 장면 템플릿 반복; 실제 Colab·센서·보정·성능 미검증; B0–B3 비교·섹터 출력 등 수락 기준 미완료
2026-11-27 | Codex | Colab 인계 무결성 및 PC 변환 스모크 | 91fe49f + 미커밋 결과 | tools/bench_yolo.py PT·ONNX·NCNN 각 320/640, 3 warmup·10 runs; SHA-256 대조 | best.pt·인계 기록·변환 4종 해시 일치; 이미지 1장 각 크기별 7건 전부 대응, 세부 결과 results/summaries/bench/colab_20261127/ | 데이터셋 동일성 독립 미확인; 실환경 정확도·Pi·융합 성능 미측정
2026-11-27 | Codex | PHASE 03·05·06 실제 YOLO+합성 LiDAR 연결 일부 | 91fe49f + 미커밋 소스 | .venv\Scripts\python.exe -m pytest -q; .venv\Scripts\ruff.exe check src tests; .venv\Scripts\python.exe -m yll.schema --out schemas --check; .venv\Scripts\python.exe -m yll.yolo_synthetic_experiment --config configs/yolo_synthetic_experiment.yaml --out-dir results/summaries/yolo_synthetic/20261127_cpu_v1 | 193 passed, Ruff·스키마 통과; 48장면 중 37 유일 대응, 11 미검출; 후보별 위험 점수 학습, score 변경에 의한 보호 상태 변동 0 | 도식 환경 공유·test 노출로 일반화/blind test 불가; 실제 측정·대응 신뢰도 모델·전체 수락 미완료
2026-11-27 | Codex | 합성 미검출 원인 탐색·다양화 재학습 | 91fe49f + 미커밋 소스 | .venv\Scripts\python.exe -m pytest -q; .venv\Scripts\ruff.exe check src tests; .venv\Scripts\python.exe -m yll.schema --out schemas --check; .venv\Scripts\python.exe -m yll.yolo_synthetic_experiment --config configs/yolo_synthetic_diverse.yaml --out-dir results/summaries/yolo_synthetic/20261127_diverse_v2 | 210 passed, Ruff·스키마 통과; v1 train 미검출 7개 외관 대비; v2 72장면 중 정답 매칭 45·미매칭 27, model 학습, 2회 raw·model SHA 일치 | 도식 렌더러 공유, 실제 독립 데이터·Pi·융합 성능 미검증; 시험 정답 미매칭 9 중 위험 7
2026-11-27 | Codex | Colab·합성 연구 인계 기록 정리 | 이 커밋 | .venv\Scripts\python.exe -m pytest -q; .venv\Scripts\ruff.exe check src tests; .venv\Scripts\python.exe -m yll.schema --out schemas --check | 210 passed, Ruff·스키마 확인; Colab 인계·합성 원본과 진단 로그·v1 변경 전 소스 2개 보존 | 기존 실험 출처는 91fe49f + 당시 미커밋 소스이며 자체 실측 데이터·Pi·실세계 성능은 미검증
2026-11-27 | Codex | 합성 통합 대시보드 일부 | 이 커밋 | .venv\Scripts\python.exe -m pytest -q; .venv\Scripts\ruff.exe check src tests; .venv\Scripts\python.exe -m yll.schema --out schemas --check; node --check src/yll/dashboard/web/app.js | 225 passed, Ruff·스키마·JS 구문 통과; 브라우저에서 1→2번 장면 전환, 카메라·스캔·융합 출력 확인 | 각도별 위험 출력 미제공; 실제 하드웨어·ROS·Pi·Python 3.10 미검증
2026-11-29 | Codex | 합성 재생 각도별 위험 | 이 커밋 | .venv\Scripts\python.exe -m pytest -q, Ruff·스키마 확인, node --check src/yll/dashboard/web/app.js | 230 passed, 72장면과 0.8m 근거리 시험, 장면 HTTP 응답 및 DOM 모의 검증 통과 | 실제 센서 검증 대기, 브라우저 미리보기 연결 시간 초과
2026-11-29 | Codex | 대시보드 0.8m 검증 장면 선택 | 이 커밋 | .venv\Scripts\python.exe -m pytest -q, Ruff·스키마 확인, node --check src/yll/dashboard/web/app.js, Chromium 145 브라우저 시험 | 232 passed, 0°~+15° 경고 0.80m·후방 무반사 미확정 실화면 표시, 기록 재생 위치 복원 | 실측 검증 대기
2026-11-29 | Codex | 대시보드 낮은 장애물 검증 장면 | 이 커밋 | .venv\Scripts\python.exe -m pytest -q, Chromium 145 브라우저 시험, Ruff·스키마 확인, node --check src/yll/dashboard/web/app.js | 236 passed, 영상 단독 경고와 거리·LiDAR 방향 미확정 표시 확인, 4.0m 벽 반사 분리, 근접 장면과 기록 재생 위치 복원 | 실제 YOLO 추론·실측 검증 대기
2026-12-01 | Codex | Pi 수령 전 점검 및 재생 간소화 | 이 커밋 | python -B -m pytest -q -p no:cacheprovider, Ruff·스키마 확인, yll.mock.session → yll.capture.replay 2회, Git Bash 모의 녹화·벤치 | 236 passed, 20스캔·60영상의 동일 재생 SHA-256, Colab 변환본 4종 해시 일치, 이전 장면 74개 응답 동일, 녹화 실패 처리와 벤치 모델 경로 확인 | Pi 설치·실제 토픽·녹화·지연 미검증
```
