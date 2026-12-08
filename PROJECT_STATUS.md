# 프로젝트 상태

> Claude Code·Codex·사람(Colab)이 같은 저장소를 쓴다. 작업을 시작하기 전에 이 파일과 `git log`를 확인하고,
> 끝나면 아래 로그에 사실만 추가한다. 목표치를 결과로 옮겨 적지 않는다.

- 프로젝트명: YLL (YOLO–LiDAR–Lightweight AI), 패키지 `src/yll`
- 소스 코드: **PHASE 01 완료**, **PHASE 02 오프라인 경로 완료**(세션 기록·재생, 광선 정규화, 시간 짝짓기). Pi의 ROS 2 동시 수신과 웹 단일 실행까지 확인했고, rosbag2 기록·재생은 현장 검증 대기.
- YOLO26n 로컬 GPU 동작: **확인** (`.venv` torch 2.14.1+cu126, RTX 4060, 예제 이미지 1장 추론·계약 변환). 현장 장애물 검출 성능은 **미측정**
- Colab: 사용자가 YOLO26n 학습과 별도 평가를 실행하고 복구 인계 기록·가중치를 전달했다. 원본 Colab ⑥ 로그에 학습 6,058장·검증 1,111장·손상 0건이 표시된다. 학습 `results.csv`에는 96개 epoch·누적 11,989초, `args.yaml`에는 목표 100 epoch·patience 30이 기록돼 있다. 사용자 완료 화면은 66 epoch가 최상이고 조기 종료됐다고 보고한다. 재시작 후 평가 기록의 Open Images val mAP50은 0.4321, mAP50–95는 0.2883이다([평가 manifest](results/summaries/colab/recovery_20261126T155859Z_0014d08c/evaluation_manifest.json)). 복구된 평가 데이터와 원래 학습 데이터의 동일성은 독립 확인 전이다.
- 14만 장 본학습: `last.pt` 내부 지표에서 Epoch 100과 Open Images 검증 mAP50 0.52294, mAP50–95 0.31132를 확인했다. 320px NCNN으로 내보내 Pi의 `~/yll-models/yll_140k_epoch100/last_320_ncnn_model`에 전송했다. Pi 실시간 웹에서 AI ON의 영상 박스, OFF의 영상·LiDAR 연속 갱신과 새 YOLO 호출 중단을 확인했다. 현장 정확도와 장시간 지연은 측정 전이다.
- 인계 검증: `best.pt`와 평가·변환 기록, PT→ONNX/NCNN 4종 해시가 일치했다. PC CPU에서 이미지 한 장의 320·640 각 형식 비교 로그는 [bench 기록](results/summaries/bench/colab_20261127/README.md)에 있다. Pi 성능이나 객체 검출 정확도 평가가 아니다.
- 하드웨어: Pi 4B 8GB, C1 LiDAR, InnoMaker U20CAM 1080p, microSD 64GB 수령. Pi에서 C1의 CP2102N USB 브리지(`10c4:ea60`, `/dev/ttyUSB0`)와 U20CAM-1080p-S1(`0c45:6366`, `/dev/video0`·`/dev/video1`)의 USB 장치 및 `by-id` 링크를 확인했다. 단독 구동과 20초 동시 수신을 확인했고, 장시간 구동·고정·보정은 현장 검증 대기. [구매 목록](archive/docs/26_HARDWARE_LIST.md) · [AI 탑재 전 런북](docs/13_PI_WEEKEND_RUNBOOK.md)
- Pi 환경: Ubuntu Server 22.04와 ROS 2 Humble 설치, 휴대폰 핫스팟에서 Windows SSH 재접속, Pi 커널 `5.15.0-1114-raspi`, Pi 내부 ROS 2 예제 송수신 확인(2026-12-06 사용자 보고). 카메라 재시작에서 `Failed mapping device memory`를 관측한 뒤 640×480 YUYV V4L2 단독 캡처에서 29.50–29.52 fps를 확인했다. Pi에서 20초 동시 수신은 `/scan` 200건·10.00 Hz, `/camera/image_raw` 589건·29.45 Hz였다(사용자 로그). 센서·웹 단일 실행과 카메라·LiDAR 1:1 대시보드 적용도 확인했다(사용자 보고). rosbag과 보정은 Pi 검증 대기.
- 개발 PC: Windows 11, RTX 4060 Laptop(드라이버 556.12). 프로젝트 `.venv`는 uv 관리형 CPython 3.12.13이다(py 런처의 3.12 항목은 깨져 있음). 시스템 Python 3.14(torch CPU 전용)는 건드리지 않는다. Python 3.10(ROS Humble) 실행은 미검증
- **보드 단독 결정(ADR-011)**: YOLO26n NCNN/ONNX 내보내기와 PC CPU 검출 일치 확인 완료. Pi 4B의 모델 추론 속도와 정확도는 미측정. [Pi 벤치마크](docs/06_PERFORMANCE_DEPLOYMENT.md#pi-4b-벤치마크)
- 카메라 내부 보정: **모니터 패턴을 표시하기 직전에서 중단(2026-12-07 사용자 보고)**. 패턴 촬영, 보정 YAML 생성·적용 및 독립 실물 표적 확인이 남음. [모니터 내부 보정 절차](archive/docs/27_PI_FIELD_PROCEDURES.md#모니터-내부-보정)
- LiDAR·카메라 실측 외부 보정: **미실행**
- 실험 데이터 수집: **미실행**
- 정량 성능: 사용자 인계의 Open Images 검증 결과는 있으나, **자체 현장·Pi 지연·융합 성능 측정값은 없음**

## 다음 작업

**2026-12-08 재개 예정.** Windows에서 9×6 안쪽 교차점 패턴을 띄우고 같은 640×480 카메라 모드에서 촬영한다. 예비 `camera.yaml`과 독립 사진 오차를 기록하고 Pi의 `/camera/camera_info`에서 적용 여부를 확인한다. 실제 거리 비교에는 독립 실물 표적과 외부·시간 보정 검증을 거친다. [모니터 내부 보정 명령](archive/docs/27_PI_FIELD_PROCEDURES.md#모니터-내부-보정)

### 진행 중인 작업

| 갈래 | 내용 | 담당 | 상태 |
|---|---|---|---|
| A. YOLO26n 장애물 검출기 | 14만 장 본학습과 Pi용 320px NCNN 배포 | 사용자(Colab)·Codex(Pi) | Epoch 100 저장, 변환·전송 무결성 및 실제 Pi 대시보드 AI 비교를 확인했다. 현장 정확도·장시간 부하 검증 대기 |
| B. 경량 판단 모델 | LiDAR·영상 대응 특징과 결측 마스크를 입력으로 쓰는 로컬 로지스틱 회귀 | 에이전트 | 합성 72장면 다양화·재학습에서 정답 매칭 45·미매칭 27. 대시보드의 비교용 점수 표시 경로를 로컬에서 확인했다. 실제 대응 신뢰도 학습과 평가 대기. [합성 실험](docs/12_SYNTHETIC_EXPERIMENTS.md#2단계-실제-yolo의-합성-장면-검출) |
| C. 통합 대시보드 | 카메라 영상·YOLO 박스, LiDAR 극좌표와 각도별 근접 반사, 비교 조작, 마커 자세 | 에이전트 | Pi 단일 실행, 3 m 레이더의 거리별 색상과 1:1 화면 적용 확인(사용자 보고). 실제 가중치 비교와 마커 자세 시험 대기. [실습 절차](archive/docs/27_PI_FIELD_PROCEDURES.md#52-단일-실행기-구현과-수락) |
| D. 현장 보정·수집 | Pi의 C1·U20CAM 동시 구동, 내부·외부·시간 보정과 첫 녹화 | 함께 | 동시 실행기 시작과 20초 동시 수신 확인(사용자 로그). 실제 QoS 기록과 보정·첫 rosbag 수집 대기. [실습 절차](archive/docs/27_PI_FIELD_PROCEDURES.md#d-센서-동시-실행과-수신) |

## 보류 중

- LiDAR·카메라의 발행 QoS와 `CameraInfo` 헤더를 Pi에서 확인한다.
- [현장 절차의 센서 확인](archive/docs/27_PI_FIELD_PROCEDURES.md#4-c1과-카메라-동시-실행) 후 `configs/hardware.yaml`과 `configs/ros.yaml`에 실측값을 기록한다.
- [Pi 벤치마크](docs/06_PERFORMANCE_DEPLOYMENT.md#pi-4b-벤치마크)에서 사전학습·Colab 학습 모델을 각각 PC 기준과 비교한다. PC 쪽 내보내기, 기준값, 스크립트는 준비되어 있다. 가속기 필요 여부는 Pi 측정 뒤 판단한다(ADR-011).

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
2026-12-03 | Codex | Pi 실습 문서, 현장 대시보드·ROS 입력·외부 보정 CLI | 미커밋 | `python -m pytest -q`, Ruff·스키마, `node --check`, Windows 실제 로컬 NCNN 및 Chromium 모의 센서 | 근접 반사 구간 보존, 카메라 단독 미확정 거리와 원본 시각, JPEG·YOLO 박스 일치, 좁은 화면, 합성 재생, HTTP 허용 범위 확인. [현장 절차](docs/13_PI_WEEKEND_RUNBOOK.md), [ADR-015](archive/docs/19_ADR_AND_CHANGELOG.md#adr-015-2026-12-03--pi-현장-관측과-원본-기록-분리) | 다음은 Pi 설치, C1·USB 카메라 동시 구동 및 지연, 실측 보정, 첫 세 rosbag과 PC·휴대폰 LAN 연결 검증
2026-12-04 | Codex | 저장소 정리 | 미커밋 | `pytest -q -p no:cacheprovider`, Ruff·스키마, Markdown 링크·SHA-256, 로컬 YOLO CPU 벤치마크 | 발표 문서와 생성 캐시 제거, 구매 목록·초기 문서·장비 원본·벤치마크 입력 이동. 251 tests, 로컬 링크 94개 통과. 새 입력 경로에서 기존 기준의 검출 5건 일치 | Pi 벤치마크 스크립트는 현장 실행 대기
2026-12-04 | Codex | 문서 통합과 주말 실습 바로가기 | 미커밋 | `pytest -q -p no:cacheprovider`, `git diff --check`, Markdown 링크·제목 검사 | README 상단에 현장 절차 바로가기, Pi 배포·측정과 합성 실험 절차 통합, 초기 14일 계획·하드웨어 검토·v1 합성 실험 보관. 테스트 251개, 로컬 링크 131개·제목 바로가기 19개 확인 | 실제 설치·보정·녹화는 Pi 현장에서 확인
2026-12-04 | Codex | `docs/` 재번호화 | 미커밋 | `pytest -q -p no:cacheprovider`, Ruff·스키마·Git diff 검사, Markdown·노트북 링크 검사 | 27개 파일명·제목을 00–26으로 정렬. 로컬 링크 137개·제목 바로가기 23개와 README 주말 링크 8개 확인, 테스트 251개 통과 | Pi 현장 실행은 다음 실습에서 확인
2026-12-04 | Codex | 프롬프트·체크리스트 통합 | 미커밋 | `pytest -q -p no:cacheprovider`, Ruff·스키마·Git diff 검사, 로컬 링크·단계 순서 검사 | 구현 01–08을 시작·재개 문서에 통합. 인수인계·독립 검토·현장 수집을 별도 현행 문서로 유지하고 이전 10개를 해시 확인 후 보관. 테스트 251개, 링크 178개·제목 바로가기 25개 확인 | 검증은 로컬 저장소 기준
2026-12-04 | Codex | 루트 문서와 저장소 참조 점검 | 미커밋 | `pytest -q -p no:cacheprovider`, `node --test yll-code/test/worker.test.js`, Ruff·스키마·Git diff, 로컬 링크·경로·import·웹 자산 검사 | 공통 구현 계약을 `AGENTS.md`에 모으고 README 설치 옵션·Colab 이전 경로·예제 파일 참조를 갱신. 내부 링크 189개·제목 바로가기 25개 확인, Python 251개·Worker 3개 통과, 합성 재생 81줄 두 번 바이트 일치 | 공개 GitHub·Workers 접속은 확인하지 못함
2026-12-04 | Codex | YLL 공개 주소 확인 | 미커밋 | 익명 HTTPS GET으로 GitHub 저장소·REST API·Git 복제 엔드포인트, Workers 홈페이지·메타데이터 확인 및 Git blob 해시 대조 | 모두 HTTP 200. GitHub `main`은 `a283303`, Workers 공개 아카이브는 `e09147a`까지 22개 커밋. Workers README 다운로드가 로컬 Git 객체와 일치. [공개 주소 및 역할](yll-code/README.md#공개-주소) | 공개 기록은 확인 시점의 커밋 기준
2026-12-05 | Codex | Pi AI 탑재 전 런북 | 미커밋 | `pytest -q -p no:cacheprovider`, `bash -n`, PowerShell 파서, Python 3.10 구문·Markdown 링크·`git diff --check` | 251 tests, Bash 26개·PowerShell 4개 명령 블록, 로컬 링크 107개·제목 앵커 33개 확인. 무가중치 웹·단일 실행기·카메라 자세·현장 인계 절차 작성 | Pi 설치·실측 및 단일 실행기·자세 표시 구현 대기
2026-12-05 | Codex | Pi OS 선택·핫스팟 구성과 런북 탐색 | 미커밋 | VS Code 제목 앵커 규칙·PowerShell 파서·Netplan 예제 YAML·`git diff --check` | Jammy arm64 이미지, 핫스팟 Wi-Fi와 TCP 22·SSH 확인, PC 대시보드 절차 갱신. 로컬 링크 111개 및 런북 제목 앵커 33개 확인, 목차 절 번호 추가 | 실제 Pi·핫스팟 접속과 사용자 Codex 미리보기 동작은 미확인
2026-12-06 | 사용자(Pi)·Codex(문서) | 환경 준비 일부 | 미커밋 | `uname -r`, `curl -4` Jammy 저장소 패키지 다운로드, Pi의 `demo_nodes_cpp talker`와 `demo_nodes_py listener` | 핫스팟 SSH 재접속, `5.15.0-1114-raspi`, `ros2-apt-source` 1.3.0 asset 다운로드 및 Humble 예제 송수신 확인. 커널·다운로드는 사용자 출력, 송수신은 사용자 보고 | 패키지·드라이버 버전과 실제 센서·rosbag·웹 입력 검증 대기
2026-12-06 | 사용자(Pi)·Codex(문서) | 센서 USB 인식 | 미커밋 | `lsusb`, `/dev/serial/by-id`·`/dev/v4l/by-id` 목록, `v4l2-ctl --list-devices` | CP2102N 브리지와 U20CAM-1080p-S1의 USB 인식 및 장치 링크 확인(사용자 출력) | 캡처 모드·드라이버·토픽·실제 센서 데이터 검증 대기
2026-12-06 | 사용자(Pi)·Codex(문서) | C1 단독 시험 | 미커밋 | C1 드라이버 시작·스캔 수신 시험 | Pi의 C1 단독 시작·스캔 수신 확인(사용자 보고) | 스캔 주기·프레임·드라이버 버전 로그 및 카메라 단독·동시 구동 기록 대기
2026-12-06 | 사용자(Pi)·Codex(문서) | U20CAM 단독 영상 수신 | 미커밋 | `v4l2_camera` 시작 로그, `timeout 12s ros2 topic hz /camera/image_raw`, `git diff --check` | 카메라 640×480 YUYV 설정 수락, RGB 변환, 짧은 단독 관측에서 수신율 약 29.5 Hz(사용자 로그). 런북에 측정 프로세스 종료와 센서 구동을 구분하는 절차 반영 | `CameraInfo`, 장시간·동시 수신과 부하 검증 대기
2026-12-06 | 사용자(Pi 로그)·Codex | 센서 동시 실행·수신 도구 | 미커밋 | `pytest -q -p no:cacheprovider`, Ruff, Python 3.10 구문, 런북 `bash -n`·제목 링크, `git diff --check` | 258개 시험 통과. 사용자 로그의 V4L2 버퍼 매핑 실패 단계 확인. 센서 실행기와 시간창별 원본 헤더 수신 도구, 실패 로그, `usb_cam` MMAP/MJPG 대체 경로를 추가 | Pi의 MMAP 실패 원인과 대체 경로, 실제 동시 수신 검증 대기
2026-12-06 | 사용자(Pi)·Codex(기록) | C1·U20CAM 동시 수신 | 미커밋 | `python3 tools/pi/check_sensor_topics.py --duration 20` | Pi에서 준비 2초 후 20초 동안 `/scan` 200건·10.00 Hz·`laser` (`1796539053.078512359`→`1796539072.953609555`), `/camera/image_raw` 589건·29.45 Hz·`camera_optical_frame` (`1796539053.090356334`→`1796539073.058199286`). 도구가 동시 수신 확인(사용자 로그) | LAN 화면·물리적 시간 보정·장시간·rosbag 검증 대기
2026-12-06 | 사용자(Pi 화면)·Codex | 대시보드 높이·센서와 웹 단일 실행 | 미커밋 | `pytest -q -p no:cacheprovider`, Ruff, Node 구문 확인, Chrome 모의 라이브 갱신, PowerShell 구문, `git diff --check` | 기존 Pi에서 두 화면 표시(사용자 보고). Chrome의 실제 화면 코드에 모의 센서를 연결해 9회 관측 시 기존 데스크톱 페이지 높이 103px 증가, 수정 후 3개 화면 크기에서 변화 0px. 단일 실행기에서 LAN 허용 IPv4 확인·웹 실패 시 정리 검증. 268개 시험 통과 | 수정본 복사 후 Pi 통합 실행·종료와 갱신 확인 대기
2026-12-06 | 사용자(Pi 화면)·Codex | 레이더 표시·센서 AI 비교·마커 자세 | 미커밋 | Windows `.venv`의 `pytest -q -p no:cacheprovider`, Ruff, Bash·PowerShell·Node·Python 3.10 문법 확인, Chrome 모의 센서 | 사용자가 Pi 단일 실행과 페이지 높이 안정을 확인했다. 새 비교 제어와 독립 근접 경고, LiDAR 표시 설정, ArUco 자세, 선택 경량 점수와 보정 런북을 추가했다. 로컬 시험 305개 통과. Chrome 너비 1280px·390px에서 비교 스위치, 거리별 세 색상, 자세·진북 표시를 모의 입력으로 확인 | Pi에서 새 코드, 고정 마커와 진북 기준, 장시간 동작, 최종 가중치와 실제 미탐·오탐 효과 확인 대기
2026-12-06 | Codex | 가로형 화면·근거리 레이더·각도별 색상 | 미커밋 | `pytest -q -p no:cacheprovider`, Node 구문·`git diff --check`, Chrome 모의 센서 | 시험 305개 통과. Chrome 1280×720·1366×768·1920×1080에서 페이지 스크롤 없이 배치. 390×844는 세로 배치. 각 화면에서 비교 버튼 6회 전환 후 센서 카드·캔버스 크기 동일. 1·3·5 m 거리 변경, 각도별 최근접 색상, 독립 경고 유지 확인. 원형 격자·화면 표적·ChArUco 대안을 런북에 기록 | Pi 연결에서 비대화형 SSH 인증 실패. Pi에 웹 자산 복사 및 현장 화면·실물 보정 확인 대기
2026-12-06 | 사용자(Pi 화면)·Codex | 센서 1:1 배치·위험 패널 가독성 | 미커밋 | 대시보드 테스트 46개, Chrome 모의 센서와 키보드 입력, `git diff --check` | 사용자 화면에서 이전 3 m 레이더와 거리별 색상을 확인했다. 새 화면은 좌우 센서 너비·높이를 같게 두고 44px 조작 영역과 읽기 쉬운 간격을 적용했다. 1920×1080에서 위험 요약을 첫 화면에 확인했다. 1366×768·1920×1080에서 Space로 상세를 열고 실시간 갱신 중 표 포커스와 스크롤 위치가 유지됐다 | 새 HTML·CSS의 Pi 적용과 실제 화면 확인 대기
2026-12-07 | 사용자(Pi 화면)·Codex | 현장 인계 및 실행 런북 | 이번 변경 | `pytest -q -p no:cacheprovider`, Ruff, 스키마 검사, Node 구문 | 사용자가 Pi의 1:1 대시보드 적용을 확인했다. 모니터 패턴을 표시하기 직전에 멈췄다. 실행 런북 Markdown·HTML과 현장 세부 절차를 갱신했다. Windows에서 테스트 305개 및 정적 검사를 통과했다 | 12월 8일 패턴 촬영·예비 내부 보정·CameraInfo 확인부터 진행
2026-12-08 | 사용자(Colab·SSH 인증)·Codex | Epoch 100 NCNN 배포와 AI 비교 | c15e526 | `tools/export_edge_models.py --imgsz 320 --formats ncnn`, `tools/bench_yolo.py`, Pi `sha256sum`, `run_sensors.py --weights`, 실시간 대시보드 및 임시 `predict()` 계측 | Windows 시험 이미지 한 장에서 PT·NCNN 검출 5개 일치. Pi 전송 4개 파일 해시 일치. 실시간 웹 AI ON에서 `person`·`obstacle` 박스 2개 표시, OFF에서 제거. Pi 계측에서 OFF 전환 후 5초간 새 호출 0회·카메라 프레임 11개·LiDAR 시각 10개 갱신, JPEG 응답 확인. AI OFF에서 두 센서가 켜진 상태로 실행 유지 | 현장 정확도, 보정·rosbag, 장시간 지연, 재부팅 이후 기동은 미검증
2026-12-08 | Codex | YLL 현장 인식 추가학습 노트북 | 미커밋 | 노트북 7개 코드 셀 파싱, RTX 4060 합성 검출·분할 실행, 관련 pytest 9개, git diff 검사 | COCO 16종 검출과 ADE20K 5종 의미 분할을 두 경로로 구성했다. 실제 Epoch 100 last.pt의 person 가중치 전이, 합성 데이터로 각 1 epoch, 클래스별 평가와 320px NCNN 내보내기·CPU 추론·재사용을 확인했다 | 공개 데이터 본학습·Colab 런타임·Pi 마스크 표시와 현장 성능은 미검증
2026-12-08 | Codex | 현행 docs 선별·통합·재번호화 | 미커밋 | Markdown·HTML·노트북 링크·앵커, IEEE 번호, pytest 305개, Ruff, 스키마, git diff 검사 | 활성 Markdown 28→14개, 00–13 연속. 기존 03+04·05+06·22+23+24 통합, 안전·Colab 인계 간소화, 참고문헌 형식 갱신. 기존 08과 다른 13개 문서는 archive/docs에 보관. 내부 링크 276개와 앵커 89개 확인 | 문서 및 참조 정리
```
