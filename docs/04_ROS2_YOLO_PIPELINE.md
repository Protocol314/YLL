# 04. ROS 2 시간·QoS와 YOLO26n 영상 처리

## 실제 환경

Pi 4B는 Ubuntu 22.04 arm64·ROS 2 Humble에서 `sllidar_ros2`와 USB 카메라 드라이버를 운용한다. 원본 `/scan`의 타입·속도·프레임·QoS와 `/camera/image_raw`·`/camera/camera_info`의 해상도·취득 시각 의미를 기록한다. Windows 11의 개발·추론 환경과 Pi의 ROS 환경은 각자의 실행 명령을 따른다. WSL이나 다른 호스트와 ROS를 연결하는 시험에서는 DDS 발견·통신 도메인·시계를 양쪽에서 확인한다.

## ROS2 표준 메시지 명세의 핵심

`LaserScan.header.stamp`는 첫 광선의 측정 시각이다. `time_increment`는 광선 간 간격, `scan_time`은 스캔 사이 간격이다. 10 Hz 스캔의 처음과 마지막 광선은 서로 다른 시각일 수 있다. 취득 헤더와 실제 드라이버 값부터 확인한다.

## 시계·스캔 시간 정책

1. 영상은 취득 시각, 스캔은 첫 광선 시각을 기록한다. 신뢰할 수 있는 `time_increment`는 `t_ray_i = stamp + i * time_increment`에 적용한다. 필드가 없거나 비정상이라면 광선 시각을 미확정으로 진단한다.
2. 카메라−LiDAR 오프셋을 기록하고 카메라 시각에서 이 값을 빼 LiDAR 시계에 맞춘다. 시계 동기화 방식, 측정 오프셋과 지터, 카메라 타임스탬프의 의미를 남긴다.
3. TF를 사용하는 경우 실제 취득 시점의 변환을 조회한다. 조회 실패나 시계 미확정이면 센서별 관측을 보존하고 대응을 보류한다. 대표 스캔 시각으로 근사한 정지 장면은 해당 조건을 명시한다. [검증 조건](03_SYSTEM_ARCHITECTURE.md#게이트-통과-조건)

## 동기화 방식

- **녹화·재생**은 원본 토픽의 헤더 시각을 rosbag2로 보존한다. 같은 데이터의 반복 재생에서 짝 선택과 만료 상태가 일치해야 한다.
- **온라인**은 허용 시간 창 내의 스캔 후보와 관련 광선의 시각을 확인한다. `max_pair_skew_ms=50`은 시험 초깃값이다. ApproximateTime은 후보 페어를 찾는 데 쓸 수 있으며 검증된 광선별 시각과 이동 보정이 별도로 필요하다.
- `ros2 topic info <topic> -v`에서 퍼블리셔와 구독자의 `BEST_EFFORT`/`RELIABLE` 호환성과 입력 QoS를 확인한다. 큐 깊이와 드롭률을 기록한다.

## 토픽 / 서비스 예시

| 토픽 | 메시지 또는 역할 |
| --- | --- |
| `/scan` | `sensor_msgs/msg/LaserScan`, 드라이버 원본 |
| `/camera/image_raw` | `sensor_msgs/msg/Image` |
| `/camera/camera_info` | `sensor_msgs/msg/CameraInfo` |
| `/tf_static` | `tf2_msgs/msg/TFMessage`, TF 운용 시 |
| `/vision/detections`, `/fusion/obstacles`, `/fusion/risk_sectors` | 후속 ROS 어댑터의 출력 후보. 현재 핵심 계약은 Python 타입·JSONL을 사용한다. |
| `/fusion/diagnostics` | ROS 어댑터로 낼 경우 `diagnostic_msgs/msg/DiagnosticArray` |

## diagnostics

카메라·LiDAR·YOLO·융합 처리율, 시계 오프셋·페어 스큐·TF 지연, 큐 깊이·프레임 드롭·만료 비율, 무효 광선과 센서별 미대응 횟수를 남긴다. [지연 측정과 Pi 벤치마크](06_PERFORMANCE_DEPLOYMENT.md)

## 현장 커맨드 (실제 작업 시 확인)

[센서 동시 구동](../archive/docs/27_PI_FIELD_PROCEDURES.md#4-c1과-카메라-동시-실행)에서 원본 타입·QoS·속도를, [시간 확인](../archive/docs/27_PI_FIELD_PROCEDURES.md#63-시간-확인)에서 헤더 시각과 오프셋을 확인한다. TF가 발행되면 아래처럼 조회한다. 프레임 이름은 실제 TF 트리에 맞춘다.

```bash
ros2 run tf2_ros tf2_echo base_link laser
```

## YOLO26n 영상 인식·학습 파이프라인

### 기본 모델 선택

Pi 웹의 배포 모델은 Epoch 100 `last.pt`에서 추출한 YOLO26n Detect 320px NCNN이다. `person`·`obstacle`의 박스와 클래스·신뢰도를 출력한다. [Pi 실행·토글 검증](13_PI_WEEKEND_RUNBOOK.md#ai-전환-확인)

별도 추가학습 노트북은 생활 물체 박스 검출과 벽·바닥·차도·보도 픽셀 분할을 두 모델로 시험한다. 현재 웹에는 검출 박스 표시 경로가 있다. 의미 분할의 Pi 표시는 후속 구현이 필요하다. 탐지 박스는 영상상의 존재 후보이며 실제 거리 대응에는 LiDAR와 보정·시간 게이트를 사용한다. [현장 인식 추가학습](../notebooks/YLL_colab_yolo26n_scene_finetune.ipynb)

### 추론 입력 계약

세션·프레임 ID, 영상의 취득 시각(ns)과 시계 영역, 카메라 광학 프레임, 원본 해상도, BGR/RGB 순서와 보정 버전을 기록한다. 라이브 웹은 선택된 최신 카메라 프레임을 처리하며, 앞선 추론 결과에 새 프레임의 취득 시각을 붙이지 않는다. [ROS 입력 어댑터](../src/yll/dashboard/live_ros.py)

### YOLO 출력 계약

원본 촬영 영상의 `xyxy` 픽셀 좌표, 클래스 ID·이름과 신뢰도를 [frame_from_arrays](../src/yll/vision/convert.py)로 변환한다. 이미지 레터박스·크롭·리사이즈 후 좌표 복원을 검증한다. `calibration_id`와 가중치를 식별하는 `model_id`를 연결하고, 추론 시작·완료 시각을 취득 시각과 별도로 남긴다.

### 학습 및 검증

[Colab 작업·인계](11_COLAB_HANDOFF.md)에 따라 학습 분할·모델·가중치 해시·버전·신뢰도 임계값을 기록한다. 이전 모델과 새 모델은 같은 현장 홀드아웃에서 클래스 이름을 기준으로 사람의 미검출·오검출을 비교한다. [실험 평가 프로토콜](../archive/docs/11_EVALUATION_PLAN.md)

### 초깃값 예시(성능 보장 아님)

저장소 루트의 로컬 기본 가중치와 예제 이미지로 검출 형태를 확인할 수 있다.

```python
from ultralytics import YOLO

model = YOLO("weights/yolo26n.pt")
result = model.predict("data/bench/bus.jpg", imgsz=640, conf=0.20, rect=False)[0]
```

예시 신뢰도는 0.20이다. 배포 임계값은 현장 검증의 재현율과 오탐으로 정한다.

### 성능/이식성

PC에서는 전처리·모델·후처리·전송을 구분해 시간을 측정한다. Pi 배포 후보는 320px NCNN 결과와 기존 모델의 차이를 확인하고 실제 센서·웹 구동 중 지연을 측정한다. [성능·배포](06_PERFORMANCE_DEPLOYMENT.md) · [사용 조건](07_RISKS_SAFETY_LICENSE.md)

## 수락 조건

- 원본 광선 `NaN`·무한대·0과 헤더를 보존하며 전처리에서 무효를 표시한다.
- 카메라·LiDAR 누락, TF 오류와 시계 스큐를 재생한다. 100 ms 과거 영상은 시험 초깃값 아래에서 현재 영상으로 연결하지 않는다.
- AI OFF에서 새 YOLO 호출이 멈추고 원본 영상과 LiDAR 수신이 계속되는지 확인한다.
