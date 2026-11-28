# YLL (YOLO–LiDAR–Lightweight AI)

YOLO–LiDAR–Lightweight AI Convergence

> 연구 주제: **단일 2D LiDAR의 수직 관측 사각지대 보완을 위한 YOLO 기반 카메라–LiDAR–경량 AI 센서 융합 장애물 탐지 시스템**  
> 문서 패키지 **v1.0.0**(2026-11-17) + 구현 진행 중 · 언어: 한국어 · 대상: **Codex / Claude Code / 사람(Colab)**  
> 저장소: <https://github.com/Protocol314/YLL> · 현재 상태·다음 작업: [`PROJECT_STATUS.md`](PROJECT_STATUS.md) · 구매 목록: [`Hardware-List.md`](Hardware-List.md)

## 설치·시험 (Windows에서 실제 실행해 통과한 명령)

```powershell
uv venv .venv --python 3.12
uv pip install --python .venv -e ".[dev]"
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\ruff.exe check src tests
.venv\Scripts\python.exe -m yll.schema --out schemas --check
```

- 합성 세션을 만들어 재생 로그를 확인하는 명령(장비 불필요, 결과는 실측 아님):
  `.venv\Scripts\python.exe -m yll.mock.session --out data\sessions\MOCK_S001` →
  `.venv\Scripts\python.exe -m yll.capture.replay --session data\sessions\MOCK_S001 --out results\replay\MOCK_S001.jsonl`
- 라즈베리파이: `tools/pi/inspect_ros_env.sh`(읽기 전용 환경 기록), `tools/pi/record_session.sh`(새 rosbag2 기록), `tools/rosbag_to_session.py`(세션 변환). 모두 **미검증**.
- 보드 단독 추론(ADR-011): PC에서 `tools/export_edge_models.py`로 NCNN/ONNX를 만들고, Pi에서 `tools/pi/setup_edge_env.sh` → `tools/pi/bench_edge.sh`로 잰다. 절차: [docs/23 §6](docs/23_HARDWARE_BOM.md). Pi 실측은 아직 없다.
- 핵심 패키지 `src/yll`은 ROS 2·GPU 없이 동작한다(필수 의존성 PyYAML). Python 3.10(ROS Humble) 실행은 아직 검증하지 않았다.
- 로컬 GPU로 YOLO26n을 돌리려면 CUDA torch를 **먼저** 설치한 뒤 `.[vision]`을 설치한다(순서를 바꾸면 ultralytics가 CPU torch를 받아 온다). 수 GB 다운로드다. 가중치(`*.pt`)는 git에 올리지 않는다.

  ```powershell
  uv pip install --python .venv torch==2.14.1+cu126 torchvision==0.29.1+cu126 --index-url https://download.pytorch.org/whl/cu126
  uv pip install --python .venv -e ".[dev,vision]"
  .venv\Scripts\python.exe -c "import torch; print(torch.__version__, torch.cuda.is_available(), torch.cuda.get_device_name(0))"
  ```

  2026-11-24 확인: RTX 4060 Laptop, 드라이버 556.12(CUDA 12.5까지)에서 cu126 빌드가 동작했다. CUDA 13(cu130) 빌드는 이 드라이버로 쓸 수 없다. 이 확인은 예제 이미지 1장 추론으로 한 동작 확인이며 성능 측정이 아니다.
- YOLO26n 추론은 [`notebooks/YLL_colab_yolo26n_lidar.ipynb`](notebooks/YLL_colab_yolo26n_lidar.ipynb), 장애물 학습은 [`notebooks/YLL_colab_train_obstacles.ipynb`](notebooks/YLL_colab_train_obstacles.ipynb)(Open Images 일부, `python -m yll.datasets.openimages`)에서 하고, 결과는 [docs/22](docs/22_COLAB_HANDOFF.md) 규칙대로 인계한다.
- 합성 LiDAR·영상 대응과 경량 판단 모델 학습은 [docs/24](docs/24_SYNTHETIC_FUSION_TRAINING.md) 및 [`notebooks/YLL_colab_synthetic_fusion_train.ipynb`](notebooks/YLL_colab_synthetic_fusion_train.ipynb)를 참고한다. 합성 시험은 실제 장비의 성능 검증이 아니다.
- 학습된 YOLO로 도식 이미지를 실제 추론하고 같은 가상 장면의 LiDAR와 연결하는 시험은 [docs/25](docs/25_YOLO_SYNTHETIC_EXPERIMENT.md)를 참고한다. 이 경로와 위 노트북의 모의 검출기 경로는 다르다.
- 합성 YOLO 미검출 진단과 외관·배경·위치 등을 다양화한 재학습 시험은 [docs/26](docs/26_SYNTHETIC_MISS_AND_DIVERSITY.md)에 기록했다.
- 합성 기록 통합 대시보드: 프로젝트 루트에서 `.venv\Scripts\python.exe -m yll.dashboard.server`를 실행한다. 브라우저가 자동으로 열리며 `Ctrl+C`로 종료한다. NumPy와 Pillow가 없다면 `uv pip install --python .venv -e ".[dashboard]"`로 설치한다. 기록 출처·조작법·한계는 [docs/27](docs/27_SYNTHETIC_DASHBOARD.md)을 참조한다.
- 계약 정본: `src/yll/types.py` → 생성된 `schemas/*.schema.json`. 계약 적합성 사례: `fixtures/synthetic/`.

