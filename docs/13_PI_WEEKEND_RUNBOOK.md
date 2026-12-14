# 13. YLL Raspberry Pi 구동 런북

## YLL이 하는 일

YLL은 단일 평면을 스캔하는 RPLIDAR C1과 RGB 카메라를 함께 사용해, 스캔 평면 위·아래의 장애물 미탐을 줄일 수 있는지 검증한다. Raspberry Pi 4B에서 센서를 구동하고 PC 브라우저에서 영상·레이더·각도별 근접 관측을 확인한다.

## 구동 코드

Pi의 Ubuntu Server 22.04 arm64, ROS 2 Humble, `sllidar_ros2`, `v4l2_camera` 환경에 검출·의미 분할의 320px NCNN을 배치했다. 설치된 Pi에서는 [올인원 실행](#pi-ssh에서-올인원-실행)부터 진행한다. Windows와 Pi를 같은 네트워크에 연결하고 실제 장치 경로와 IPv4를 확인한다. [Pi 설치 절차](../archive/docs/27_PI_FIELD_PROCEDURES.md#2-ros-2-humble-설치) · [모델 변환·재설치](../archive/docs/27_PI_FIELD_PROCEDURES.md#54-yolo와-경량-판단-모델)

### Windows PowerShell에서 복사

실행기 소스를 처음 배치하거나 갱신할 때 사용한다. 전경에서 실행 중인 센서·웹 실행기는 해당 Pi SSH 창에서 `Ctrl+C`로 종료한다. Windows PowerShell에서 YLL 저장소 루트로 이동하고 현재 Pi 주소를 지정한다.

```powershell
$PiSsh = 'yll@192.168.43.180'
ssh $PiSsh 'mkdir -p ~/yll ~/yll/tools'
scp -r .\src .\configs "${PiSsh}:yll/"
scp -r .\tools\pi "${PiSsh}:yll/tools/"
ssh $PiSsh
```

### Pi SSH에서 올인원 실행

이미 대시보드가 열리고 두 센서가 갱신되면 기존 실행을 사용한다. Pi를 재부팅했거나 실행기가 종료됐다면 SSH에서 아래 명령으로 다시 시작한다. `--dashboard-bind`에는 Pi의 사설 IPv4를, `--allow-client`에는 브라우저를 열 PC의 사설 IPv4를 넣는다. 장치를 교체했다면 현재 `by-id`를 확인한다.

```bash
source /opt/ros/humble/setup.bash &&
source "$HOME/yll_ros_ws/install/setup.bash" &&
export ROS_DOMAIN_ID=35 ROS_LOCALHOST_ONLY=1 &&
lidar_paths=(/dev/serial/by-id/usb-Silicon_Labs_CP2102N_USB_to_UART_Bridge_Controller_*-if00-port0) &&
if [[ ${#lidar_paths[@]} -eq 1 && -c "${lidar_paths[0]}" ]]; then
  LIDAR="${lidar_paths[0]}"
else
  printf '%s\n' 'C1 장치를 하나만 연결하고 /dev/serial/by-id를 확인하세요.' >&2
  false
fi &&
CAMERA=/dev/v4l/by-id/usb-Innomaker_Innomaker-U20CAM-1080p-S1_SN0001-video-index0 &&
"$HOME/yll-edge-venv/bin/python" "$HOME/yll/tools/pi/run_sensors.py" "$LIDAR" "$CAMERA" \
  --image-size 640 480 \
  --dashboard-bind 192.168.43.180 --allow-client 192.168.43.176 \
  --weights "$HOME/yll-models/scene_v2_train50k01/detect/detect_best_320_ncnn_model" \
  --semantic-weights "$HOME/yll-models/scene_v2_train50k01/semantic/semantic_best_320_ncnn_model"
```

`시작 확인`이 출력되면 허용된 PC에서 [Pi 대시보드](http://192.168.43.180:8765/)를 연다. 시작 상태는 **카메라 ON · LiDAR ON · AI OFF**다. 전경 실행기는 `Ctrl+C`로 종료한다. 백그라운드 실행기는 `ps -eo pid,args | grep '[r]un_sensors.py'`에서 해당 명령과 PID를 확인한 뒤 그 PID에 `SIGINT`를 보낸다. 센서와 웹 로그는 `~/yll-sensor-logs/run-*/`에 기록된다.

| 선택 기능 | 실행 인자 |
| --- | --- |
| Pi 미리보기 생성 속도·폭 | `--preview-hz` 기본 15, `--preview-width` 기본 480. `--camera-hz`는 YOLO·자세 분석 처리율 상한이다. |
| 카메라 내부 보정 | `--camera-info <camera.yaml>` |
| 마커 기반 자세 | 내부 보정 인자에 `--pose-map <markers.yaml>` 추가 |
| 무가중치 기준선 | [센서 구동 중 무가중치 대시보드 실행](../archive/docs/27_PI_FIELD_PROCEDURES.md#51-무가중치-웹-대시보드-확인) |
| 경량 판단 점수 | YOLO 실행 인자에 `--decision-model <판단 모델 JSON>`, `--calibration <검증된 리그 보정 기록>`, `--clock-offset-ns <실측한 카메라−LiDAR 시간차>`를 추가한다. |

### AI 전환 확인

1. 카메라와 LiDAR를 켜 둔 채 **AI ON**을 누른다. **객체 검출 · 의미 분할** 영역에서 같은 카메라 프레임의 박스와 색상 마스크를 확인한다. 벽은 주황색, 바닥은 청록색, 도로는 보라색, 보도는 녹색이다.
2. **AI OFF**를 누른다. 분석 영역이 닫히고 카메라 영상과 LiDAR 레이더가 계속 갱신된다.
3. 다시 **AI ON**을 눌러 분석 영역과 두 모델의 추론이 재개되는지 확인한다.

2026-12-14 한국시간에 Pi 4B, U20CAM, RPLIDAR C1, 320px FP32 NCNN 두 모델로 시험했다. AI ON에서 같은 분석 프레임에 객체 박스 1개와 벽 마스크가 함께 표시됐다. AI OFF 후 진행 중이던 추론이 끝난 시점부터 6초간 아래 항목을 계측했다. PC의 Brave에서도 분석 영역이 닫힌 동안 카메라 영상과 LiDAR 관측이 갱신됐다. AI를 다시 켜자 두 모델이 추론을 재개했다. [Pi 계측 요약](../results/summaries/bench/pi_20261214_scene_v2_dual.json)

| AI OFF 6초 구간 | 관측 |
| --- | ---: |
| 검출 모델의 새 `predict()` 호출 | 0회 |
| 의미 분할 모델의 새 `predict()` 호출 | 0회 |
| 카메라 영상 갱신 | 25회 |
| LiDAR 관측 시각 갱신 | 12회 |

이 시험의 집계값은 AI 전환 검증에 사용한다. 장시간 영상 표시 속도와 모델별 추론 지연은 별도 실험에서 측정한다. [영상 속도 확인](06_PERFORMANCE_DEPLOYMENT.md#현장-웹-영상-속도-확인)

### Windows에서 20초 OFF/ON 자동 계측

Pi 대시보드가 실행된 상태에서 같은 네트워크에 연결된 Windows PC의 저장소 루트에서 실행한다. Python 3.10 이상, Node.js 22 이상, Windows OpenSSH 및 Brave·Chrome·Edge 중 하나가 필요하다. Pi의 사설 IPv4 주소를 입력한다. Pi SSH 계정이 `yll`과 다르면 `--ssh-user`로 지정한다. 아래 명령은 Windows 터미널에서 Pi SSH 인증을 한 번 받는다. 비대화식 SSH 인증이 되어 있으면 `--interactive-ssh`를 생략한다.

```powershell
$PiAddress = Read-Host "Pi 사설 IPv4 주소"
python -X utf8 tools/pi/measure_live.py --pi-ip $PiAddress --interactive-ssh --retry-40
```

계측 브라우저를 전경에 두고 같은 장면을 유지한다. 스크립트가 AI OFF와 ON에서 각각 5초 준비 후 20초씩 측정하고 처음 AI 상태를 복원한다. 원본 카메라 FPS, Pi JPEG FPS, 브라우저에 실제 표시된 FPS, YOLO 분석 결과 FPS를 `results/bench/pi_live_*/summary.json`에 저장한다. `--retry-40`을 사용하면 어느 구간에서든 Pi JPEG 또는 브라우저 표시가 평균 10 FPS에 미달할 때 같은 SSH 연결에서 양쪽을 각각 40초 재측정한다. 처음부터 40초 시험을 실행하는 옵션은 `--duration 40`이다. 대시보드 표본과 Pi ROS 2 원본 수신 로그도 같은 폴더에 남긴다. YOLO 분석 FPS의 OFF 값은 AI 비활성 상태를 확인한 결과다.

### 약 3 m 장면의 20초 실측

2026-12-14 05:27 KST에 Pi 4B, U20CAM, RPLIDAR C1과 320px FP32 NCNN 검출·분할 모델을 사용했다. 캡처와 같은 약 3 m 실내 장면을 유지하고 카메라·LiDAR를 켜 둔 채 Windows Chrome의 전경 탭에서 OFF와 ON 순으로 각각 5초 준비 후 20초간 계측했다. 측정 뒤 처음 AI 상태인 ON을 복원했다. [20초 실측 기록](../results/summaries/bench/pi_20261214_dashboard_20s.json)

| AI 상태 | 카메라 표시 FPS | YOLO 추론 FPS | 대시보드 LiDAR 갱신률 |
| --- | ---: | ---: | ---: |
| OFF | 9.25 (185프레임) | 0.00 (0프레임) | 1.85 Hz (37회) |
| ON | 9.50 (190프레임) | 1.85 (37프레임) | 1.80 Hz (36회) |

카메라 표시 FPS는 브라우저가 교체한 디코딩 완료 영상 수를, YOLO 추론 FPS는 대시보드 분석 프레임 순번의 증가량을 20초로 나눈다. LiDAR는 대시보드 응답의 `scan_first_ray_ns` 값이 갱신된 횟수를 20초로 나눈다. 원본 ROS `/scan`의 수신률은 별도 시험에서 센다. 공개 집계에는 원본 계측 로그의 SHA-256을 기록했다.

### 카메라 캡처와 센서 시각

1. 카메라 패널에 영상이 표시되면 **캡처**를 누른다. 현재 영상, 수신 상태, 표시 FPS와 분석 상태를 담은 `yll-camera-*.png`가 버튼을 누른 기기의 브라우저 다운로드에 저장된다.
2. AI ON에서는 분석 창이 표시된 상태에서 캡처한다. 약 3 m 거리의 실내 장면에서 의자 4개·테이블 1개의 검출 박스와 신뢰도, 벽·바닥 마스크와 범례가 저장됐다. 표시 9.6 FPS, 추론 1.3 FPS였다. [AI ON 캡처](../results/summaries/bench/pi_20261214_dashboard/ai-on.png)
3. AI OFF에서는 분석 창이 닫힌 상태에서 캡처한다. 같은 장면의 원본 영상, `수신 중`, 표시 10.5 FPS가 저장됐다. LiDAR 갱신과 새 추론 호출 수는 위 전환 시험에서 확인한다. [AI OFF 캡처](../results/summaries/bench/pi_20261214_dashboard/ai-off.png)

센서 정보의 카메라 취득 시각과 LiDAR 첫·마지막 광선 시각은 화면의 첫 관측이 속한 분의 시작을 공통 기준으로 `42s 123ms`처럼 표시한다. 이 기준부터 지난 초는 60초를 넘어도 이어서 표시된다. API와 기록에는 원본 나노초 시각을 보존한다.

**자세 입력 대기**가 계속되면 현재 카메라 해상도와 초점에서 얻은 내부 보정 YAML과 위치를 실측한 ArUco 마커 지도를 확인한다. 두 파일을 `--camera-info`와 `--pose-map`에 지정하고 등록한 마커를 카메라 시야에 둔다. 진북 방위에는 진북에 정렬한 마커 지도가 필요하다. [카메라 자세 보정 절차](../archive/docs/27_PI_FIELD_PROCEDURES.md#8-카메라-자세와-동서남북-구현)

### 같은 프레임에서 두 검출기 비교

기존 Epoch 100 검출기와 새 16종 검출기를 각각 320px NCNN으로 실행한다. Windows에서 [현재 Pi 주소](#windows-powershell에서-복사)를 `$PiSsh`에 지정하고 저장소 루트에서 아래 명령을 실행한다. `bus.jpg`는 동작 확인에 사용한 공개 예제다. 현장 사진으로 비교할 때는 Pi에 이미 보관한 파일의 경로를 `IMAGE`에 지정한다. [검증된 NCNN 인계](11_COLAB_HANDOFF.md#현장-인식-추가학습-결과)

```powershell
$ExportRoot = '.\weights\scene_v2_train50k01'
ssh $PiSsh 'mkdir -p ~/yll/tools ~/yll-models/scene_v2_train50k01 ~/yll-test'
scp -r "$ExportRoot\detect" "$ExportRoot\semantic" "${PiSsh}:yll-models/scene_v2_train50k01/"
scp .\tools\bench_yolo.py "${PiSsh}:yll/tools/"
scp .\data\bench\bus.jpg "${PiSsh}:yll-test/"
ssh $PiSsh
```

Pi SSH에서 같은 이미지·입력 크기·신뢰도 기준으로 순차 실행한다. 두 로그에 검출 박스와 지연 시간이 기록된다.

```bash
PY="$HOME/yll-edge-venv/bin/python"
IMAGE="$HOME/yll-test/bus.jpg"
BASE="$HOME/yll-models/yll_140k_epoch100/last_320_ncnn_model"
NEW="$HOME/yll-models/scene_v2_train50k01/detect/detect_best_320_ncnn_model"
OUT=$(mktemp -d "$HOME/yll-test/scene-v2-ab.XXXXXX")
COMMON=(--imgsz 320 --image "$IMAGE" --conf 0.25 --warmup 5 --runs 20)
sha256sum "$IMAGE" > "$OUT/input.sha256" &&
"$PY" "$HOME/yll/tools/bench_yolo.py" --model "$BASE" "${COMMON[@]}" --out "$OUT/baseline.json" &&
"$PY" "$HOME/yll/tools/bench_yolo.py" --model "$NEW" "${COMMON[@]}" --out "$OUT/detect.json" &&
printf '%s\n' "$OUT"
```

`person`은 기존 ID 1, 새 ID 0이므로 각 모델의 `metadata.yaml`을 참조해 클래스 이름으로 비교한다. 새 모델에는 범용 `obstacle` 클래스가 없어 기존 장애물 박스는 장면의 같은 물체 위치에서 비교한다. 보고할 때 멀리 있는 사람, 낮은 장애물, 새 모델의 16종에 없는 물체도 따로 기록한다. 지연은 두 JSON의 `ms.wall`을 사용하고, 정밀도와 재현율은 정답을 표시한 공통 시험 장면에서 계산한다.

## ROS 2에서 작동하는 방식

| 구성 | 역할 |
| --- | --- |
| C1 드라이버 | `/scan`에 `sensor_msgs/msg/LaserScan` 발행 |
| USB 카메라 드라이버 | `/camera/image_raw`에 `sensor_msgs/msg/Image`, `/camera/camera_info`에 `sensor_msgs/msg/CameraInfo` 발행 |
| [올인원 실행기](../tools/pi/run_sensors.py) | 센서와 웹을 시작하고 [수신 확인 도구](../tools/pi/check_sensor_topics.py)로 두 원본 헤더가 갱신되는지 확인 |
| [라이브 어댑터](../src/yll/dashboard/live_ros.py)와 [웹 서버](../src/yll/dashboard/server.py) | Pi의 같은 ROS 도메인에서 스캔·영상을 구독한다. 최신 카메라 JPEG와 15° 구간별 LiDAR 요약을 독립적으로 갱신한다. 분석 화면에는 마스크를 합성한 JPEG와 같은 취득 프레임의 검출 박스를 표시한다. |

브라우저의 스위치는 비교에 사용할 입력과 AI 처리를 조절한다. ROS 원본 토픽과 취득 시각을 보존한다. LiDAR를 비교에서 꺼도 별도 실측 근접 경고를 표시한다. 각도별 거리 색상과 레이더 배율은 표시 설정이다. [화면 조작](../archive/docs/27_PI_FIELD_PROCEDURES.md#53-센서ai-비교와-레이더-표시-설정)

## 로컬 경량 판단 모델

YOLO26n은 영상에서 장애물 후보의 클래스·박스·신뢰도를 얻는다. 경량 판단 모델은 **표준 라이브러리 로지스틱 회귀**(`logistic_regression_stdlib` v1)다. 독립 정답의 위험 후보 여부를 학습하고, 유효한 보정과 시간 짝짓기를 거친 후보에 위험 비교 점수를 붙인다.

- 입력은 검출 클래스·신뢰도, 정규화된 박스 위치·크기, 박스 안에 투영된 LiDAR 반사의 개수·최단 거리·중앙값·거리 폭, 센서 시각 차다.
- 모델 JSON은 특징 순서, 학습 평균·스케일, 가중치·편향, 검증 분할에서 선택한 기준값과 가중치 해시를 담는다. 결측값은 학습 평균으로 채우고 관측 여부 마스크를 붙인다. 모델은 입력의 가중합을 시그모이드 점수로 변환한다.
- 점수는 보정되지 않은 연구용 비교값이다. 영상 단독 후보의 거리는 미확정으로 두고, 배경 반사 대응이 불확실하면 모호 상태를 표시한다. 실측 근접 경고는 독립 판단 경로에서 유지한다.
- 실제 센서 대응에 대한 경량 판단 점수 검증은 외부·시간 보정과 현장 기준선 확인 뒤 진행한다.

[경량 모델 구현](../src/yll/dashboard/decision_model.py) · [특징 추출](../src/yll/feature_extractor.py) · [학습 코드](../src/yll/training.py)
