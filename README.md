# YLL (YOLO–LiDAR–Lightweight AI)

RPLIDAR C1과 RGB 카메라를 Raspberry Pi 4에서 함께 구동해 2D LiDAR의 수직 사각지대에서 장애물 미탐을 줄일 수 있는지 연구한다. YOLO26n은 영상에서 장애물 후보를 검출하고, 로컬 로지스틱 회귀 모델은 영상과 LiDAR의 대응 후보에 비교용 점수를 붙인다. [연구 개요](docs/00_PROJECT_BRIEF.md) · [현재 상태와 다음 작업](PROJECT_STATUS.md) · [Git 기록 아카이브](yll-code/README.md)

## Raspberry Pi 4 현장 구동

[실행 런북 Markdown](docs/13_PI_WEEKEND_RUNBOOK.md) · [실행 런북 HTML](docs/13_PI_WEEKEND_RUNBOOK.html) · [설치·보정·녹화 절차](archive/docs/27_PI_FIELD_PROCEDURES.md)

Ubuntu 22.04·ROS 2 Humble을 설치한 Pi 4B에 **14만 장 데이터셋의 Epoch 100 YOLO26n**을 320px NCNN으로 배포했다. 모델은 Pi의 `~/yll-models/yll_140k_epoch100/last_320_ncnn_model`에 있다. 재부팅 후에는 [Pi 올인원 실행 명령](docs/13_PI_WEEKEND_RUNBOOK.md#pi-ssh에서-올인원-실행)으로 카메라·LiDAR·웹을 시작한다. HTML 런북은 내려받은 저장소에서 브라우저로 열 수 있다.

같은 네트워크의 허용된 PC에서 [Pi 대시보드](http://192.168.43.180:8765/)에 접속한다. 12월 8일 실기기에서 AI ON으로 `person`·`obstacle` 박스를 확인했다. AI OFF에서는 새 YOLO 추론이 중단되고 영상과 LiDAR가 계속 갱신됐다. [검증 기록](docs/13_PI_WEEKEND_RUNBOOK.md#ai-전환-확인)

다음 현장 작업은 [내부 보정](archive/docs/27_PI_FIELD_PROCEDURES.md#모니터-내부-보정), 독립 표적을 쓴 외부·시간 보정, [첫 세 장면의 rosbag 녹화](archive/docs/27_PI_FIELD_PROCEDURES.md#7-첫-3개-장면-녹화)다. 녹화에는 [현장 수집 체크리스트](checklists/FIELD_CAPTURE.md)를 사용한다. 현장 정확도와 장시간 지연은 측정 대기다.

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

[14만 장 데이터 준비](notebooks/YLL_colab_openimages_140k_dataset.ipynb) → [본학습·재개](notebooks/YLL_colab_yolo26n_140k_finetune.ipynb) → [Epoch 100 모델 변환·배포](archive/docs/27_PI_FIELD_PROCEDURES.md#54-yolo와-경량-판단-모델) 순서로 진행했다. 원본 `last.pt`와 내보내기 결과는 로컬 `weights/`에 둔다. [Colab 실행·인계 절차](docs/11_COLAB_HANDOFF.md)

사람·차량·생활용품의 박스 검출과 벽·바닥·도로·보도의 픽셀 분할은 [현장 인식 추가학습 노트북](notebooks/YLL_colab_yolo26n_scene_finetune.ipynb)에서 실행한다. 데이터셋 비교, 표본 준비, 모델별 검증, 320px NCNN 변환 절차가 있다.

## 에이전트 작업

공통 계약과 작업 순서는 [AGENTS.md](AGENTS.md), Claude Code 진입점은 [CLAUDE.md](CLAUDE.md)에 있다. 구현 단계나 담당자를 바꿀 때는 아래 작업 프롬프트와 프로젝트 상태를 사용한다.

## 문서 찾아보기

| 목적 | 문서 |
|---|---|
| 연구 목표·범위·핵심 가설 | [00](docs/00_PROJECT_BRIEF.md), [01](docs/01_REQUIREMENTS_SCOPE.md), [02](docs/02_RESEARCH_AND_NOVELTY.md) |
| 시스템 순서도·센서 보정 | [03](docs/03_SYSTEM_ARCHITECTURE.md) |
| ROS 2 시간·QoS·YOLO 영상 처리와 LiDAR 대응 | [04](docs/04_ROS2_YOLO_PIPELINE.md), [05](docs/05_LIDAR_ASSOCIATION.md) |
| Pi 성능·배포와 실험 안전·라이선스 | [06](docs/06_PERFORMANCE_DEPLOYMENT.md), [07](docs/07_RISKS_SAFETY_LICENSE.md) |
| 구현 수식·의사코드와 IEEE 참고문헌 | [08](docs/08_ALGORITHMS_PSEUDOCODE.md), [09](docs/09_REFERENCES.md) |
| 연구 보고서와 Colab 인계 | [10](docs/10_FINAL_REPORT_TEMPLATE.md), [11](docs/11_COLAB_HANDOFF.md) |
| 합성 실험·미검출 진단·대시보드 | [12](docs/12_SYNTHETIC_EXPERIMENTS.md) |
| Pi 실행과 AI 토글 | [13 Markdown](docs/13_PI_WEEKEND_RUNBOOK.md), [13 HTML](docs/13_PI_WEEKEND_RUNBOOK.html) |

[프로젝트 상태](PROJECT_STATUS.md) · [구현 시작·재개](prompts/00_MASTER_START.md) · [작업 인수인계](prompts/CONTEXT_HANDOFF.md) · [독립 연구 검토](prompts/INDEPENDENT_REVIEW.md) · [현장 수집 체크리스트](checklists/FIELD_CAPTURE.md)

## 저장소 구조

```text
.
├── docs/                     # 현행 설계·실험·구동 가이드 00–13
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

로컬 벤치마크 입력은 `data/bench/bus.jpg`, 기본 가중치는 `weights/yolo26n.pt`에 둔다. 견적서 원본과 센서 확인 자료는 각각 `data/hardware/quotes/`, `data/hardware/checks/`에 모은다. 자료·가중치는 `.gitignore`의 제외 규칙을 따른다. [보관 문서](archive/docs/) · [실험 안전과 공개 범위](docs/07_RISKS_SAFETY_LICENSE.md)