## 문서 패키지 안내

원래 이 패키지는 **소스 코드를 안전하고 재현 가능하게 만들기 위한 Markdown 설계·실험·작업 지시 문서**로 시작했다. Codex는 `AGENTS.md`, Claude Code는 `CLAUDE.md`를 먼저 읽게 한다. 두 파일은 공통 문서를 참조한다.

### 즉시 시작

1. 프로젝트 폴더를 Codex 또는 Claude Code로 연다.
2. `AGENTS.md` / `CLAUDE.md`와 `docs/00_PROJECT_BRIEF.md`를 읽게 한다.
3. `prompts/00_MASTER_START.md`를 **첫 요청**으로 제공한다.
4. `prompts/01_SCAFFOLD.md`부터 `prompts/08_RELEASE.md`까지 **순서대로 진행**하되 각 단계의 수락 기준을 통과해야 다음 단계로 이동한다.
5. 실제 장비가 없으면 **재현 가능한 합성 입력 및 rosbag2 재생 경로를 먼저 구현**한다. 합성 시험은 실제 성능 결과로 보고하지 않는다.

### 필수 구현 목표(MVP)

- Raspberry Pi 4B / ROS 2 Humble / RPLIDAR C1의 실제 또는 기록된 `/scan` 데이터 수집.
- RGB 카메라 영상의 YOLO26n 객체 탐지. **영상 모델 학습 데이터와 실시간 추론 결과를 혼동하지 말 것.**
- 카메라 내부·외부 보정, 센서별 타임스탬프를 이용한 유효한 시간 정합.
- LiDAR 실측점의 영상 투영과 객체–점 대응의 **모호성 보존**.
- LiDAR에서 보이지 않는 객체도 `camera_only` 위험 후보로 유지; **실측되지 않은 거리 생성 금지**.
- 베이스라인 4종 비교: LiDAR / 카메라 / 규칙 융합 / 경량 학습 융합.
- 정량 평가: 높이별 미탐, 오탐, 잘못된 거리 대응, p50·p95·p99 지연.

### 명시적으로 제외(MVP)

- 단일 2D LiDAR와 RGB 카메라만으로 모든 장애물의 진짜 3D 형상 복원.
- 주행 제어·안전 인증·사람이 탑승한 이동장치에 바로 적용.
- 실제 Jev API의 응답을 매 스캔 기다리는 실시간 필수 경로.
- 근거 없이 특정 정확도·지연을 이미 달성했다고 주장.

## 문서 찾아보기

