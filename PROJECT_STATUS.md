# 프로젝트 상태

> Claude Code·Codex·사람(Colab)이 같은 저장소를 쓴다. 작업을 시작하기 전에 이 파일과 `git log`를 확인하고,
> 끝나면 아래 로그에 사실만 추가한다. 목표치를 결과로 옮겨 적지 않는다.

- 프로젝트명: YLL (YOLO–LiDAR–Lightweight AI), 패키지 `src/yll`
- 소스 코드: **PHASE 01 완료**, **PHASE 02 오프라인 경로 완료**(세션 기록·재생, 광선 정규화, 시간 짝짓기). ROS 2/rosbag2/Pi 스크립트는 미검증
- YOLO26n 로컬 GPU 동작: **확인** (`.venv` torch 2.14.1+cu126, RTX 4060, 예제 이미지 1장 추론·계약 변환). 현장 장애물 검출 성능은 **미측정**
- Colab 노트북: 로컬에서 코드 셀 10개 순서 실행 통과(`tools/check_colab_notebook.py`). **Colab 런타임·파인튜닝 셀 미검증**
- 하드웨어: 구매 목록은 [`Hardware-List.md`](Hardware-List.md), 보드 배치 판단은 docs/23. 우노·ESP32는 쓰지 않는다(우노는 YOLO 추론 불가, 경고는 Pi GPIO 부저)
- 개발 PC: Windows 11, RTX 4060 Laptop(드라이버 556.12). 프로젝트 `.venv`는 uv 관리형 CPython 3.12.13이다(py 런처의 3.12 항목은 깨져 있음). 시스템 Python 3.14(torch CPU 전용)는 건드리지 않는다. Python 3.10(ROS Humble) 실행은 미검증
- **보드 단독 결정(ADR-011)**: YOLO26n NCNN/ONNX 내보내기와 PC CPU 검출 일치 확인 완료. **Pi 4B 실측 없음** (docs/23 §6 절차)
- LiDAR·카메라 실측 외부 보정: **미실행**
- 실험 데이터 수집: **미실행**
- 실제 Jev API 테스트: **미실행, 선택**
- 정량 성능: **측정값 없음**

## 다음 작업

### 배송 대기 1주 계획 (2026-11-24 수립)

자금 마련·구매·배송까지 약 1주. 그동안 하드웨어 없이 세 갈래를 진행하고, 장비가 오면 곧바로 Pi + ROS 2 실시간 대시보드로 잇는다.

| 갈래 | 내용 | 담당 | 상태 |
|---|---|---|---|
| A. YOLO26n 장애물 검출기 | `notebooks/YLL_colab_train_obstacles.ipynb`: Open Images 일부(**2클래스 obstacle·person 확정**, ADR-012)로 사전학습 → Pi용 NCNN/ONNX → `training_manifest.json` 인계 (docs/22) | 사람(Colab 실행) | **Colab에서 실행 시작**(2026-11-24, GPU 런타임). 기본 설정 약 7,169장·2.2 GB |
| B. 경량 판단 모델 | PHASE 03(투영·군집·대응) → 05(규칙 B0–B3) → 06(특징·LR/MLP). 배송 전에는 **합성 세션으로 파이프라인·사전학습**, 실제 세션이 오면 재학습. 공개 이미지로는 학습 불가(LiDAR+카메라 동시 특징 필요) | 에이전트 | 합성 광선 군집·보수적 대응·특징·로지스틱 회귀 학습 경로 구현. PHASE 03/05/06 전체 수락은 미통과; 상세 [docs/24](docs/24_SYNTHETIC_FUSION_TRAINING.md) |
| C. 통합 대시보드 | 카메라 영상 + YOLO 박스, LiDAR 점(극좌표), 융합 상태·각도 섹터 위험, 진단을 한 화면에. 지금은 재생 세션으로 만들고, 장비가 오면 ROS 2 실시간 입력으로 바꾼다 | 에이전트 | 미착수 |
| D. 장비 도착 후 | Pi에 Ubuntu 22.04 + ROS 2 Humble, `rplidar_ros` C1, USB 카메라(`v4l2_camera`) → ROS 어댑터 → 대시보드 실시간, Pi YOLO 측정(보류 항목), 첫 보정·촬영 | 함께 | 배송 대기 |

순서(안): 오늘 A 시작 → B(PHASE 03 → 05 → 06) → C(재생 모드) → 장비 도착 시 D. 판단 모델의 실제 성능은 실제 세션 전에는 주장하지 않는다.

## 보류 중

- **구매 진행:** 국내 배송 구매 목록은 [`Hardware-List.md`](Hardware-List.md) (2026-11-24 확인). 카메라는 USB(UVC) U20CAM 후보, ESP32·우노 불필요. LiDAR 구매처는 아이씨뱅큐("해외" 표시)에서 **디바이스마트 KC 국내 재고로 변경 확정**(2026-11-24, 사용자 결정).
- **(2026-11-24 보류: 라즈베리파이 미준비)** Pi 4B에서 `tools/pi/setup_edge_env.sh` → `tools/pi/bench_edge.sh` 실행, 결과 커밋 → 가속기 필요 여부 판단 (docs/23 §6). PC 쪽 준비(내보내기·기준값·스크립트)는 끝났다.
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
```
