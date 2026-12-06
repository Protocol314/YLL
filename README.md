# YLL (YOLO–LiDAR–Lightweight AI)

RPLIDAR C1과 RGB 카메라를 Raspberry Pi 4에서 함께 구동해 2D LiDAR의 수직 사각지대에서 장애물 미탐을 줄일 수 있는지 연구한다. YOLO26n은 영상에서 장애물 후보를 검출하고, 로컬 로지스틱 회귀 모델은 영상과 LiDAR의 대응 후보에 비교용 점수를 붙인다. [연구 개요](docs/00_PROJECT_BRIEF.md) · [현재 상태와 다음 작업](PROJECT_STATUS.md) · [Git 기록 아카이브](yll-code/README.md)

## Raspberry Pi 4 현장 구동

[실행 런북 Markdown](docs/25_PI_WEEKEND_RUNBOOK.md) · [실행 런북 HTML](docs/25_PI_WEEKEND_RUNBOOK.html) · [설치·보정·녹화 절차](docs/27_PI_FIELD_PROCEDURES.md)

Ubuntu 22.04·ROS 2 Humble 환경에서 [단일 실행기](tools/pi/run_sensors.py)로 두 센서와 LAN 대시보드를 시작한다. Pi에서 C1과 USB 카메라의 동시 수신 및 1:1 대시보드 적용을 확인했다. HTML 런북은 저장소를 내려받아 브라우저에서 열 수 있다.

