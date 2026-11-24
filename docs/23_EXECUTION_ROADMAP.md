# 23. 실행 로드맵 — 착수 조사 결과와 진행 단계

> 작성: 2026-11-24 (Claude Code). 연구 방향: 하드웨어는 2D LiDAR + 카메라 + (Pi 또는 노트북)으로 단순하게,
> 동작 시퀀스와 판단은 소프트웨어로. 이 문서는 문서 패키지(docs/00–22)를 실제 작업 순서로 옮긴 것이다.

## 1. 현재 상태 (2026-11-24 확인)

| 항목 | 상태 | 근거 |
|---|---|---|
| 소스 코드 | PHASE 01 스캐폴드 구현, 테스트 통과 | `pytest` 92 passed, `ruff check` 통과 (§5) |
| 개발 PC | Windows 11 Pro 10.0.26300, RTX 4060 Laptop(드라이버 556.12), git 2.54 | 명령 출력으로 확인 |
| Python | 기본 3.14.0. 프로젝트 `.venv`는 uv 관리형 CPython 3.12.13 | py 런처의 3.12 항목은 실행 파일 누락으로 깨져 있음 |
| ultralytics (시스템) | Python 3.14에 8.4.218 + torch 2.15.0+cpu(CUDA 없음). 건드리지 않음 | `torch.cuda.is_available() == False` |
| ultralytics (프로젝트 `.venv`) | 8.4.218 + **torch 2.14.1+cu126**, torchvision 0.29.1+cu126, cuDNN 9.10.2, numpy 2.5.4 | 2026-11-24 GPU 동작 확인(§5) |
| GPU 드라이버 | 556.12 (CUDA 12.5 지원). cu126 빌드가 동작함을 확인. cu130(CUDA 13)은 이 드라이버로 불가 | `nvidia-smi`, §5 |
| YOLO26n 가중치 | 루트 `yolo26n.pt`(gitignore), SHA256 `9b09cc8bf347f0fc8a5f7657480587f25db09b34bf33b0652110fb03a8ad4fef` | 사용자가 받아 둔 파일 |
| ROS 2 | 노트북 미설치. Pi 4B 환경은 이 세션에서 접근하지 않음 | — |
| 장비(C1·카메라) | 미연결·미확인 | `configs/hardware.yaml` TODO |
| Python 3.10(ROS Humble) 실행 검증 | 미실행. ruff `target-version=py310`으로 문법만 제한 | — |

## 2. 하드웨어 구성 판단

| 구성 | 장치 | 장점 | 위험 | 판단 |
|---|---|---|---|---|
| H1 단일 호스트 | 노트북 + C1(USB) + USB 웹캠 | 같은 시계라 시계 동기화·DDS 문제가 없다. 배선 최소 | Windows에서 ROS 없이 C1을 읽을 드라이버 검증 필요 | 데이터 수집 1순위 **후보** |
| H2 Pi 수집 + 노트북 처리 | Pi 4B + C1 + 카메라 → rosbag2 → 노트북 재생 | 기존 Pi ROS 2 환경 재사용(ADR-004) | Pi–노트북 시계, 카메라 타임스탬프 의미 확인 필요 | 문서 기본안 유지 |
| H3 아두이노 포함 | 아두이노 + 센서 | 경고 LED·부저 출력 | 영상·YOLO·ROS 2 처리 불가 (우노 플래시 32 KB vs YOLO26n INT8 약 2.5 MB, docs/25 §2) | 감지 경로에서 제외. 경고 출력 장치로만 선택 |

장비 목록·보드 배치 판단은 [docs/25](25_HARDWARE_BOM.md)에 정리했다.

어느 구성이든 소프트웨어 입력은 같은 기록 형식(세션 단위 재생)으로 들어오게 설계한다. 그래서 H1/H2 결정은 PHASE 03 전까지 미뤄도 된다. 결정하면 ADR로 남긴다.

## 3. 조사로 확인한 사실

출처 번호는 `docs/20_REFERENCES.md` #22–#27.

