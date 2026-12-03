# 25. 하드웨어 목록과 보드 배치 판단

> 보관 기록. 현재 보드 배포·측정 절차는 [성능·배포](../../docs/13_PERFORMANCE_DEPLOYMENT.md), 현장 순서는 [Pi 실습 가이드](../../docs/25_PI_WEEKEND_RUNBOOK.md)에 있다.
>
> 작성: 2026-11-24. 연구 방향은 "하드웨어는 단순하게, 동작은 소프트웨어로"이다.
> 성능 수치는 측정 전 TARGET이다. 구매 링크·가격·배송은 [구매 목록](../../docs/26_HARDWARE_LIST.md)에 정리했다(국내 배송, 2026-11-24 확인).

## 1. 먼저 구분할 것: 학습과 추론

- **학습**은 PC(RTX 4060)나 Colab에서 한 번 하면 된다. 보드로 옮기지 않는다.
- **추론**은 배치한 장치가 **매 프레임** 해야 한다. 학습을 PC에서 끝내도 보드는 YOLO 추론을 계속 돌려야 한다.
- 경량화(입력 크기 축소, INT8 양자화, ONNX/NCNN 변환)는 추론 비용을 줄인다. 다만 몇 배 단위로 줄어들 뿐이다.

## 2. 아두이노 우노에 YOLO26n을 올릴 수 있는가

YOLO26n 수치는 이 PC에서 로컬 가중치로 직접 셌다(`yolo26n.pt`, ultralytics 8.4.218). 우노 수치는 ATmega328P 공개 사양이다.

| 항목 | YOLO26n이 필요로 하는 것 | Arduino Uno (ATmega328P) | 차이 |
|---|---|---|---|
| 가중치 저장 | 파라미터 2,572,280개 → INT8로도 약 2.5 MB | 플래시 32 KB (부트로더 0.5 KB 제외) | 약 80배 부족 |
| 입력 영상 1장 | 320×320 흑백 = 102,400 B, 96×96 흑백도 9,216 B | SRAM 2 KB | 96×96도 4배 이상 부족 |
| 연산량 | 1.54 GFLOPs/프레임 (입력 320), 6.24 GFLOPs (입력 640) | 16 MHz 8비트, 부동소수점 장치 없음 | **추정**으로 프레임당 수십 분 수준 |
| 카메라 입력 | USB 웹캠 스트림 수신 | USB 호스트·카메라 인터페이스 없음 | 불가 |
| C1 LiDAR 수신 | 460800 baud 직렬 | 16 MHz에서 설정 가능한 가장 가까운 속도는 500000 baud(+8.5% 오차, 허용 범위 약 ±2% 초과). 하드웨어 UART 1개는 USB 시리얼과 공유 | 안정 수신 어려움 |

**결론:** 우노에서는 YOLO26n도, 그보다 작은 검출 CNN도 돌릴 수 없다. 메모리 크기에서 이미 수십~수천 배 차이가 나므로 경량화로 메울 수 있는 간격이 아니다.

반면 **경량 판단 모델은 우노에 들어간다.** 로지스틱 회귀(특징 약 30개 → 파라미터 31개)나 작은 MLP(30→64→32→1, 파라미터 약 4,100개 → INT8 약 4 KB)는 플래시에 충분히 들어간다. 다만 그 입력(YOLO 박스, LiDAR 대응 특징)은 호스트가 계산해서 보내야 한다.