**12월 7일 마무리 지점**은 PC 모니터에 패턴을 띄우기 직전이다. **12월 8일**에는 패턴 표시와 촬영부터 시작해 예비 내부 보정을 적용한다. [모니터 내부 보정 절차](docs/27_PI_FIELD_PROCEDURES.md#모니터-내부-보정)

녹화 당일에는 [현장 수집 체크리스트](checklists/FIELD_CAPTURE.md)를 함께 사용한다.

## Windows 설치·시험

```powershell
uv venv .venv --python 3.12
uv pip install --python .venv\Scripts\python.exe -e ".[dev,dashboard]"
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\ruff.exe check src tests tools
.venv\Scripts\python.exe -m yll.schema --out schemas --check
```

`dashboard` 옵션은 합성 재생 시험에 필요한 NumPy·Pillow를 설치한다. 아래 예시는 센서나 가중치 없이 합성 세션을 만든다. 재실행 시 새 세션·출력 이름을 쓴다.

```powershell
.venv\Scripts\python.exe -m yll.mock.session --out data\sessions\MOCK_S001
.venv\Scripts\python.exe -m yll.capture.replay --session data\sessions\MOCK_S001 --out results\replay\MOCK_S001.jsonl
```

### 로컬 GPU 선택 환경

Windows RTX 4060 Laptop에서 확인한 조합이다. CUDA용 PyTorch를 먼저 설치한 뒤 `vision` 옵션을 추가한다. 설치 다운로드는 수 GB다. [개발 환경과 확인 기록](PROJECT_STATUS.md)

```powershell
uv pip install --python .venv\Scripts\python.exe torch==2.14.1+cu126 torchvision==0.29.1+cu126 --index-url https://download.pytorch.org/whl/cu126
uv pip install --python .venv\Scripts\python.exe -e ".[dev,dashboard,vision]"
.venv\Scripts\python.exe -c "import torch; print(torch.__version__, torch.cuda.is_available(), torch.cuda.get_device_name(0))"
```

## Colab 작업

[14만 장 데이터 준비](notebooks/YLL_colab_openimages_140k_dataset.ipynb) → [본학습·재개](notebooks/YLL_colab_yolo26n_140k_finetune.ipynb) 순서로 진행한다. 초기 모델의 변환·인계 산출물은 [기존 학습 실행본](notebooks/YLL_colab_train_obstacles.ipynb)에 있다. [Colab 실행·인계 절차](docs/21_COLAB_HANDOFF.md)

## 에이전트 작업

공통 계약과 작업 순서는 [AGENTS.md](AGENTS.md), Claude Code 진입점은 [CLAUDE.md](CLAUDE.md)에 있다. 구현 단계나 담당자를 바꿀 때는 아래 작업 프롬프트와 프로젝트 상태를 사용한다.

## 문서 찾아보기

| 목적 | 문서 |
|---|---|
| 연구 목표·범위·핵심 가설 | [00](docs/00_PROJECT_BRIEF.md), [01](docs/01_REQUIREMENTS_SCOPE.md), [02](docs/02_RESEARCH_AND_NOVELTY.md) |
| 전체 흐름 및 ROS 2 노드 | [03](docs/03_SYSTEM_ARCHITECTURE.md), [05](docs/05_ROS2_TIMING_AND_QOS.md) |
| 센서 좌표계·보정 검증 기준 | [04](docs/04_CALIBRATION_GEOMETRY.md) |
| YOLO·LiDAR 입력 파이프라인 | [06](docs/06_YOLO26_PIPELINE.md), [07](docs/07_LIDAR_ASSOCIATION.md) |
| 구조화된 융합·경량 AI (선택: Jev 비교 포함) | [08](docs/08_LIGHTWEIGHT_FUSION_AI.md) |
| 메시지·데이터 계약 | [09](docs/09_DATA_AND_INTERFACE_CONTRACTS.md) |
| 데이터셋(YOLO 학습 데이터 확보 방법 포함)·실험·평가 | [10](docs/10_DATASET_AND_LABELING.md), [11](docs/11_EVALUATION_PLAN.md) |
| 테스트·안전 | [12](docs/12_TESTING_AND_SIMULATION.md), [14](docs/14_RISKS_SAFETY_LICENSE.md) |
| Pi 배포·보드 벤치마크·성능 예산 | [13](docs/13_PERFORMANCE_DEPLOYMENT.md) |
| 현재 작업·백로그·인수 기준 | [프로젝트 상태](PROJECT_STATUS.md), [15](docs/15_ENGINEERING_BACKLOG.md), [16](docs/16_ACCEPTANCE_CRITERIA.md) |
| 구현용 수식·의사코드 | [17](docs/17_ALGORITHMS_PSEUDOCODE.md) |
| 연구 출처 | [18](docs/18_REFERENCES.md) |
| 결정 기록·변경 관리 | [19](docs/19_ADR_AND_CHANGELOG.md) |
| 연구 보고서 템플릿 | [20](docs/20_FINAL_REPORT_TEMPLATE.md) |
| Colab 작업·인계 규칙 | [21](docs/21_COLAB_HANDOFF.md) |
| 모의 센서 기반 경량 모델 학습 | [22](docs/22_SYNTHETIC_FUSION_TRAINING.md) |
| 실제 YOLO·합성 LiDAR 실험, 미검출 진단·다양화 | [23](docs/23_SYNTHETIC_MISS_AND_DIVERSITY.md) |
| 합성 장면 통합 대시보드 | [24](docs/24_SYNTHETIC_DASHBOARD.md) |
| Pi 실행 명령·ROS 2 입력·경량 판단 모델 | [25 Markdown](docs/25_PI_WEEKEND_RUNBOOK.md), [25 HTML](docs/25_PI_WEEKEND_RUNBOOK.html) |
| 장비 견적·준비물 | [26](docs/26_HARDWARE_LIST.md) |
| Pi 설치·센서 확인·보정·녹화 세부 절차 | [27](docs/27_PI_FIELD_PROCEDURES.md) |
| 에이전트 작업 요청문 | [구현 시작·재개](prompts/00_MASTER_START.md), [작업 인수인계](prompts/CONTEXT_HANDOFF.md), [독립 연구 검토](prompts/INDEPENDENT_REVIEW.md) |
| 현장 수집 | [녹화·라벨링 체크리스트](checklists/FIELD_CAPTURE.md) |

## 저장소 구조

```text
.
├── docs/                     # 설계·장비·현장 가이드
├── prompts/ · checklists/    # 구현 순서와 현장 점검
├── src/yll/ · tools/         # 융합·대시보드 소스와 실행 도구
├── configs/ · schemas/       # 설정과 데이터 계약
├── tests/ · fixtures/        # 테스트와 합성 입력
├── notebooks/                # 현재 Colab 작업과 인계 실행본
├── results/                  # 실험 기록, 요약만 Git 추적
├── archive/                  # 이전 문서·노트북·프롬프트·체크리스트
├── data/                     # 로컬 입력과 하드웨어 원본, Git 제외
├── weights/                  # 로컬 가중치·내보내기 결과, Git 제외
└── yll-code/                 # Git 기록을 열람하는 별도 웹 앱
```

로컬 벤치마크 입력은 `data/bench/bus.jpg`, 기본 가중치는 `weights/yolo26n.pt`에 둔다. 견적서 원본과 센서 확인 자료는 각각 `data/hardware/quotes/`, `data/hardware/checks/`에 모은다. 자료·가중치는 `.gitignore`의 제외 규칙을 따른다. [보관 문서](archive/docs/) · [실험 안전과 공개 범위](docs/14_RISKS_SAFETY_LICENSE.md)
