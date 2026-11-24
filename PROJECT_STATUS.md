# 프로젝트 상태

> Claude Code·Codex·사람(Colab)이 같은 저장소를 쓴다. 작업을 시작하기 전에 이 파일과 `git log`를 확인하고,
> 끝나면 아래 로그에 사실만 추가한다. 목표치를 결과로 옮겨 적지 않는다.

- 프로젝트명: YLL (YOLO–LiDAR–Lightweight AI), 패키지 `src/yll`
- 소스 코드: **PHASE 01 완료**, **PHASE 02 오프라인 경로 완료**(세션 기록·재생, 광선 정규화, 시간 짝짓기). ROS 2/rosbag2/Pi 스크립트는 미검증
- YOLO26n 로컬 GPU 동작: **확인** (`.venv` torch 2.14.1+cu126, RTX 4060, 예제 이미지 1장 추론·계약 변환). 현장 장애물 검출 성능은 **미측정**
- Colab 노트북: 로컬에서 코드 셀 10개 순서 실행 통과(`tools/check_colab_notebook.py`). **Colab 런타임·파인튜닝 셀 미검증**
- 하드웨어 목록·보드 배치: docs/25. 아두이노 우노는 YOLO 추론 불가(메모리 수십~수천 배 부족), 경고 출력 장치로만 권장
- **보드 단독 결정(ADR-011)**: YOLO26n NCNN/ONNX 내보내기와 PC CPU 검출 일치 확인 완료. **Pi 4B 실측 없음** (docs/25 §6 절차)
- LiDAR·카메라 실측 외부 보정: **미실행**
- 실험 데이터 수집: **미실행**
- 실제 Jev API 테스트: **미실행, 선택**
- 정량 성능: **측정값 없음**

## 다음 작업

1. PHASE 03 (`prompts/03_CALIBRATION_ASSOCIATION.md`): 투영·군집·대응 후보. 합성 보정으로 하드웨어 없이 가능.
2. Colab에서 YOLO26n 사전학습 추론 → `handoff_manifest.json` 인계 (docs/24).

## 보류 중

- **구매 진행:** 국내 배송 구매 목록은 [`Hardware-List.md`](Hardware-List.md) (2026-11-24 확인). 카메라는 USB(UVC) U20CAM 후보, ESP32·우노 불필요. LiDAR 구매처는 아이씨뱅큐("해외" 표시)에서 **디바이스마트 KC 국내 재고로 변경 확정**(2026-11-24, 사용자 결정).
- **(2026-11-24 보류: 라즈베리파이 미준비)** Pi 4B에서 `tools/pi/setup_edge_env.sh` → `tools/pi/bench_edge.sh` 실행, 결과 커밋 → 가속기 필요 여부 판단 (docs/25 §6). PC 쪽 준비(내보내기·기준값·스크립트)는 끝났다.
- **(같은 이유로 보류)** Pi에서 `bash tools/pi/inspect_ros_env.sh` 실행(읽기 전용) → `configs/hardware.yaml`·`configs/ros.yaml` TODO 채우기.
- Pi가 준비되면 위 두 작업부터 재개한다. 보류 중에도 가속기 구매는 하지 않는다(ADR-011: 측정 전 구매 금지).
3. Colab에서 YOLO26n 사전학습 추론 → `handoff_manifest.json` 인계 (docs/24).

## 작업 로그

```text
YYYY-MM-DD | 수행자/에이전트 | 단계 ID | 커밋 ID | 테스트 명령 | 결과 | 블로커
2026-11-24 | Claude Code | PHASE 01 (CORE-001~003) | 첫 커밋 | .venv\Scripts\python.exe -m pytest -q | 92 passed (Windows, Python 3.12.13) | Python 3.10·Linux 미검증
2026-11-24 | Claude Code | 이름 변경 YLL / Colab 노트북 / yll.vision 변환기 | 첫 커밋 | ruff check src tests | 통과 | Colab 실행 미검증
2026-11-24 | Claude Code | 로컬 GPU 환경 (.venv: torch 2.14.1+cu126, ultralytics 8.4.218) | 39b2c53 이후 | torch.cuda.is_available(); YOLO26n bus.jpg 추론 | GPU 동작 확인(측정 아님) | 드라이버 556.12는 CUDA 13 빌드 불가
2026-11-24 | Claude Code | PHASE 02 (SYNC-001, CAP-001·LID-001 일부) | 이 커밋 | .venv\Scripts\python.exe -m pytest -q | 132 passed, mock→replay CLI 실행 | ROS·rosbag2·Pi 미검증
2026-11-24 | Claude Code | Colab 노트북 셀 ③ 수정 + 로컬 전체 실행 검증, docs/25 장비 목록 | 이 커밋 | tools/check_colab_notebook.py | 코드 셀 10/10 통과 | Colab 런타임 미검증
2026-11-24 | Claude Code | ADR-011 보드 단독: NCNN/ONNX 내보내기, bench 도구, Pi 스크립트 | 이 커밋 | tools/bench_yolo.py (PC CPU) | 형식 간 검출 일치(이미지 1장) | Pi 실측 없음
```