| 목적 | 문서 |
|---|---|
| 연구 목표·범위·핵심 가설 | [00](docs/00_PROJECT_BRIEF.md), [01](docs/01_REQUIREMENTS_SCOPE.md), [02](docs/02_RESEARCH_AND_NOVELTY.md) |
| 전체 흐름 및 ROS 2 노드 | [03](docs/03_SYSTEM_ARCHITECTURE.md), [05](docs/05_ROS2_TIMING_AND_QOS.md) |
| 센서 장착·캘리브레이션 | [04](docs/04_CALIBRATION_GEOMETRY.md) |
| YOLO·LiDAR 입력 파이프라인 | [06](docs/06_YOLO26_PIPELINE.md), [07](docs/07_LIDAR_ASSOCIATION.md) |
| 구조화된 융합·경량 AI (선택: Jev 비교 포함) | [08](docs/08_LIGHTWEIGHT_FUSION_AI.md) |
| 메시지·데이터 계약 | [09](docs/09_DATA_AND_INTERFACE_CONTRACTS.md) |
| 데이터셋(YOLO 학습 데이터 확보 방법 포함)·실험·평가 | [10](docs/10_DATASET_AND_LABELING.md), [11](docs/11_EVALUATION_PLAN.md) |
| 테스트·성능·안전 | [12](docs/12_TESTING_AND_SIMULATION.md), [13](docs/13_PERFORMANCE_DEPLOYMENT.md), [14](docs/14_RISKS_SAFETY_LICENSE.md) |
| 일정·이슈·인수기준 | [15](docs/15_14_DAY_PLAN.md), [16](docs/16_ENGINEERING_BACKLOG.md), [17](docs/17_ACCEPTANCE_CRITERIA.md) |
| 구현용 수식·의사코드 | [18](docs/18_ALGORITHMS_PSEUDOCODE.md) |
| 연구 출처 | [19](docs/19_REFERENCES.md) |
| 결정 기록·변경 관리 | [20](docs/20_ADR_AND_CHANGELOG.md) |
| 연구 보고서 템플릿 | [21](docs/21_FINAL_REPORT_TEMPLATE.md) |
| Colab 작업·인계 규칙 | [22](docs/22_COLAB_HANDOFF.md) |
| 장비 목록·보드 배치(아두이노 가능성) | [23](docs/23_HARDWARE_BOM.md) |
| 모의 센서 기반 경량 모델 학습 | [24](docs/24_SYNTHETIC_FUSION_TRAINING.md) |
| 실제 YOLO와 합성 RGB·LiDAR 연결 | [25](docs/25_YOLO_SYNTHETIC_EXPERIMENT.md) |
| 합성 YOLO 미검출 진단·다양화 시험 | [26](docs/26_SYNTHETIC_MISS_AND_DIVERSITY.md) |
| 합성 장면 통합 대시보드 | [27](docs/27_SYNTHETIC_DASHBOARD.md) |
| 에이전트 작업 요청문·인수인계·독립 리뷰 | [`prompts/`](prompts/00_MASTER_START.md) |
| 체크리스트 | [`checklists/`](checklists/00_ENVIRONMENT.md) |

## 구현 후 권장 저장소 구조

```text
.
├── AGENTS.md                 # Codex 지침
├── CLAUDE.md                 # Claude Code 지침
├── docs/ prompts/ checklists/  # 이 문서 패키지
├── configs/                  # 장비·노드·모델·평가 파라미터
├── src/yll/      # Python 패키지 / 핵심 로직
│   ├── capture/              # ROS·영상 입력 어댑터
│   ├── calibration/          # 카메라·LiDAR 변환, 검증
│   ├── vision/               # YOLO 추론·추적(선택)
│   ├── lidar/                # 스캔 정규화·군집화
│   ├── association/          # 지리·시간적 연관 후보
│   ├── fusion/               # 규칙 기반 / 학습 모델
│   ├── evaluation/           # 평가·지연·통계
│   └── visualizer/           # RViz / 오버레이
├── ros2_ws/src/             # 필요한 경우만 ROS 패키지
├── tests/{unit,integration,replay}/
├── tools/                    # 기록·학습·분석 실행 스크립트
├── data/                     # 로컬 데이터 (git에서 제외)
└── results/                  # 실험 결과 (요약만 버전 관리)
```

현재 구현된 것: `src/yll/`의 계약·기록/재생·시간 정합·광선 투영·군집/대응 후보·보수적 규칙·특징 추출·합성 장면 생성·경량 모델 학습 경로와 `configs/`, `schemas/`, `fixtures/synthetic/`, `tests/unit/`, `notebooks/`. 실제 센서 보정·수집, 학습된 대응 신뢰도 모델, 전체 B0–B4 평가와 ROS 실시간 노드는 아직 검증하거나 구현하지 않았다. 현재 단계와 증거는 [PROJECT_STATUS](PROJECT_STATUS.md)를 참조한다.

## 검증 표시 규칙

- `FACT`: 공식 문서·논문으로 확인한 사실. 정확한 출처가 `docs/19_REFERENCES.md`에 있어야 한다.
- `DESIGN`: 이번 프로젝트에서 선택한 설계 원칙.
- `TARGET`: 실험으로 검증할 공학적 목표. 달성한 성능이 아니다.
- `TODO`: 구현자가 확인·작성할 내용.
- `MEASURED`: 원본 로그·측정 환경·커밋 ID가 기록된 실제 실험값에만 사용.

## 주의 사항

실험은 **정지 플랫폼 또는 통제된 저속 환경**을 기준으로 한다. 사람이 타는 장치의 실제 안전 주행 판단이나 자동 비상 정지 기능을 이 MVP의 검증 범위로 주장하지 않는다. Ultralytics의 AGPL-3.0 / 엔터프라이즈 라이선스 선택은 배포 전에 별도로 검토한다.
