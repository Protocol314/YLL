# 프로젝트 상태

> Claude Code·Codex·사람(Colab)이 같은 저장소를 쓴다. 작업을 시작하기 전에 이 파일과 `git log`를 확인하고,
> 끝나면 아래 로그에 사실만 추가한다. 목표치를 결과로 옮겨 적지 않는다.

- 프로젝트명: YLL (YOLO–LiDAR–Lightweight AI), 패키지 `src/yll`
- 소스 코드: **PHASE 01 완료**, **PHASE 02 오프라인 경로 완료**(세션 기록·재생, 광선 정규화, 시간 짝짓기). ROS 2/rosbag2/Pi 스크립트는 미검증
- YOLO26n 로컬 GPU 동작: **확인** (`.venv` torch 2.14.1+cu126, RTX 4060, 예제 이미지 1장 추론·계약 변환). 현장 장애물 검출 성능은 **미측정**
- Colab: 사용자가 YOLO26n 학습과 별도 평가를 실행하고 복구 인계 기록·가중치를 전달했다. 원본 Colab ⑥ 로그에 학습 6,058장·검증 1,111장·손상 0건이 표시된다. 학습 `results.csv`에는 96개 epoch·누적 11,989초, `args.yaml`에는 목표 100 epoch·patience 30이 기록돼 있다. 사용자 완료 화면은 66 epoch가 최상이고 조기 종료됐다고 보고한다. 재시작 후 평가 기록의 Open Images val mAP50은 0.4321, mAP50–95는 0.2883이다([평가 manifest](results/summaries/colab/recovery_20261126T155859Z_0014d08c/evaluation_manifest.json)). 복구된 평가 데이터와 원래 학습 데이터의 동일성은 독립 확인 전이다.
- 인계 검증: `best.pt`와 평가·변환 기록, PT→ONNX/NCNN 4종 해시가 일치했다. PC CPU에서 이미지 한 장의 320·640 각 형식 비교 로그는 [bench 기록](results/summaries/bench/colab_20261127/README.md)에 있다. Pi 성능이나 객체 검출 정확도 평가가 아니다.
- 하드웨어: Pi 4B 8GB, C1 LiDAR, USB 카메라, microSD 수령 및 개별 동작 확인(사용자 보고). 동시 구동과 고정·보정은 미확인. [구매 목록](docs/26_HARDWARE_LIST.md), [주말 첫 부팅·보정·녹화 절차](docs/25_PI_WEEKEND_RUNBOOK.md).
- 개발 PC: Windows 11, RTX 4060 Laptop(드라이버 556.12). 프로젝트 `.venv`는 uv 관리형 CPython 3.12.13이다(py 런처의 3.12 항목은 깨져 있음). 시스템 Python 3.14(torch CPU 전용)는 건드리지 않는다. Python 3.10(ROS Humble) 실행은 미검증
- **보드 단독 결정(ADR-011)**: YOLO26n NCNN/ONNX 내보내기와 PC CPU 검출 일치 확인 완료. **Pi 4B 실측 없음**. [Pi 벤치마크](docs/13_PERFORMANCE_DEPLOYMENT.md#pi-4b-벤치마크)
- LiDAR·카메라 실측 외부 보정: **미실행**
- 실험 데이터 수집: **미실행**
- 실제 Jev API 테스트: **미실행, 선택**
- 정량 성능: 사용자 인계의 Open Images 검증 결과는 있으나, **자체 현장·Pi 지연·융합 성능 측정값은 없음**

## 다음 작업

### 진행 중인 작업

| 갈래 | 내용 | 담당 | 상태 |
|---|---|---|---|
| A. YOLO26n 장애물 검출기 | 기존 Open Images 사전학습의 Drive 실행본은 `notebooks/YLL_colab_train_obstacles.ipynb`. 현재 절차는 `notebooks/`의 14만 장 데이터 생성 → 본학습 (docs/21) | 사람(Colab 실행) | 기존 학습·검증·변환 기록과 PC 1장 변환 스모크 확보. 14만 장 Colab 실행과 실제 리그·Pi 검증은 남음 |
| B. 경량 판단 모델 | PHASE 03(투영·군집·대응) → 05(규칙 B0–B3) → 06(특징·LR/MLP). 배송 전에는 **합성 세션으로 파이프라인·사전학습**, 실제 세션이 오면 재학습. 공개 이미지로는 학습 불가(LiDAR+카메라 동시 특징 필요) | 에이전트 | 합성 미검출 진단 후 72장면 다양화·경량 모델 재학습: 정답 매칭 45·미매칭 27. [docs/23](docs/23_SYNTHETIC_MISS_AND_DIVERSITY.md). 실제 대응 신뢰도 학습 및 PHASE 전체 수락은 미완료 |
| C. 통합 대시보드 | 카메라 영상·YOLO 박스, LiDAR 극좌표·각도별 근접 반사, 진단 | 에이전트 | [합성 재생](docs/24_SYNTHETIC_DASHBOARD.md)과 ROS 실시간용 웹 경로 구현. Pi 실측 대기 |
| D. 장비 도착 후 | Pi에 Ubuntu 22.04 + ROS 2 Humble, `sllidar_ros2` C1, `v4l2_camera`, 동시 구동·보정·첫 촬영 | 함께 | 개별 동작 확인(사용자 보고). [실습 절차](docs/25_PI_WEEKEND_RUNBOOK.md)에 따라 현장 확인 예정 |

다음 순서: Pi에서 두 센서의 토픽과 QoS를 확인하고 정지 표적 3장면을 기록한다. 보정·동시 수집·독립 정답이 확보되면 실제 세션으로 모델을 평가하고 경고·미확정 처리를 다시 검증한다.

## 보류 중

- LiDAR·카메라의 장치 경로와 실제 토픽 설정을 Pi에서 확인한다.
- [주말 실습의 센서 확인](docs/25_PI_WEEKEND_RUNBOOK.md#4-c1과-카메라-동시-실행) 후 `configs/hardware.yaml`과 `configs/ros.yaml`에 실측값을 기록한다.
- [Pi 벤치마크](docs/13_PERFORMANCE_DEPLOYMENT.md#pi-4b-벤치마크)에서 사전학습·Colab 학습 모델을 각각 PC 기준과 비교한다. PC 쪽 내보내기, 기준값, 스크립트는 준비되어 있다. 가속기 필요 여부는 Pi 측정 뒤 판단한다(ADR-011).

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
2026-11-29 | Codex | yll-code 공개 Git 기록 아카이브 | 미커밋 | node --test test/worker.test.js; YLL_CODE_URL을 설정한 node --test test/live.test.js | 원격 추적 a283303까지 17커밋·307개 고유 blob을 Cloudflare Worker에 배포; 운영 커밋 목록 및 텍스트·이미지 다운로드 Git 해시 확인 | 정지된 GitHub 원격과 독립 대조 불가; 자동 동기화 없음; 미커밋 대시보드 제외
2026-11-29 | Codex | 합성 재생 각도별 위험 | 이 커밋 | .venv\Scripts\python.exe -m pytest -q, Ruff·스키마 확인, node --check src/yll/dashboard/web/app.js | 230 passed, 72장면과 0.8m 근거리 시험, 장면 HTTP 응답 및 DOM 모의 검증 통과 | 실제 센서 검증 대기, 브라우저 미리보기 연결 시간 초과
2026-11-29 | Codex | 대시보드 0.8m 검증 장면 선택 | 이 커밋 | .venv\Scripts\python.exe -m pytest -q, Ruff·스키마 확인, node --check src/yll/dashboard/web/app.js, Chromium 145 브라우저 시험 | 232 passed, 0°~+15° 경고 0.80m·후방 무반사 미확정 실화면 표시, 기록 재생 위치 복원 | 실측 검증 대기
2026-11-29 | Codex | 대시보드 낮은 장애물 검증 장면 | 이 커밋 | .venv\Scripts\python.exe -m pytest -q, Chromium 145 브라우저 시험, Ruff·스키마 확인, node --check src/yll/dashboard/web/app.js | 236 passed, 영상 단독 경고와 거리·LiDAR 방향 미확정 표시 확인, 4.0m 벽 반사 분리, 근접 장면과 기록 재생 위치 복원 | 실제 YOLO 추론·실측 검증 대기
2026-12-01 | Codex | Pi 수령 전 점검 및 재생 간소화 | 이 커밋 | python -B -m pytest -q -p no:cacheprovider, Ruff·스키마 확인, yll.mock.session → yll.capture.replay 2회, Git Bash 모의 녹화·벤치 | 236 passed, 20스캔·60영상의 동일 재생 SHA-256, Colab 변환본 4종 해시 일치, 이전 장면 74개 응답 동일, 녹화 실패 처리와 벤치 모델 경로 확인 | Pi 설치·실제 토픽·녹화·지연 미검증
2026-12-01 | Codex | Colab 14만 장 시간 측정 노트북 | 미커밋 | 원본 Colab ⑤·⑥ 출력과 인계 해시 비교, Python `json.tool`·`ast.parse`, RTX 4060에서 소형 YOLO ZIP 실행 | 원본 학습 6,058장·검증 1,111장 확인. 로컬 Ultralytics 8.4.218·10장으로 2/3 epoch 종료, 예상 시간·CSV 저장, ③ 재실행 시 덮어쓰기 차단 확인 | Colab 8.4.219 및 실제 14만 장 측정 대기
2026-12-01 | Codex | Colab 14만 장 미세 조정과 재개 | 미커밋 | Python `ast.parse`, RTX 4060·Ultralytics 8.4.219에서 소형 YOLO ZIP 실행 | 원본 best.pt 해시 확인, 8장으로 1 epoch 저장 후 새 데이터 경로 복원·last.pt에서 재개, 손상 last.pt 대체 복구, 완료 재실행 및 ZIP 변경 차단 확인 | 실제 Colab·Drive와 14만 장 미세 조정 미실행
2026-12-01 | Codex | Open Images 14만 장 ZIP 생성 | 미커밋 | 주석·표본 JPEG HEAD, `python -B -m pytest -q -p no:cacheprovider`, Ruff·노트북 JSON 확인 | 241 passed. 가짜 다운로드 80장으로 중단·재개, 404 예비 표본 대체, 최종 ZIP 쌍·클래스 검증. 결과 경로는 14만 장 본학습 기본값과 일치 | 실제 Open Images 전체 주석 집계·14만 장 다운로드·Colab Drive 저장 미실행
2026-12-01 | Codex | 현재 Colab 노트북 정리 | 미커밋 | PowerShell 원본 6개 SHA-256 대조, 노트북 JSON·문서 링크 확인, `python -B -m pytest -q -p no:cacheprovider`, Ruff | 기존 LiDAR 실험과 14만 장 데이터 생성·본학습은 `notebooks/`, 이전 소규모 학습·합성 융합·시간 측정은 `archive/notebooks/`로 이동. 전체 241 passed, 원본 내용 일치 | Colab 실행 사본의 ⑧·⑨ 교체 코드는 로컬 노트북 상태와 별개로 관리
2026-12-01 | Codex | Drive Colab 실행본 로컬 보존 | 미커밋 | Drive 원본·보관 템플릿 SHA-256, ⑧·⑨ 코드 구문 및 복구 출력 대조, 문서 링크·검사 도구 경로, `python -B -m pytest -q -p no:cacheprovider`, Ruff | Drive에서 저장한 ⑧ 변환·⑨ 인계 실행본을 `notebooks/YLL_colab_train_obstacles.ipynb`에 보존. 중복 다운로드 2개 정리, LiDAR 템플릿 아카이브 이동, 현재 노트북 3개, 241 passed | 기존 Colab 실행은 재실행하지 않음
2026-12-03 | Codex | Pi 실습 문서, 현장 대시보드·ROS 입력·외부 보정 CLI | 미커밋 | `python -m pytest -q`, Ruff·스키마, `node --check`, Windows 실제 로컬 NCNN 및 Chromium 모의 센서 | 근접 반사 구간 보존, 카메라 단독 미확정 거리와 원본 시각, JPEG·YOLO 박스 일치, 좁은 화면, 합성 재생, HTTP 허용 범위 확인. [현장 절차](docs/25_PI_WEEKEND_RUNBOOK.md), [ADR-015](docs/19_ADR_AND_CHANGELOG.md#adr-015-2026-12-03--pi-현장-관측과-원본-기록-분리) | 다음은 Pi 설치, C1·USB 카메라 동시 구동 및 지연, 실측 보정, 첫 세 rosbag과 PC·휴대폰 LAN 연결 검증
2026-12-04 | Codex | 저장소 정리 | 미커밋 | `pytest -q -p no:cacheprovider`, Ruff·스키마, Markdown 링크·SHA-256, 로컬 YOLO CPU 벤치마크 | 발표 문서와 생성 캐시 제거, 구매 목록·초기 문서·장비 원본·벤치마크 입력 이동. 251 tests, 로컬 링크 94개 통과. 새 입력 경로에서 기존 기준의 검출 5건 일치 | Pi 벤치마크 스크립트는 현장 실행 대기
2026-12-04 | Codex | 문서 통합과 주말 실습 바로가기 | 미커밋 | `pytest -q -p no:cacheprovider`, `git diff --check`, Markdown 링크·제목 검사 | README 상단에 현장 절차 바로가기, Pi 배포·측정과 합성 실험 절차 통합, 초기 14일 계획·하드웨어 검토·v1 합성 실험 보관. 테스트 251개, 로컬 링크 131개·제목 바로가기 19개 확인 | 실제 설치·보정·녹화는 Pi 현장에서 확인
2026-12-04 | Codex | `docs/` 재번호화 | 미커밋 | `pytest -q -p no:cacheprovider`, Ruff·스키마·Git diff 검사, Markdown·노트북 링크 검사 | 27개 파일명·제목을 00–26으로 정렬. 로컬 링크 137개·제목 바로가기 23개와 README 주말 링크 8개 확인, 테스트 251개 통과 | Pi 현장 실행은 다음 실습에서 확인
2026-12-04 | Codex | 프롬프트·체크리스트 통합 | 미커밋 | `pytest -q -p no:cacheprovider`, Ruff·스키마·Git diff 검사, 로컬 링크·단계 순서 검사 | 구현 01–08을 시작·재개 문서에 통합. 인수인계·독립 검토·현장 수집을 별도 현행 문서로 유지하고 이전 10개를 해시 확인 후 보관. 테스트 251개, 링크 178개·제목 바로가기 25개 확인 | 검증은 로컬 저장소 기준
2026-12-04 | Codex | 루트 문서와 저장소 참조 점검 | 미커밋 | `pytest -q -p no:cacheprovider`, `node --test yll-code/test/worker.test.js`, Ruff·스키마·Git diff, 로컬 링크·경로·import·웹 자산 검사 | 공통 구현 계약을 `AGENTS.md`에 모으고 README 설치 옵션·Colab 이전 경로·예제 파일 참조를 갱신. 내부 링크 189개·제목 바로가기 25개 확인, Python 251개·Worker 3개 통과, 합성 재생 81줄 두 번 바이트 일치 | 공개 GitHub·Workers 접속은 확인하지 못함
2026-12-04 | Codex | YLL 공개 주소 확인 | 미커밋 | 익명 HTTPS GET으로 GitHub 저장소·REST API·Git 복제 엔드포인트, Workers 홈페이지·메타데이터 확인 및 Git blob 해시 대조 | 모두 HTTP 200. GitHub `main`은 `a283303`, Workers 공개 아카이브는 `e09147a`까지 22개 커밋. Workers README 다운로드가 로컬 Git 객체와 일치. [공개 주소 및 역할](yll-code/README.md#공개-주소) | 공개 기록은 확인 시점의 커밋 기준
```