**결정:** 우노는 쓰지 않는다. 경고 출력은 Pi GPIO에 연결한 부저·LED로 한다([구매 목록 §4](../../docs/26_HARDWARE_LIST.md#4-구매하지-않는-것)). 이때도 융합 처리가 멈추면 경고가 조용히 꺼지지 않고 "UNKNOWN"(감지 불가)을 알리게 한다. 경고는 판단을 사람에게 보여 주는 장치이지 안전 장치가 아니다(docs/14).

## 3. 구성 (ADR-011 결정 반영)

| 단계 | 장치 | 비고 |
|---|---|---|
| 개발 | 노트북(RTX 4060) + C1 + USB 카메라 | 학습·디버깅. 같은 시계라 시간 정합이 쉽다 |
| **최종 시연 (보드 단독)** | Pi 4B 8GB가 C1·USB 카메라 수집 + YOLO26n CPU 추론(NCNN/ONNX) + 융합 + GPIO 부저 경고 | Pi 실측 전(§6). 우노·ESP32 없음 |
| 필요할 때만 | Pi 5 + AI 가속 HAT, 또는 Jetson Orin Nano | §6 측정이 요구 갱신율에 못 미칠 때만. **구매 필요** |

배포 순서는 docs/13를 따른다.
1. PC에서 PyTorch 기준선(정확도·시간)을 확보한다.
2. ONNX/NCNN으로 변환하고, 필요하면 INT8로 양자화한다.
3. 같은 시험 세트로 정확도 회귀를 확인한다.
4. 보드에서 p50/p95/p99와 drop을 측정한다.

## 4. 장비 목록

구매 품목, 보정 도구, 실험 표적은 [구매 목록](../../docs/26_HARDWARE_LIST.md)에서 확인한다. 표적별 목적은 [데이터셋·라벨링](../../docs/10_DATASET_AND_LABELING.md)에 정리했다.

## 5. 결정 사항과 남은 결정

- **결정 (2026-11-24, ADR-011):** 최종 시연은 노트북 없이 **보드 단독**으로 한다. 보유한 Pi 4B 8GB에서 먼저 측정하고, 부족할 때만 가속기 구매를 검토한다.
- **결정 (2026-11-24, Hardware-List):** 카메라는 USB(UVC) 카메라(후보 Innomaker U20CAM-1080P)로 한다. 우노·ESP32는 사지 않고, 경고는 Pi GPIO 부저로 낸다.
- 남은 결정: 요구 갱신율(Hz) 목표. 이 값이 §6 측정 결과와 비교할 기준이다.

## 6. 보드 단독 준비 상태와 Pi 측정 절차

### PC에서 끝낸 것

| 항목 | 결과 | 근거 |
|---|---|---|
| 내보내기 | `weights/edge/`에 NCNN·ONNX × 입력 320·640 (git 제외) | `tools/export_edge_models.py`, `export_manifest.json`(SHA256) |
| 변환 정확도 스모크 | PyTorch·ONNX·NCNN 검출 일치: IoU 1.0, 신뢰도 차 0.0 (이미지 1장) | `results/summaries/bench/pc_cpu/*.json` |
| letterbox 일치 | `.pt` 기본 예측은 직사각형 입력이라 고정 크기 모델과 신뢰도 최대 0.18 차이 → 평가·노트북 모두 `rect=False` | ADR-011 |
| Pi 패키지 | Ubuntu 22.04 arm64 / Python 3.10에서 모든 패키지가 미리 빌드된 wheel로 해석됨 | `tools/pi/requirements-edge.txt` (설치는 미검증) |

참고로 PC CPU(x86, 노트북) 측정값은 아래와 같다. 30회 측정의 p50이며 단위는 ms다. **Pi 성능이 아니다.**

| 모델 | 입력 | 추론 | 호출 전체 |
|---|---:|---:|---:|
| ONNX | 320 | 5.5 | 11.0 |
| NCNN | 320 | 13.8 | 19.9 |
| PyTorch | 320 | 13.0 | 17.8 |
| ONNX | 640 | 15.9 | 23.1 |
| NCNN | 640 | 42.4 | 49.7 |

공개 자료로는 Pi 5(Cortex-A76)에서 YOLO26n NCNN 입력 640이 약 67 ms/장이라는 Ultralytics 수치가 있다(docs/18 #29, `VENDOR CLAIM`). Pi 4(Cortex-A72) 수치는 찾지 못했다. 직접 잰다.

### Pi에서 할 일 (미검증 스크립트)

1. PC의 현재 프로젝트 소스와 설정을 Pi의 새 폴더에 복사한다. GitHub 접근이 복구되기 전에는 PC 작업본으로 옮길 수 있다.
2. Colab 학습 모델을 비교하려면 `data/bench/bus.jpg`, `weights/colab_yolo26n/edge/export_recovery_20261126T154412Z_833db5dd/` 전체, `results/summaries/bench/colab_20261127/pt_320.json`과 `pt_640.json`을 같은 상대 위치에 복사한다. NCNN 디렉터리는 인계 해시 검증을 위해 통째로 복사한다.
3. `bash tools/pi/setup_edge_env.sh`로 새 가상환경 `~/yll-edge-venv`를 만든다. 이 스크립트는 시스템 Python을 변경하지 않으며 `python3-venv`가 필요하다.
4. `bash tools/pi/bench_edge.sh "$HOME/yll-edge-venv" 50 colab`으로 NCNN·ONNX 각 320·640을 해당 크기의 Colab `best.pt` PC 결과와 비교한다. 출력은 `results/bench/pi_colab_<호스트>_<UTC>/`에 남는다. 인자 없이 실행하면 기존 사전학습 모델 기준을 사용한다.
5. 결과 JSON을 `results/summaries/bench/`로 옮겨 커밋한다. 요구 갱신율과 비교해 가속기 필요 여부를 판단한다(ADR로 기록).

YOLO 외 처리(LiDAR 전처리·대응·경량 판단)도 Pi에서 돌아야 한다. 현재 `src/yll` 핵심은 표준 라이브러리 위주라 Pi에서 따로 빌드할 것이 없지만, Python 3.10 실행은 아직 검증하지 않았다(`pytest`를 Pi에서 돌려 확인).

## 7. 도착 당일 첫 센서 기록

OS 설치, 센서 동시 구동, 보정, 첫 세 rosbag과 재생 확인은 [Pi 실습 가이드](../../docs/25_PI_WEEKEND_RUNBOOK.md)에 따른다.

센서를 켜고 ROS 환경을 읽은 Pi 셸에서 `bash tools/pi/inspect_ros_env.sh`로 환경을 확인한다. 실측한 장치와 발행 토픽·QoS는 `configs/hardware.yaml`과 `configs/ros.yaml`에 기록한다. [장비 확인](../../docs/25_PI_WEEKEND_RUNBOOK.md#4-c1과-카메라-동시-실행) · [녹화 체크리스트](../../checklists/FIELD_CAPTURE.md)
