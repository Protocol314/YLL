# YLL · YOLO–LiDAR–Lightweight AI

**Raspberry Pi 4에서 카메라와 2D LiDAR로 사람·물체·주행 표면을 인식하는 경량 비전 연구**

![YOLO26n](https://img.shields.io/badge/vision-YOLO26n-2563eb) ![Raspberry Pi 4](https://img.shields.io/badge/edge-Raspberry%20Pi%204-c51a4a) ![ROS 2 Humble](https://img.shields.io/badge/ROS%202-Humble-22314e) ![NCNN](https://img.shields.io/badge/inference-NCNN%20320px-16a085) ![Research](https://img.shields.io/badge/status-research-f59e0b)

YLL은 RGB 카메라의 객체 검출과 표면 분할, RPLIDAR C1의 거리 관측을 결합하는 프로젝트다. 소형 모빌리티에 탑재할 수 있도록 YOLO26n 계열 모델을 추가학습하고 320px NCNN으로 변환했다. LiDAR와 카메라의 시간·공간 보정과 실제 환경에서의 융합 성능을 검증하고 있다.

[모델 명세](docs/16_YLL_VISION_MODELS.md) · [학습과 평가](docs/11_COLAB_HANDOFF.md#현장-인식-추가학습-결과) · [Pi 실행 가이드](docs/13_PI_WEEKEND_RUNBOOK.md) · [프로젝트 상태](PROJECT_STATUS.md)

[YLL-Python-Code](https://github.com/Protocol314/YLL-Python-Code)에서 Colab 노트북과 Python 코드만 모아 볼 수 있다.

[YLL-Visual](https://github.com/Protocol314/YLL-Visual)에서 실험 장치 구성과 카메라·LiDAR 탐지 과정을 3D로 살펴볼 수 있다.

## 모델과 가중치

| 모델 | 출력 | 학습 | 검증 | 가중치 |
| --- | --- | --- | --- | --- |
| 기준 검출기 | 사람·장애물 박스 | Open Images 119,000장, 100 epochs | 21,000장 | 로컬 `weights/yll_140k_epoch100/` 및 Pi |
| 현장 객체 검출기 | 사람·차량·생활 물체 등 16종 박스 | COCO 50,000장, 20 epochs | 2,000장 | [320px NCNN 모델](models/scene_v2/detect/) · [Hugging Face 모델 카드](https://huggingface.co/JTech-Dev/yll-scene-v2-detect) |
| 표면 분할기 | 벽·바닥·도로·보도·기타의 픽셀 마스크 | ADE20K·COCO-Stuff 50,000장, 20 epochs | 2,000장 | [320px NCNN 모델](models/scene_v2/semantic/) · [Hugging Face 모델 카드](https://huggingface.co/JTech-Dev/yll-scene-v2-semantic) |

| 객체 검출 | 의미 분할 |
| --- | --- |
| [![Hugging Face에서 YLL 객체 검출 모델 열기](docs/images/yll-scene-v2-detect-og.png)](https://huggingface.co/JTech-Dev/yll-scene-v2-detect) | [![Hugging Face에서 YLL 의미 분할 모델 열기](docs/images/yll-scene-v2-semantic-og.png)](https://huggingface.co/JTech-Dev/yll-scene-v2-semantic) |

공개 NCNN 폴더에는 실가중치 `model.ncnn.bin`, 구조 파일 `model.ncnn.param`, 메타데이터와 변환 매니페스트가 있다. PyTorch 원본 `best.pt`와 학습 기록은 [검출 Drive 폴더](https://drive.google.com/drive/folders/1KMihNxltmDdBYBZNboLDvlTGxwsMCMOu)와 [분할 Drive 폴더](https://drive.google.com/drive/folders/1KuDQTsmoKhiPDx6lxCXKmjOTS3P9BK-1)에 있다. Drive 접근에는 해당 계정의 권한이 필요할 수 있다. 모델의 클래스, 파라미터와 SHA-256은 [영상 모델 명세](docs/16_YLL_VISION_MODELS.md)에 기록했다.

객체 검출기는 기존 14만 장 데이터셋의 최종 가중치에서 추가학습했다. 표면 분할기는 별도 가중치와 데이터로 학습한 독립 모델이다. 모델 가중치의 라이선스와 데이터셋 사용 조건은 [라이선스 문서](docs/07_RISKS_SAFETY_LICENSE.md)를 확인한다.

## 학습 결과

![객체 검출 및 의미 분할 모델의 20 epoch 공개 검증 곡선](results/summaries/colab/scene_v2_train50k01/training_curves.png)

위 그래프는 각 20 epoch 학습 중 512px 공개 검증 기록을 표시한다. 원본은 [검출 CSV](results/summaries/colab/scene_v2_train50k01/detect_results.csv)와 [분할 CSV](results/summaries/colab/scene_v2_train50k01/semantic_results.csv)다. 각 데이터셋의 검증 이미지 2,000장과 Colab T4 런타임을 사용했다.

| 모델 | 지표 | `best.pt` 512px | `best.pt` 320px |
| --- | --- | ---: | ---: |
| 객체 검출 | mAP50 | 0.4740 | 0.3867 |
| 객체 검출 | mAP50–95 | 0.3240 | 0.2617 |
| 표면 분할 | mIoU | 0.6630 | 0.6300 |
| 표면 분할 | 픽셀 정확도 | 0.8908 | 0.8784 |

표의 수치는 PyTorch `best.pt`로 얻은 공개 검증 결과다. NCNN 변환본은 Colab과 Windows CPU에서 출력 형식을 확인했다. 신규 두 모델의 Pi 지연과 현장 정확도는 측정 전이다. 기준 모델의 Open Images 검증과 신규 모델의 검증은 데이터와 클래스가 다르므로, 현장 비교에는 같은 장면과 정답을 사용한다. [평가 기록](docs/11_COLAB_HANDOFF.md#현장-인식-추가학습-결과)

## 시스템 구성

![카메라의 객체 검출·표면 분할과 LiDAR의 원본 스캔이 융합 처리와 로컬 웹 대시보드로 이어지는 시스템 순서도](docs/diagrams/yll-system-architecture.png)

[Mermaid 순서도 원본](docs/diagrams/yll-system-architecture.mmd)

원본 `/scan`을 보존하고, 영상에만 나타난 객체의 거리는 검증된 대응이 확보될 때까지 미확정으로 둔다. 카메라 내부 보정과 LiDAR 외부·시간 보정, 독립 현장 데이터 평가가 후속 실험이다. [시스템 구조](docs/03_SYSTEM_ARCHITECTURE.md) · [LiDAR 대응](docs/05_LIDAR_ASSOCIATION.md)

## 실험 장치 사진

Raspberry Pi 4 Model B, SLAMTEC RPLIDAR C1, InnoMaker U20CAM-1080p-S1로 독립형 시험 장치를 구성했다. 카메라는 수평 LiDAR 위에 배치하고, 두 센서를 Raspberry Pi에 연결했다. 세 장면의 rosbag2 시험에서는 장치의 위치를 고정하고 스캔·영상·카메라 정보를 기록했다.

| LiDAR와 카메라 확대 | Raspberry Pi를 포함한 전체 장치 |
| --- | --- |
| ![수평으로 놓은 RPLIDAR C1 위에 전방 USB 카메라를 세운 모습](docs/images/yll-sensor-module.png) | ![센서 받침과 Raspberry Pi 4B를 연결한 독립형 장치의 전체 배치와 배선](docs/images/yll-complete-rig.png) |

## Pi 대시보드 실측

Pi 4B에서 320px NCNN 검출·의미 분할 모델을 같은 카메라 프레임에 실행한다. 카메라 패널의 **캡처** 버튼을 누르면 현재 영상, 수신 상태, 표시 FPS와 AI 분석 정보를 PNG로 내려받는다.

아래 두 캡처는 약 3 m 거리에서 촬영한 같은 실내 장면이다.

| AI ON · 객체 박스와 의미 분할 | AI OFF · 원본 영상 |
| --- | --- |
| ![AI ON 화면의 의자와 테이블 검출 박스, 벽·바닥 분할 마스크](results/summaries/bench/pi_20261214_dashboard/ai-on.png) | ![AI OFF 화면의 같은 실내 장면 원본 영상과 수신 상태](results/summaries/bench/pi_20261214_dashboard/ai-off.png) |
| 표시 9.6 FPS · 검출 5개(의자 4개·테이블 1개) · 추론 1.3 FPS | 표시 10.5 FPS · 분석 창 닫힘 |

2026-12-14 한국시간에 U20CAM과 RPLIDAR C1을 연결해 별도로 전환을 시험했다. **AI OFF**에서 진행 중이던 추론이 끝난 뒤 6초 동안 검출과 분할의 새 추론 호출은 각각 **0회**였다. 그동안 카메라 미리보기는 **25회**, LiDAR 관측은 **12회** 갱신됐다. AI를 켜자 두 모델의 추론이 재개됐다. 표의 FPS는 캡처 순간에 표시된 값이다. [Pi 계측 요약](results/summaries/bench/pi_20261214_scene_v2_dual.json) · [전환 시험 절차](docs/13_PI_WEEKEND_RUNBOOK.md#ai-전환-확인)

### 약 3 m 장면의 20초 실측

2026-12-14에 위 캡처와 같은 장면에서 Windows Chrome의 전경 탭으로 AI OFF와 ON을 각각 20초간 측정했다. 아래 값은 각 구간의 평균이다.

| AI 상태 | 카메라 표시 FPS | YOLO 추론 FPS | 대시보드 LiDAR 갱신률 |
| --- | ---: | ---: | ---: |
| OFF | 9.25 (185프레임) | 0.00 (0프레임) | 1.85 Hz (37회) |
| ON | 9.50 (190프레임) | 1.85 (37프레임) | 1.80 Hz (36회) |

YOLO FPS는 발행된 분석 프레임 수를 기준으로 집계했다. LiDAR는 대시보드가 받은 첫 광선 시각의 갱신을 셌다. 두 구간에서 카메라와 LiDAR 수신이 유지됐다. [20초 실측 기록](results/summaries/bench/pi_20261214_dashboard_20s.json) · [실측 절차와 집계 기준](docs/13_PI_WEEKEND_RUNBOOK.md#약-3-m-장면의-20초-실측)

센서 정보에서 카메라 취득 시각과 LiDAR 첫·마지막 광선 시각은 화면의 첫 관측이 속한 분의 시작을 기준으로 `42s 123ms`처럼 표시한다. API와 기록에는 원본 나노초 시각을 보존한다. [캡처와 센서 시각](docs/13_PI_WEEKEND_RUNBOOK.md#카메라-캡처와-센서-시각)

## Pi 4B 현장 검증 결과

개선 전후 비교에는 Windows 자동 계측 도구를 사용했다. [Windows 자동 계측 절차](docs/13_PI_WEEKEND_RUNBOOK.md#windows에서-20초-offon-자동-계측)

2026-12-14에 AI OFF·ON을 각각 20초간 측정했다. 15 Hz 미리보기와 브라우저 표시 경로 개선 후 Chrome 표시 평균은 OFF 8.80 → 13.60 FPS, ON 8.35 → 13.60 FPS였고 두 구간 모두 10 FPS 기준을 충족했다.

첫 세 현장 bag의 `/scan`, 카메라 영상, `CameraInfo`는 저장본과 재생본의 메시지 수·원본 헤더가 일치했다. Pi에서 동일 영상 15장씩 비교한 결과 현재 YOLO 모델은 두 표적 장면에서 객체 박스를 생성하지 않았다. 독립 표적 보정과 B0–B4 실측 비교는 대기 중이다.

[현장 검증 상세](docs/23_PI_FIELD_RESULTS.md) · [수치 요약 JSON](results/summaries/bench/pi_20261214_field_results.json)

## 시작하기

Pi의 Ubuntu 22.04와 ROS 2 Humble 설치부터 센서 구동, 대시보드 및 녹화까지 [Pi 실행 런북](docs/13_PI_WEEKEND_RUNBOOK.md)에 정리했다. 웹 대시보드는 Pi와 같은 네트워크에서 Pi의 현재 IP 주소와 포트 `8765`로 접속한다.

모델의 학습·평가·변환은 [현장 인식 Colab 노트북](notebooks/YLL_colab_yolo26n_scene_finetune.ipynb)과 [Colab 인계 가이드](docs/11_COLAB_HANDOFF.md)를 사용한다. 기존 기준 검출기의 학습은 [14만 장 본학습 노트북](notebooks/YLL_colab_yolo26n_140k_finetune.ipynb)에 있다.

Windows에서 개발 환경과 오프라인 시험을 실행한다.

```powershell
uv venv .venv --python 3.12
uv pip install --python .venv\Scripts\python.exe -e ".[dev,dashboard]"
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\ruff.exe check src tests tools
.venv\Scripts\python.exe -m yll.schema --out schemas --check
```

## 저장소 안내

| 경로 | 내용 |
| --- | --- |
| [docs/](docs/) | 연구 범위, 구조, 보정, 실험, 모델과 실행 가이드 |
| [notebooks/](notebooks/) | 데이터 준비, 학습, 평가, 모델 변환 |
| [models/scene_v2/](models/scene_v2/) | 객체 검출·표면 분할의 320px NCNN 모델과 변환 기록 |
| [src/yll/](src/yll/) · [tools/](tools/) | 센서 처리, 융합, 대시보드와 실행 도구 |
| [configs/](configs/) · [schemas/](schemas/) | 시스템 설정과 데이터 계약 |
| [results/summaries/](results/summaries/) | 학습 및 실험 요약과 근거 |
| [tests/](tests/) · [fixtures/](fixtures/) | 자동 시험과 합성 입력 |
| [archive/](archive/) | 이전 문서와 실험 기록 |
| [yll-code/](yll-code/) | Git 기록 열람용 웹 앱 |

[연구 개요](docs/00_PROJECT_BRIEF.md) · [실험 및 안전](docs/07_RISKS_SAFETY_LICENSE.md) · [합성 실험](docs/12_SYNTHETIC_EXPERIMENTS.md) · [참고문헌](docs/09_REFERENCES.md) · [기여 지침](AGENTS.md)
