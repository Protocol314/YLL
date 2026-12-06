# 25. YLL Raspberry Pi 구동 런북

## YLL이 하는 일

YLL은 단일 평면을 스캔하는 RPLIDAR C1과 RGB 카메라를 함께 사용해, 스캔 평면 위·아래의 장애물 미탐을 줄일 수 있는지 검증한다. Raspberry Pi 4B에서 센서를 구동하고 PC 브라우저에서 영상·레이더·각도별 근접 관측을 확인한다.

## 구동 코드

Pi에 Ubuntu Server 22.04 arm64, ROS 2 Humble, C1 드라이버 `sllidar_ros2`, 카메라 드라이버 `v4l2_camera`를 준비한다. Windows와 Pi를 같은 핫스팟에 연결하고 실제 장치 경로와 IPv4를 확인한다. [Pi 설치 절차](27_PI_FIELD_PROCEDURES.md#2-ros-2-humble-설치)

### Windows PowerShell에서 복사

Pi SSH 창에서 기존 실행기를 `Ctrl+C`로 종료한다. Windows PowerShell에서 YLL 저장소 루트로 이동한 뒤 아래 명령을 실행한다. Pi 주소는 현재 환경에 맞춘다.

```powershell
$PiSsh = 'yll@192.168.43.180'
ssh $PiSsh 'mkdir -p ~/yll ~/yll/tools'
scp -r .\src .\configs "${PiSsh}:yll/"
scp -r .\tools\pi "${PiSsh}:yll/tools/"
ssh $PiSsh
```

### Pi SSH에서 올인원 실행

`--dashboard-bind`는 Pi의 사설 IPv4이고, `--allow-client`는 브라우저를 열 PC의 사설 IPv4다. 장치 번호가 바뀌면 확인한 `by-id` 경로를 사용한다.

```bash
source /opt/ros/humble/setup.bash &&
source "$HOME/yll_ros_ws/install/setup.bash" &&
export ROS_DOMAIN_ID=35 ROS_LOCALHOST_ONLY=1 &&
python3 "$HOME/yll/tools/pi/run_sensors.py" /dev/ttyUSB0 /dev/video0 \
  --image-size 640 480 \
  --dashboard-bind 192.168.43.180 --allow-client 192.168.43.176
```

`시작 확인`이 출력되면 허용된 PC에서 [Pi 대시보드](http://192.168.43.180:8765/)를 연다. `Ctrl+C`로 센서와 웹을 함께 종료한다. 로그는 `~/yll-sensor-logs/run-*/`에 기록된다.

| 선택 기능 | 실행 인자 |
| --- | --- |
| 카메라 내부 보정 | `--camera-info <camera.yaml>` |
| 마커 기반 자세 | 내부 보정 인자에 `--pose-map <markers.yaml>` 추가 |
| YOLO 검출 | Pi 추론 가상환경의 Python으로 실행하고 `--weights <로컬 가중치 또는 NCNN 폴더>` 추가. 화면에서 AI를 켠다. |
| 경량 판단 점수 | YOLO 인자에 `--decision-model <판단 모델 JSON>`, `--calibration <검증된 리그 보정 YAML>`, `--clock-offset-ns <실측한 카메라−LiDAR 시간차>` 추가 |

[모델 설치와 실행](27_PI_FIELD_PROCEDURES.md#54-yolo와-경량-판단-모델) · [모니터 내부 보정](27_PI_FIELD_PROCEDURES.md#모니터-내부-보정) · [현재 작업 상태](../PROJECT_STATUS.md)

## ROS 2에서 작동하는 방식

| 구성 | 역할 |
| --- | --- |
| C1 드라이버 | `/scan`에 `sensor_msgs/msg/LaserScan` 발행 |
| USB 카메라 드라이버 | `/camera/image_raw`에 `sensor_msgs/msg/Image`, `/camera/camera_info`에 `sensor_msgs/msg/CameraInfo` 발행 |
| [올인원 실행기](../tools/pi/run_sensors.py) | 센서와 웹을 시작하고 [수신 확인 도구](../tools/pi/check_sensor_topics.py)로 두 원본 헤더가 갱신되는지 확인 |
| [라이브 어댑터](../src/yll/dashboard/live_ros.py)와 [웹 서버](../src/yll/dashboard/server.py) | Pi의 같은 ROS 도메인에서 스캔·영상을 구독한다. 최근 스캔의 15° 구간별 유효 최단 거리와 같은 영상 프레임의 JPEG·검출을 브라우저에 제공한다. |

브라우저의 스위치는 비교에 사용할 입력과 AI 처리를 조절한다. ROS 원본 토픽과 취득 시각을 보존한다. LiDAR를 비교에서 꺼도 별도 실측 근접 경고를 표시한다. 각도별 거리 색상과 레이더 배율은 표시 설정이다. [화면 조작](27_PI_FIELD_PROCEDURES.md#53-센서ai-비교와-레이더-표시-설정)

## 로컬 경량 판단 모델

YOLO26n은 영상에서 장애물 후보의 클래스·박스·신뢰도를 얻는다. 경량 판단 모델은 **표준 라이브러리 로지스틱 회귀**(`logistic_regression_stdlib` v1)다. 독립 정답의 위험 후보 여부를 학습하고, 유효한 보정과 시간 짝짓기를 거친 후보에 위험 비교 점수를 붙인다.

- 입력은 검출 클래스·신뢰도, 정규화된 박스 위치·크기, 박스 안에 투영된 LiDAR 반사의 개수·최단 거리·중앙값·거리 폭, 센서 시각 차다.
- 모델 JSON은 특징 순서, 학습 평균·스케일, 가중치·편향, 검증 분할에서 선택한 기준값과 가중치 해시를 담는다. 결측값은 학습 평균으로 채우고 관측 여부 마스크를 붙인다. 모델은 입력의 가중합을 시그모이드 점수로 변환한다.
- 점수는 보정되지 않은 연구용 비교값이다. 영상 단독 후보의 거리는 미확정으로 두고, 배경 반사 대응이 불확실하면 모호 상태를 표시한다. 실측 근접 경고는 독립 판단 경로에서 유지한다.
- Pi 현장 가중치 검증은 보정과 기준선 확인 뒤 진행한다.

[경량 모델 구현](../src/yll/dashboard/decision_model.py) · [특징 추출](../src/yll/feature_extractor.py) · [학습 코드](../src/yll/training.py)
