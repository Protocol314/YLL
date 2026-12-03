# 25. 라즈베리파이 4 주말 실습

목표는 Pi 4에서 C1 라이다와 USB 카메라를 동시에 구동하고, 보정에 필요한 실측 자료와 첫 3개 장면의 rosbag을 확보하는 것이다. Ubuntu Server 22.04.5 arm64, ROS 2 Humble, 단일 Pi 시계를 기준으로 설명한다. 이미 동작하는 Pi 환경이 있으면 버전만 확인하고 3절로 간다. 이 문서의 현장 작업은 실제 Pi에서 확인해야 한다.

## 1. Raspberry Pi Imager와 SSH

1. Imager에서 장치를 `Raspberry Pi 4`로 선택한다. 운영체제에서 `Ubuntu Server 22.04.x LTS (64-bit)`를 선택한다. 목록에 없으면 Canonical의 22.04.5 이미지 페이지에 있는 **Raspberry Pi Generic (64-bit ARM) preinstalled server image**를 내려받고 `사용자 지정 이미지`로 연다. SD 카드의 기존 내용이 기록 과정에서 지워지므로 백업한 카드인지 먼저 확인한다. [Ubuntu Pi 설치 안내](https://ubuntu.com/tutorials/how-to-install-ubuntu-on-your-raspberry-pi), [Canonical 22.04.5 Pi 이미지](https://cdimage.ubuntu.com/releases/22.04.5/release/)
2. 사용자 설정을 적용할 수 있으면 호스트명 `yll-pi`, 사용자명, SSH 공개 키, 필요한 경우 Wi-Fi를 설정한다. 가능하면 첫 부팅은 유선 LAN으로 진행한다. 설정 화면이 적용되지 않는 이미지라면 HDMI·키보드로 첫 로그인을 마치고 `sudo systemctl enable --now ssh`로 서비스 상태를 확인한다. `Unit ssh.service could not be found`가 뜨면 인터넷이 연결된 상태에서 `sudo apt update`와 `sudo apt install openssh-server`를 실행하고 다시 활성화한다.
3. 공유기 연결 장치 목록이나 Pi 콘솔의 `hostname -I`에서 LAN IP를 찾는다. Windows PowerShell에서 아래의 사용자명과 IP를 실제 값으로 바꿔 접속한다. 이후 명령은 Pi의 Bash에서 실행한다.

```powershell
ssh yll@192.168.1.42
```

```bash
. /etc/os-release
printf '%s %s\n' "$PRETTY_NAME" "$VERSION_CODENAME"
dpkg --print-architecture
hostname -I
df -h "$HOME"
```

**정상 확인** Ubuntu 22.04 계열과 `jammy`, `arm64`, LAN IP가 표시된다. `aarch64`는 `uname -m`의 같은 아키텍처 표기다.

## 2. ROS 2 Humble 설치

`source /opt/ros/humble/setup.bash`가 기존 설치에서 동작하면 저장소 등록은 건너뛴다. 신규 Ubuntu 22.04 설치에서는 ROS 설치 전에 Ubuntu 패키지를 먼저 갱신한다. [Humble Ubuntu 설치 문서](https://docs.ros.org/en/humble/Installation/Ubuntu-Install-Debs.html), [Humble apt 저장소 설정 원문](https://github.com/ros2/ros2_documentation/blob/humble/source/Installation/_Apt-Repositories.rst)

```bash
sudo apt update
sudo apt upgrade
sudo apt install curl ca-certificates locales software-properties-common
sudo locale-gen en_US.UTF-8
export LANG=en_US.UTF-8
sudo add-apt-repository universe
```

```bash
ros_apt_version="$(curl -fsSL -o /dev/null -w '%{url_effective}' \
  https://github.com/ros-infrastructure/ros-apt-source/releases/latest | awk -F/ '{print $NF}')"
ros_apt_deb="$(mktemp --suffix=.deb)"
curl -fLsS -o "$ros_apt_deb" \
  "https://github.com/ros-infrastructure/ros-apt-source/releases/download/${ros_apt_version}/ros2-apt-source_${ros_apt_version}.jammy_all.deb" &&
  sudo dpkg -i "$ros_apt_deb"
sudo apt update
sudo apt install ros-humble-ros-base ros-humble-rosbag2 ros-humble-v4l2-camera \
  ros-humble-camera-calibration ros-humble-image-view ros-dev-tools v4l-utils git \
  python3-opencv python3-yaml
source /opt/ros/humble/setup.bash
printenv ROS_DISTRO
ros2 pkg executables v4l2_camera
ros2 pkg executables camera_calibration
ros2 bag --help
```

**정상 확인** `humble`, `v4l2_camera_node`, `cameracalibrator`, `ros2 bag`의 `record`, `info`, `play`가 표시된다. 버전을 기록할 때는 `dpkg-query -W ros-humble-ros-base ros-humble-v4l2-camera ros-humble-rosbag2`를 사용한다.

## 3. 고정과 장치 번호 확인

- 실내에서는 모빌리티 구동부 전원을 끄고, 책상 위의 한 장짜리 단단한 판에 두 센서를 고정한다. 기존 MDF·아크릴 판이나 튼튼한 선반 조각을 사용한다. 양쪽 장착 홀과 카메라 브래킷을 활용하고, 들고 움직일 때 센서가 비틀리지 않는지 확인한다.
- C1은 회전부와 360° 스캔 높이를 가리지 않는다. 카메라는 판의 전방을 향하게 고정한다. 전방 표시를 판에 긋고 라이다 스캔 높이, 카메라 렌즈 중심 높이, 앞뒤·좌우·상하 오프셋을 줄자로 재 기록한다. 케이블은 판에 묶어 USB 단자를 당기지 않게 한다. Pi는 통풍을 확보하고 판과 보드 사이를 띄운다. [YLL 장착·보정 규칙](04_CALIBRATION_GEOMETRY.md), [C1 제조사 자료](https://www.slamtec.com/en/C1)
- 체커보드 출력물은 휘지 않는 판에 붙인다. 안쪽 교차점 수와 **인쇄된 한 칸의 실제 길이**를 잰다. 예를 들어 안쪽 8×6, 한 칸 25 mm면 `8 6 0.025`다. 카메라 자동초점을 끌 수 있으면 초점을 고정해 이후에도 같은 설정을 유지한다.

```bash
lsusb
ls -l /dev/serial/by-id/ /dev/v4l/by-id/ /dev/ttyUSB* /dev/ttyACM* /dev/video* 2>/dev/null
v4l2-ctl --list-devices
id -nG
```

`/dev/serial/by-id` 또는 `/dev/ttyUSB*` 후보를 보면서 C1 USB만 뺐다가 꽂아 일치하는 엔트리를 확인한다. 카메라의 `/dev/video*`가 여러 개면 `v4l2-ctl -d <후보> --list-formats-ext`에서 영상 캡처 포맷이 나오는 엔트리를 쓴다. `/dev/.../by-id`가 있으면 재부팅 후에도 그 식별 경로를 우선 사용한다. 현재 사용자에 `dialout` 또는 `video`가 없다면 아래 명령 뒤 SSH에서 나갔다 다시 접속한다.

```bash
sudo usermod -aG dialout,video "$USER"
```

## 4. C1과 카메라 동시 실행

SSH 창 A·B·C를 열고 **각 창에서** 아래를 실행한다. ROS는 Pi 내부에서 통신한다. PC나 휴대폰에는 웹 브라우저만 필요하다.

```bash
source /opt/ros/humble/setup.bash
export ROS_DOMAIN_ID=35
export ROS_LOCALHOST_ONLY=1
```

### A. C1 드라이버

이미 빌드한 `sllidar_ros2`가 있으면 그 워크스페이스의 `install/setup.bash`를 읽는다. 처음이라면 별도 워크스페이스에서 한 번 빌드한다. [SLAMTEC 드라이버](https://github.com/Slamtec/sllidar_ros2), [C1 launch 원문](https://github.com/Slamtec/sllidar_ros2/blob/main/launch/sllidar_c1_launch.py)

```bash
mkdir -p "$HOME/yll_ros_ws/src"
cd "$HOME/yll_ros_ws"
git clone https://github.com/Slamtec/sllidar_ros2.git src/sllidar_ros2
git -C src/sllidar_ros2 rev-parse HEAD
colcon build --symlink-install --packages-select sllidar_ros2
```

아래 `LIDAR`를 3절에서 찾은 장치로 바꾼다. C1 launch 기본값은 직렬 통신 460800 baud, `Standard`, 프레임 `laser`다.

```bash
SLLIDAR_WS="$HOME/yll_ros_ws"
source "$SLLIDAR_WS/install/setup.bash"
LIDAR=/dev/ttyUSB0
ros2 launch sllidar_ros2 sllidar_c1_launch.py serial_port:="$LIDAR"
```

### B. USB 카메라

아래 `CAM`을 실제 장치로 바꾼다. 카메라를 열기 전에 `YUYV`에서 640×480과 30 FPS의 조합이 있는지 확인한다. 지원하면 V4L2에 30 FPS를 요청한다. 없으면 목록에 있는 **YUYV** 해상도·FPS를 사용하고 아래 `image_size`도 맞춘다. 드라이버를 열 때 장치가 FPS를 변경할 수 있으므로 최종 속도는 C 창에서 측정한다. [Humble 카메라 소스](https://gitlab.com/boldhearts/ros2_v4l2_camera/-/tree/humble)

```bash
CAM=/dev/video0
v4l2-ctl -d "$CAM" --list-formats-ext
v4l2-ctl -d "$CAM" --set-fmt-video=width=640,height=480,pixelformat=YUYV --set-parm=30 --get-parm
ros2 run v4l2_camera v4l2_camera_node --ros-args -r __ns:=/camera \
  -p video_device:="$CAM" -p pixel_format:=YUYV -p output_encoding:=rgb8 \
  -p image_size:='[640, 480]' -p camera_frame_id:=camera_optical_frame
```

### C. 토픽과 부하 확인

```bash
ros2 topic list -t
ros2 topic info -v /scan
ros2 topic info -v /camera/image_raw
timeout 10s ros2 topic echo /scan --once --field header
timeout 10s ros2 topic echo /scan --once --field time_increment
timeout 10s ros2 topic echo /camera/image_raw --once --field header
timeout 10s ros2 topic echo /camera/camera_info --once
timeout 12s ros2 topic hz /scan
timeout 12s ros2 topic hz /camera/image_raw
df -h "$HOME"
```

**정상 확인** `/scan` 타입은 `sensor_msgs/msg/LaserScan`, 프레임은 `laser`다. `/camera/image_raw`와 `/camera/camera_info`의 프레임은 `camera_optical_frame`이다. 두 `hz` 명령에 평균값이 반복 표시되어야 한다. 기대값은 C1 약 10 Hz, 카메라는 요청한 모드에서 최대 약 30 fps다. `topic hz` 수치는 CLI가 수신한 속도여서 Pi 부하와 QoS의 영향을 받는다. `timeout` 명령은 측정 시간이 지나면 종료한다. 보정 전 `CameraInfo.k`가 0인 상태는 영상 구동 확인과 구별한다.

5절의 소스 복사 후 두 센서를 켠 상태로 YLL 루트에서 `bash tools/pi/inspect_ros_env.sh`를 실행하면 ROS 환경 기록이 `data/env_logs/`에 저장된다. 사용한 기존 워크스페이스 경로와 launch, 확인 가능한 LiDAR 펌웨어와 카메라 렌즈·화각도 함께 기록한다. 장치·장착 치수는 `configs/hardware.yaml`에, 발행 토픽과 QoS는 `configs/ros.yaml`에 기록하고 미확인 값은 `null`로 둔다.

| 증상 | 확인 |
| --- | --- |
| C1 포트 오류 | 장치 재연결 후 후보 경로 및 `id -nG` 확인. 기존 드라이버와 새 드라이버는 하나만 실행 |
| `Device or resource busy` | 카메라 장치를 직접 여는 프로그램을 닫고 카메라 드라이버 하나만 실행 |
| 토픽은 있지만 수신 없음 | 각 SSH 창의 도메인·localhost 설정과 `ros2 topic info -v`의 publisher 및 QoS 확인. Publisher가 `BEST_EFFORT`면 `echo`에 `--qos-reliability best_effort` 사용 |
| USB가 동시 연결에서 재인식됨 | `sudo journalctl -k --since '5 minutes ago'`로 USB reset·전원 메시지를 확인. 전원, 포트, 연결 상태부터 점검 |
| 영상 누락 또는 기록 과부하 | 먼저 웹·추론을 끄고 비교. 카메라 해상도를 바꿨다면 그 해상도로 내부 보정 다시 수행 |

## 5. PC와 휴대폰에서 라이브 화면

YLL 저장소 사본이 Pi의 `~/yll`에 있다고 가정한다. 처음 옮길 때는 Windows의 프로젝트 폴더를 연 PowerShell에서 아래처럼 소스와 설정을 복사한다. Pi에 같은 이름의 기존 작업 폴더가 있다면 새 폴더 이름을 사용하고 이후 `cd` 경로도 바꾼다.

```powershell
$PiSsh = 'yll@192.168.1.42'
ssh $PiSsh 'mkdir -p ~/yll'
scp -r .\src .\tools .\configs .\pyproject.toml .\README.md "${PiSsh}:yll/"
```

PC·휴대폰 브라우저는 Pi SSH와 같은 LAN에서 Pi의 주소로 연결한다. `PC_IP`, `PHONE_IP`에는 각 기기의 실제 LAN IPv4 주소를 넣는다. Pi SSH 창에서 아래 명령을 실행한다.

```bash
cd "$HOME/yll"
source /opt/ros/humble/setup.bash
export ROS_DOMAIN_ID=35 ROS_LOCALHOST_ONLY=1
export PYTHONPATH="$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
PI_IP=192.168.1.42
PC_IP=192.168.1.10
PHONE_IP=192.168.1.20
python3 -m yll.dashboard.server --live --bind "$PI_IP" \
  --allow-client "$PC_IP" --allow-client "$PHONE_IP"
```

브라우저에서 `http://<PI_IP>:8765/`를 연다. C1, 카메라의 입력 상태가 각각 갱신되는지 확인한다. 기본 대시보드는 약 0.5초간 받은 LiDAR 스캔에서 각 방위의 유효한 최단 거리를 요약한다. 카메라 미리보기의 목표 상한은 2 fps다. Pi의 추론 결과는 박스 좌표·클래스·신뢰도 등의 수치 데이터로 전달한다. 웹에서 보이는 저속 JPEG 미리보기는 별도이며 `--no-preview`로 끌 수 있다. 원본 ROS 입력과 7절 녹화 주기는 독립적으로 유지한다. 외부·시간 보정 검증이 끝날 때까지 스캔과 탐지를 각각 관찰한다.

**정상 확인** Pi에서 `ss -ltn 'sport = :8765'`를 실행하면 지정한 LAN IP와 포트에 리스닝한다. Windows의 `Test-NetConnection 192.168.1.42 -Port 8765`에서 `TcpTestSucceeded`가 `True`여야 한다. 연결되었는데 화면을 못 열면 서버에 등록한 허용 IP와 실제 접속 기기의 IP를 비교한다. 휴대폰은 Pi와 통신이 가능한 같은 Wi-Fi를 사용한다. 게스트 Wi-Fi의 기기 간 연결 차단 여부도 확인한다. HTTP 전송은 암호화되지 않으므로 허용 IP를 본인 기기로 제한하고, 사설 LAN에서 공유기 포트포워딩 없이 사용한다.

### YOLO 박스 표시

센서 화면을 먼저 확인한 뒤 대시보드 프로세스를 `Ctrl+C`로 끝낸다. 저장소에 있는 320px NCNN 내보내기 결과를 사용할 경우 Windows PowerShell에서 아래 세 파일을 복사한다. 별도 학습 결과를 쓸 경우 직접 내보낸 `*_ncnn_model` 디렉터리 또는 신뢰할 수 있는 자신의 `.pt`를 쓴다.

```powershell
$PiSsh = 'yll@192.168.1.42'
$Model = '.\weights\colab_yolo26n\edge\export_recovery_20261126T154412Z_833db5dd\best_320_ncnn_model'
ssh $PiSsh 'mkdir -p ~/yll-models/best_320_ncnn_model'
scp "$Model\model.ncnn.param" "$Model\model.ncnn.bin" "$Model\metadata.yaml" "${PiSsh}:yll-models/best_320_ncnn_model/"
```

Pi에서 아래 명령으로 추론 환경을 한 번 만든다. 이미 설치한 `yll-edge-venv`가 있으면 재사용하고, 동작 확인 명령부터 실행한다. 이 환경에 ROS 패키지를 pip로 따로 설치하는 대신 Humble을 먼저 `source`한다.

```bash
cd "$HOME/yll"
sudo apt install python3-venv
bash tools/pi/setup_edge_env.sh "$HOME/yll-edge-venv"
source /opt/ros/humble/setup.bash
export ROS_DOMAIN_ID=35 ROS_LOCALHOST_ONLY=1
export PYTHONPATH="$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
"$HOME/yll-edge-venv/bin/python" -c 'import rclpy, cv2, ultralytics, ncnn; print("ROS and YOLO imports OK")'
```

같은 SSH 창에서 `PI_IP`, `PC_IP`, `PHONE_IP`를 실제 값으로 설정한 뒤 실행한다.

```bash
"$HOME/yll-edge-venv/bin/python" -m yll.dashboard.server --live --bind "$PI_IP" \
  --allow-client "$PC_IP" --allow-client "$PHONE_IP" \
  --weights "$HOME/yll-models/best_320_ncnn_model" --imgsz 320
```

**정상 확인** 모델이 학습한 종류의 물체를 비췄을 때 박스가 원본 프레임의 물체 위에 맞고 클래스·신뢰도가 갱신된다. 박스가 안 뜨면 센서·모델 상태와 콘솔의 추론 오류를 확인한다. 학습 클래스 바깥 물체나 빈 영상에서 결과가 비어 있을 수 있다. 첫 구동에서 실제 추론 속도와 미리보기 갱신 빈도를 따로 확인한다.

## 6. 캘리브레이션

### 6.1 내부 보정과 독립 사진 확인

Pi의 그래픽 화면과 PC의 ROS 설치 없이 사진을 모을 수 있다. 카메라 창 B를 유지하고, ROS 설정을 같은 값으로 읽은 SSH 창 D에서 아래를 실행한다. `rig-v1`은 리그 버전이다. 같은 이름으로 다시 촬영하기 전에 새 디렉터리를 지정해 이전 사진과 섞이지 않게 한다. [Humble 이미지 저장 노드](https://github.com/ros-perception/image_pipeline/blob/humble/image_view/src/image_saver_node.cpp), [Humble 체커보드 보정기](https://github.com/ros-perception/image_pipeline/blob/humble/camera_calibration/src/camera_calibration/calibrator.py)

```bash
umask 077
mkdir -p "$HOME/yll-calibration"
mkdir "$HOME/yll-calibration/rig-v1" &&
  cd "$HOME/yll-calibration/rig-v1" &&
  ros2 run image_view image_saver --ros-args -r image:=/camera/image_raw \
    -p save_all_image:=false -p filename_format:='left-%04i.png'
```

창 C에서 아래 서비스를 호출할 때마다 현재 체커보드 배치를 한 장 저장한다. 체커보드를 멈춘 뒤 호출하고 D 창의 `Saved image`를 보고 보드를 옮긴다. 프레임 중앙·모서리, 여러 거리, 좌우·상하 기울기를 포함해 서로 다른 포즈로 약 20장을 준비한다. 이 중 별도의 자세 4장을 독립 확인용으로 미리 지정한다. 아래에서는 마지막 4장을 사용하므로 그 4장은 의도적으로 다른 자세에서 촬영한다.

```bash
ros2 service call /save std_srvs/srv/Empty '{}'
```

D 창의 `image_saver`를 `Ctrl+C`로 끝낸다. `8 6 0.025`를 인쇄물에서 실제로 잰 안쪽 교차점 수와 한 칸의 길이(m)로 바꾼다. 아래 명령은 YAML과 검증 로그를 만든다. 4장의 직선성 오차는 왜곡 보정 뒤 보드의 같은 행에 있는 교차점이 직선에 얼마나 가까운지 보여 준다. 체커보드 미검출이나 큰 오차가 있는 자세는 사진과 함께 확인한다.

```bash
cd "$HOME/yll-calibration/rig-v1"
python3 -u - 8 6 0.025 > intrinsics.log <<'PY'
from glob import glob
from pathlib import Path
import sys

import cv2
from camera_calibration.calibrator import ChessboardInfo, MonoCalibrator

cols, rows, pitch_m = int(sys.argv[1]), int(sys.argv[2]), float(sys.argv[3])
photos = sorted(glob('left-*.png'))
if len(photos) < 16:
    raise SystemExit('서로 다른 체커보드 사진을 16장 이상 저장하세요.')
images = [cv2.imread(path, cv2.IMREAD_GRAYSCALE) for path in photos]
if any(image is None for image in images) or len({image.shape for image in images}) != 1:
    raise SystemExit('사진을 읽을 수 없거나 해상도가 서로 다릅니다.')
calibrator = MonoCalibrator([ChessboardInfo('chessboard', cols, rows, pitch_m)], name='yll_camera')
corners = calibrator.collect_corners(images[:-4])
print('fit images with chessboard corners:', len(corners), '/', len(images) - 4)
if len(corners) < 12:
    raise SystemExit('체커보드 교차점이 검출된 적합 사진을 12장 이상 확보하세요.')
calibrator.cal_fromcorners(corners)
for photo, image in zip(photos[-4:], images[-4:]):
    print(photo, 'held-out linearity error px:', calibrator.linear_error_from_image(image))
with Path('camera.yaml').open('x', encoding='utf-8') as output:
    output.write(calibrator.yaml())
PY
cat intrinsics.log
```

창 B의 카메라를 `Ctrl+C`로 종료하고, 4절과 동일한 장치·해상도로 시작하면서 명령 끝에 `-p camera_info_url:="file://$HOME/yll-calibration/rig-v1/camera.yaml"`을 붙인다. 창 C에서 `ros2 topic echo /camera/camera_info --once`를 실행한다. `width`, `height`가 원본 영상과 같고 `k`에 0보다 큰 초점거리 값이 있어야 한다. 보정 YAML 해시를 `sha256sum "$HOME/yll-calibration/rig-v1/camera.yaml"`로 기록한다.

### 6.2 외부 보정과 홀드아웃 검증

센서는 고정한 채 표적만 바꾼다. C1 스캔 평면을 가로지르는 좁고 평평한 수직 표적을 준비하고, 반사되는 앞면의 스캔 높이에 영상에서 찾을 표시를 붙인다. 폭과 높이를 잰다. 정면과 좌우, 가까운 곳과 먼 곳에서 표적이 배경과 분리되는 위치를 선택한다. 라이다에 대응하는 실제 표면 점을 영상 원본에서 표시해야 한다. 표적 평균 거리와 임의의 YOLO 박스 중심을 짝짓는 방식은 피한다.

포즈마다 표적을 멈추고 6.1의 `image_saver`를 **별도 디렉터리**에서 시작한다. 한 장 저장한 직후 창 C에서 전체 스캔도 저장한다. 파일 이름을 증가시켜 포즈와 사진을 일대일로 기록한다. 실제 각도, 레이저 높이, 설치 거리도 메모해 둔다.

```bash
cd "$HOME/yll-calibration/rig-v1"
ros2 service call /save std_srvs/srv/Empty '{}'
timeout 10s ros2 topic echo /scan --once --qos-reliability best_effort > pose-01-scan.yaml
```

스캔 YAML의 `ranges[i]`와 `angle_min + i * angle_increment`에서 `x=r*cos(θ)`, `y=r*sin(θ)`를 구한다. 센서 범위를 벗어난 값과 `.inf`·`.nan`은 제외한다. 배경과 분리된 표적 표면 반사만 골라, 영상의 대응 표식 픽셀 `[u,v]`와 함께 남긴다. 여러 광선에서 표식 위치를 추정했다면 그 방법과 표적 폭도 기록한다. 피치는 실물에 따라 달라질 수 있으므로, 높이가 달라져 스캔 평면과 표식이 맞지 않는 포즈는 제외하고 그 이유를 남긴다.

같은 형식으로 `points.json`의 `fit`에 최소 6점, `held_out`에 최소 3점을 저장한다. 서로 같은 직선에 놓인 점만 사용하면 변환을 검증하기 어렵다. 최소 세 거리·세 방위에 걸치도록 기록하고, 확인용 포즈는 추정용과 분리한다.

```json
{
  "calibration_id": "rig-v1",
  "source_frame": "laser",
  "target_frame": "camera_optical_frame",
  "fit": [{"lidar_xy_m": [1.2, 0.3], "image_uv_px": [331, 251]}],
  "held_out": [{"lidar_xy_m": [1.9, -0.2], "image_uv_px": [371, 224]}]
}
```

위는 구조만 보여 주는 예다. 좌표는 실제 실측으로 교체하고 필요한 개수를 채운다. `T_camera_laser`는 레이저 좌표를 카메라 광학 좌표로 옮기는 변환이다. 출력의 방향과 부호를 실측한 장착 치수와 비교한다.

```bash
cd "$HOME/yll"
export PYTHONPATH="$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
CAL="$HOME/yll-calibration/rig-v1"
python3 tools/pi/fit_extrinsic.py --camera-info "$CAL/camera.yaml" \
  --points "$CAL/points.json" --output "$CAL/extrinsic-candidate.json"
```

**정상 확인** 홀드아웃의 거리별·방위별 픽셀 오차와 양의 깊이를 확인하고 투영이 표적 표면에 놓이는지 확인한다. 계산기가 가능한 변환을 한 개로 확정하기 어려우면 다른 방향과 거리의 표적을 더 수집한다. 허용 오차는 적용할 표적 크기와 허용 오연결을 기준으로 **홀드아웃을 보기 전에** 정하고 로그와 같이 남긴다. 그 기준과 물리 축 확인을 통과했을 때만 `--max-held-out-rms-px`에 사전 정의한 값을 넣어 새 출력 파일을 저장한다. 리그가 이동·분해되거나 카메라 해상도·초점이 변경되면 새 버전으로 검증한다. [YLL 좌표·보정 규칙](04_CALIBRATION_GEOMETRY.md)

### 6.3 시간 확인

같은 Pi에서 원본 헤더를 기록하고 시계 상태를 남긴다. ROS 메시지의 `LaserScan.header.stamp`는 첫 광선 시각을 뜻한다. SLAMTEC 드라이버의 확인한 소스에서는 스캔 수집 함수 호출 전의 Pi 시계를 헤더로 쓰고, 수집 대기 길이로 `time_increment`를 계산한다. SDK가 각도 순으로 재정렬하고 드라이버가 배열을 뒤집을 수 있으므로, `time_increment`가 양수라도 실제 광선 시각과 배열 순서가 정확히 일치하는지는 현장에서 확인한다. Humble `v4l2_camera` 확인 소스에서는 영상 버퍼 수신 직후 Pi 시계를 기록한다. 같은 Pi 시계 사용과 카메라 노출 시각 확인은 서로 다른 검사다. [LaserScan 메시지](https://docs.ros.org/en/humble/p/sensor_msgs/msg/LaserScan.html), [SLAMTEC 구현](https://github.com/Slamtec/sllidar_ros2/blob/main/src/sllidar_node.cpp), [Humble 카메라 타임스탬프 구현](https://gitlab.com/boldhearts/ros2_v4l2_camera/-/blob/humble/src/v4l2_camera.cpp)

```bash
timedatectl status
timeout 10s ros2 topic echo /scan --once --field scan_time
timeout 10s ros2 topic echo /scan --once --field time_increment
timeout 10s ros2 topic echo /camera/image_raw --once --field header
```

초기 확인은 7절의 고정 장면에서 시작한다. 동적 시간 보정은 별도 `TIME_SWEEP_01` bag에 기록한다. 수직 표적을 영상에 표시한 선과 C1에서 선택한 동일 기준선에 걸쳐 좌→우·우→좌로 여러 번 천천히 통과시킨다. 재생에서 동일 통과 이벤트의 영상 헤더와 해당 광선의 추정 시각을 짝지어 `카메라 시각 - LiDAR 시각` 차이의 중앙값과 퍼짐, 반복 횟수를 기록한다. 반대 방향을 분리해서 비교한다. 대시보드 실행 시 `--calibration <rig.json>`으로 보정 버전을 기록할 수 있다. `--clock-offset-ns`는 검증된 외부 보정 외에 실측 오프셋과 광선 시각 순서까지 확인한 뒤에만 적용한다. 첫 세 장면에서는 이 인수를 빼고 각 센서를 개별 상태로 확인한다. [YLL 시간·QoS 규칙](05_ROS2_TIMING_AND_QOS.md)

```bash
cd "$HOME/yll"
umask 077
TOPICS='/scan /camera/image_raw /camera/camera_info' \
  bash tools/pi/record_session.sh TIME_SWEEP_01 "$HOME/yll-recordings" 20
```

녹화 뒤 아래 명령으로 두 토픽의 순번과 원본 헤더를 CSV에 뽑을 수 있다. `bag_received_ns`는 수신 시각을 비교하는 진단값이다. 같은 이벤트를 찾을 때 원본 프레임의 내용과 `header_ns`를 사용한다. 2 fps 미리보기에는 원래 촬영된 프레임 일부만 나오므로 시간차 산출은 원본 bag으로 진행한다.

```bash
BAG="$HOME/yll-recordings/TIME_SWEEP_01/bag"
python3 - "$BAG" > "$HOME/yll-recordings/TIME_SWEEP_01/timestamps.csv" <<'PY'
from collections import defaultdict
import csv
from pathlib import Path
import sys

from rclpy.serialization import deserialize_message
from rosbag2_py import ConverterOptions, SequentialReader, StorageOptions
from sensor_msgs.msg import Image, LaserScan
import yaml

bag = Path(sys.argv[1])
info = yaml.safe_load((bag / 'metadata.yaml').read_text())['rosbag2_bagfile_information']
reader = SequentialReader()
reader.open(StorageOptions(uri=str(bag), storage_id=info['storage_identifier']),
            ConverterOptions('', ''))
types = {'/scan': LaserScan, '/camera/image_raw': Image}
count = defaultdict(int)
writer = csv.writer(sys.stdout)
writer.writerow(['topic', 'index', 'header_ns', 'bag_received_ns', 'time_increment_s'])
while reader.has_next():
    topic, data, received = reader.read_next()
    if topic not in types:
        continue
    msg = deserialize_message(data, types[topic])
    stamp = msg.header.stamp
    writer.writerow([topic, count[topic], stamp.sec * 10**9 + stamp.nanosec,
                     received, getattr(msg, 'time_increment', '')])
    count[topic] += 1
PY
```

## 7. 첫 3개 장면 녹화

[현장 수집 체크리스트](../checklists/FIELD_CAPTURE.md)를 보면서 세션별 기록과 이후 주석을 확인한다.

사람, 화면 속 개인정보, 차량 번호판이 들어오지 않는 통제된 장소에서 리그를 정지 상태로 둔다. 대상은 주변 판재와 박스로 마련한다. 세 장면 모두 동일한 거치 위치와 설정을 유지하고, 바뀐 물체의 높이·거리만 기록한다. 처음에는 웹과 추론을 잠시 닫으면 ROS 녹화 자체의 처리량을 확인하기 쉽다.

| 세션 ID | 배치 | 확인 |
| --- | --- | --- |
| `SMOKE_WALL_01` | 매트한 벽이나 수직 판만 배치 | 전방 광선들이 알려진 벽 거리 주변에 모이고 영상에 벽이 보임 |
| `SMOKE_TALL_BOX_01` | 벽 앞에 스캔 평면을 가로지르는 큰 박스 배치 | 박스 방향의 원본 스캔이 배경 벽보다 가깝게 나타남 |
| `SMOKE_LOW_BOX_01` | 벽 앞에 광선 높이보다 낮은 박스 배치 | 영상에는 박스, 같은 방위 스캔에는 뒤쪽 벽이 나타날 수 있음. 벽 거리를 박스 거리로 붙이지 않음 |

640×480 `rgb8`를 30 fps로 20초 저장하면 픽셀만 약 530 MiB(`640×480×3×30×20`)다. 세 장면은 픽셀만 약 1.55 GiB다. 호스트 로그와 rosbag 오버헤드를 고려해 저장 여유를 확인한다. 다음 명령 사이에 표적을 바꾸고 `ros2 bag info`로 그 장면을 확인한 뒤 한 줄씩 실행한다.

```bash
cd "$HOME/yll"
source /opt/ros/humble/setup.bash
export ROS_DOMAIN_ID=35 ROS_LOCALHOST_ONLY=1
umask 077
OUT="$HOME/yll-recordings"
mkdir -p "$OUT"
df -h "$OUT"
export TOPICS='/scan /camera/image_raw /camera/camera_info'

bash tools/pi/record_session.sh SMOKE_WALL_01 "$OUT" 20
ros2 bag info "$OUT/SMOKE_WALL_01/bag"

bash tools/pi/record_session.sh SMOKE_TALL_BOX_01 "$OUT" 20
ros2 bag info "$OUT/SMOKE_TALL_BOX_01/bag"

bash tools/pi/record_session.sh SMOKE_LOW_BOX_01 "$OUT" 20
ros2 bag info "$OUT/SMOKE_LOW_BOX_01/bag"
du -sh "$OUT"/SMOKE_*/bag
```

`/tf_static`이 이미 검증된 변환을 발행하고 있으면 `TOPICS` 끝에 추가한다. 녹화 스크립트가 `meta.txt`에 상태를 쓴 뒤 실제 녹화를 시작하므로 벽시계 실행 시간은 녹화 시간보다 길 수 있다. `Listening` 또는 `Subscribed`가 표시되는지 확인한다. `metadata.yaml`이 생기고 `info`에서 세 토픽에 각각 기록 수가 있어야 한다. 실제 녹화 지속 시간이 20초에 가깝고 동시 10 Hz/30 fps가 유지됐다면 스캔 약 200, 영상과 CameraInfo는 각각 약 600건이 기준값이다. 발견·종료 구간과 장치 속도에 따른 차이를 실제 duration과 함께 기록한다. 0건이거나 크게 적으면 QoS, 시작 지연, CPU 및 SD 여유를 확인하고 새 세션 ID로 다시 녹화한다. [Humble rosbag2](https://github.com/ros2/rosbag2/tree/humble), [YLL 세션 계획](10_DATASET_AND_LABELING.md)

각 세션 폴더의 `annotation.txt`에 장면 ID, 센서 고정 상태, 표적 높이와 실측 거리, 조명, 토픽별 평균 속도, 보정 버전 또는 `pending`, 예외를 적는다. 원본 bag과 보정 자료는 Pi의 홈 디렉터리에 보관한다. 창 A·B에서 드라이버를 종료한 뒤, 같은 도메인에서 아래처럼 재생해 퍼블리셔 중복 없이 복원을 확인한다.

```bash
ros2 bag play "$HOME/yll-recordings/SMOKE_WALL_01/bag" --loop
```

별도 창에서 `ros2 topic hz /scan`, `ros2 topic hz /camera/image_raw`, `ros2 topic echo /camera/camera_info --once`를 다시 확인한다. 재생 영상은 6.1의 `image_saver`로 새 디렉터리에 한 장을 꺼내 확인할 수 있다. 라이브 웹은 최신 입력을 표시하므로 지난 녹화의 원본 타임스탬프는 오래된 입력으로 표시될 수 있다. 프로젝트의 `tools/rosbag_to_session.py`는 현재 스캔을 오프라인 YLL 세션으로 변환하며, 영상과 카메라 보정 헤더는 원본 bag에 있다. `TIME_SWEEP_01`은 위와 같은 녹화 명령으로 별도 수집하고 세 정지 장면과 구별해 평가한다.

## 주말 종료 시 남길 증거

- OS·ROS·드라이버 버전, 장착 치수가 적힌 리그 사진, `ros2 topic info -v`와 실제 `hz` 출력.
- `camera.yaml`과 내부 독립 사진 결과, 외부 대응 JSON 및 홀드아웃 로그, 시간차 측정 로그. 미완료 항목은 `pending`.
- 세 개의 bag, `ros2 bag info`와 장면 메모, PC와 휴대폰 라이브 화면 연결 여부. 확인한 카메라·LiDAR·추론 속도는 각각 기록.

`Smartcart` 링크는 공개 조회에서 내용을 확인할 수 없어서 C1 실행값은 SLAMTEC 공식 launch를 따랐다. [사용자 제공 Smartcart 저장소](https://github.com/Protocol314/smartcart)
