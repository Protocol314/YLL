# 프로젝트 상태

> Claude Code·Codex·사람(Colab)이 같은 저장소를 쓴다. 작업을 시작하기 전에 이 파일과 `git log`를 확인하고,
> 끝나면 아래 로그에 사실만 추가한다. 목표치를 결과로 옮겨 적지 않는다.

- 프로젝트명: YLL (YOLO–LiDAR–Lightweight AI), 패키지 `src/yll`
- 소스 코드: **PHASE 01(스캐폴드·계약) 완료**, PHASE 02 미착수
- YOLO26n 로컬 GPU 동작: **확인** (`.venv` torch 2.14.1+cu126, RTX 4060, 예제 이미지 1장 추론·계약 변환). 현장 장애물 검출 성능은 **미측정**
- Colab 노트북: 작성, 코드 셀 구문 검사만 통과. **Colab 실행 미검증**
- LiDAR·카메라 실측 외부 보정: **미실행**
- 실험 데이터 수집: **미실행**
- 실제 Jev API 테스트: **미실행, 선택**
- 정량 성능: **측정값 없음**

## 다음 작업

1. PHASE 02 (`prompts/02_SENSOR_ROS_CAPTURE.md`): 세션 기록 형식 + ReplayAdapter. 하드웨어 없이 가능.
2. Colab에서 YOLO26n 사전학습 추론 → `handoff_manifest.json` 인계 (docs/24).
3. 하드웨어 측: `checklists/00_ENVIRONMENT.md` 채우기, 카메라 결정, 리그 치수 측정 (docs/23 §6).

## 작업 로그

```text
YYYY-MM-DD | 수행자/에이전트 | 단계 ID | 커밋 ID | 테스트 명령 | 결과 | 블로커
2026-11-24 | Claude Code | PHASE 01 (CORE-001~003) | 첫 커밋 | .venv\Scripts\python.exe -m pytest -q | 92 passed (Windows, Python 3.12.13) | Python 3.10·Linux 미검증
2026-11-24 | Claude Code | 이름 변경 YLL / Colab 노트북 / yll.vision 변환기 | 첫 커밋 | ruff check src tests | 통과 | Colab 실행 미검증
2026-11-24 | Claude Code | 로컬 GPU 환경 (.venv: torch 2.14.1+cu126, ultralytics 8.4.218) | 39b2c53 이후 | torch.cuda.is_available(); YOLO26n bus.jpg 추론 | GPU 동작 확인(측정 아님) | 드라이버 556.12는 CUDA 13 빌드 불가
```