- YOLO26: ultralytics **8.4.0 이상**에서 쓸 수 있고 2026-01-14 공개. `YOLO("yolo26n.pt")` 첫 호출 때 가중치를 자동으로 내려받는다 (#22, #23).
- RPLIDAR C1: USB–UART 변환 칩 CP2102 → Windows에서는 Silicon Labs 드라이버 필요. 통신 속도 460800 baud로 소개됨(데이터시트로 재확인 필요) (#24, #25).
- ROS 2: `rplidar_ros`에 `view_rplidar_c1_launch.py`가 있다. `sllidar_ros2` README에는 C1 launch가 명시돼 있지 않다 → Pi에 실제로 어떤 패키지가 깔려 있는지 확인 필요 (#26, #27).
- `angle_compensate=true`면 스캔당 점 수가 고정되고 false면 가변이다 → "고정 빔 수 가정 금지"(docs/07)대로 ray 수는 매 메시지에서 읽는다.
- **미확인**: C1 드라이버가 `time_increment`를 실제로 채우는지. 현장에서 `ros2 topic echo /scan --once`로 확인(`configs/hardware.yaml`).
- ROS 없이 C1을 읽는 Python 패키지(rplidarc1, lds2d)는 커뮤니티 패키지다. Windows 지원·유지보수는 검증하지 않았다.

## 4. 단계별 실행 계획

| 단계 | 하드웨어 | 지금 가능? | 핵심 산출물 | 사람이 할 일 |
|---|---|---|---|---|
| 01 스캐폴드 | 불필요 | **완료** | 계약 타입, JSONL, JSON Schema, mock, 테스트 | — |
| 02 센서 어댑터·재생 | 재생은 불필요 | **오프라인 경로 완료** (ROS 경로 미검증) | 세션 기록 형식, ReplayAdapter, 두 번 재생 동일 출력 | Pi에서 `tools/pi/inspect_ros_env.sh` 실행 |
| 03 보정·투영·대응 | 기하는 합성으로 가능 | 일부 | 투영, 군집, 후보 연결, TC-L01~07 | 체커보드 촬영, 리그 치수 측정 |
| 04 YOLO26n | GPU 필요 | **Colab에서 진행** (docs/24) | 원본 좌표 검출 JSONL, 가중치 해시 | 사전학습 추론 → 필요 시 파인튜닝 |
| 05 규칙 융합 B0–B3 | 불필요 | 가능 | camera_only 보존, 벽–박스(F06) 방어 | — |
| 06 경량 AI | 파이프라인은 불필요 | 실성능은 실데이터 필요 | LR/MLP, 세션 분할, 임계값 고정 | 정답 라벨 작성 |
| 07 평가 | 지표 함수는 합성 가능 | 일부 | 이벤트 TP/FP/FN, p50/p95/p99 | 통제 실험 수행 |
| 08 릴리스 | — | — | 재현 가이드, 보고서 | 시연 녹화 |

## 5. 재현 명령 (실제로 실행해 통과한 것만)

Windows PowerShell, 저장소 루트에서:

```powershell
uv venv .venv --python 3.12
uv pip install --python .venv -e ".[dev]"
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\ruff.exe check src tests
.venv\Scripts\python.exe -m yll.schema --out schemas --check
```

Linux/Pi(Python 3.10)에서는 `python3 -m venv .venv && .venv/bin/pip install -e ".[dev]" && .venv/bin/pytest -q`가 같은 역할이다. **이 명령은 아직 실행하지 않았다.**

로컬 GPU 추론 환경(선택, 약 수 GB 다운로드). CUDA torch를 **먼저** 설치해야 ultralytics가 CPU torch를 끌어오지 않는다:

```powershell
uv pip install --python .venv torch==2.14.1+cu126 torchvision==0.29.1+cu126 --index-url https://download.pytorch.org/whl/cu126
uv pip install --python .venv -e ".[dev,vision]"
.venv\Scripts\python.exe -c "import torch; print(torch.__version__, torch.cuda.is_available(), torch.cuda.get_device_name(0))"
```

2026-11-24 확인 결과: `cuda_available=True`, `NVIDIA GeForce RTX 4060 Laptop GPU`, GPU/CPU 행렬곱 최대 오차 5.1e-05,
YOLO26n이 `cuda:0`에서 ultralytics 예제 이미지 1장(`bus.jpg`)을 추론하고 `yll.vision.frame_from_arrays`로 계약 변환까지 통과.
이것은 **동작 확인**이며 속도·정확도 측정이 아니다(이미지 1장, 첫 실행, 현장 장애물 아님).

## 6. 하드웨어 측 선행 작업 (병행 가능, 사람)

1. Pi 기존 환경을 **바꾸지 않고** 기록: `checklists/00_ENVIRONMENT.md` 템플릿을 채운다.
2. 카메라 결정: 모델·해상도·FOV·고정 노출 가능 여부·USB/CSI.
3. 리그: 카메라와 C1을 한 판에 고정하고 장착 높이·상대 위치를 줄자로 잰다.
4. 표적: 평면 아래 낮은 박스, 평면 교차 박스, 매달린 물체, 벽 앞 낮은 박스(F06), 그림자·포스터(오탐).
5. 보정 도구: 체커보드 인쇄(칸 크기 실측), 외부 보정용 수직 판(레이저가 가로지르는 판).

## 7. 결정이 필요한 것

- 수집 구성 H1/H2.
- 노트북에서 ROS 2를 쓸지(Windows 네이티브 / WSL2+usbipd / 쓰지 않음).
- 카메라 모델.
- ~~로컬 GPU 추론 여부~~ → 2026-11-24 사용자 결정으로 `.venv`에 CUDA torch 설치 완료(§1, §5). 학습은 계속 Colab 우선(ADR-009), 로컬 GPU는 추론·디버깅용.
- GPU 드라이버 업데이트 여부: 556.12에서 cu126이 동작하므로 당장은 불필요. CUDA 13 빌드가 필요해지면 드라이버 업데이트 필요.
