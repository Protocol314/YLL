# 27. Raspberry Pi 현장 절차

Pi 설치부터 센서 점검, 보정과 녹화까지의 상세 명령을 기록한다. 하루 구동에는 [YLL 올인원 런북](../../docs/13_PI_WEEKEND_RUNBOOK.md#구동-코드)을 사용한다.

2026-12-08에 14만 장 본학습의 Epoch 100 모델을 Pi에 배포해 [YOLO 320px NCNN의 짧은 ON/OFF 동작](#54-yolo와-경량-판단-모델)을 확인했다. 보정은 12-07에 모니터 패턴을 띄우기 직전까지 진행했다(사용자 보고). [모니터 내부 보정](#모니터-내부-보정)에서 촬영을 재개한다. 보정 YAML 생성·독립 표적 검증·첫 3개 원본 rosbag·장시간 성능 시험은 대기 중이다.

## 0. 실행 순서와 현재 상태

| 순서 | 할 일 | 통과 증거 | 상태 |
| --- | --- | --- | --- |
| 1 | [§1.1 OS 선택](#11-os-선택과-이미지-확인), [§1.2 핫스팟·microSD](#12-휴대폰-핫스팟과-microsd-기록), [§1.3 SSH](#13-windows에서-첫-ssh-접속), [§2 ROS 설치](#2-ros-2-humble-설치) | 두 기기의 핫스팟 연결, TCP 22·SSH 접속, Jammy·arm64·Python 3.10·Humble 및 Pi 내부 ROS 송수신 확인 | 2026-12-06 SSH 재접속·ROS 예제 송수신 확인(사용자 보고) |
| 2 | [§3 장착·장치 식별](#3-고정과-장치-번호-확인), [§4 단독→동시 구동](#4-c1과-카메라-동시-실행) | 두 USB 장치 식별, 세 ROS 토픽의 타입·QoS·시각·수신율 로그 | Pi의 두 원본 토픽 동시 수신 확인. 보정 정보·장시간 시험 대기 |
| 3 | [§5.1 LAN 웹 화면](#51-무가중치-웹-대시보드-확인) | PC에서 새 스캔과 실영상 확인, 센서 탈락 표시 | Pi 웹 화면에서 두 입력 표시 확인(사용자 보고) |
| 4 | [§4.D 센서 동시 실행과 수신](#d-센서-동시-실행과-수신), [§5.2 센서·웹 단일 실행](#52-단일-실행기-구현과-수락) | 실제 두 토픽과 웹 화면 확인, 중복 시작과 부분 실패 시험 | Pi의 센서·웹 단일 실행과 1:1 개정 화면 적용 확인(사용자 보고) |
| 5 | [§5.4 YOLO 설치·비교](#54-yolo와-경량-판단-모델) | 모델 해시 일치, AI ON 박스와 OFF의 추론 중단·센서 갱신 | 12-08 Epoch 100 NCNN으로 짧은 Pi 동작 확인 |
| 6 | [§6 내부·외부·시간 보정](#6-캘리브레이션), [§7 첫 3개 녹화·재생](#7-첫-3개-장면-녹화) | 독립 표적 로그, 원본 rosbag 토픽별 개수와 재생 확인 | 절차 있음, 실측 대기 |
| 7 | [§8 카메라 자세·방위](#8-카메라-자세와-동서남북-구현), [§9 통합 시험·인계](#9-통합-시험과-ai-탑재-인계) | 동서남북과 RPY 시험, 미확정 표시, 재시작·부하·재현 기록 | 마커 자세 경로 구현. 장시간 시험과 정량 성능 측정 대기 |

## 1. Raspberry Pi Imager와 SSH

### 1.1 OS 선택과 이미지 확인

Pi 4B에는 **Ubuntu Server 22.04.5 LTS (Jammy), 64-bit `arm64`**를 사용한다. ROS 2 Humble의 공식 Ubuntu 패키지가 Jammy arm64를 지원하고, 프로젝트의 Python 3.10 및 Pi 실행 절차와 맞는다. 센서와 대시보드 프로세스는 SSH로 관리하므로 Server 이미지를 선택한다. Ubuntu 22.04 표준 보안 지원과 Humble 지원 종료는 모두 2027년 5월로 안내되어 있다. [Canonical Pi 이미지 목록](https://ubuntu.com/hardware/docs/boards/how-to/ubuntu_supported/raspberry-pi/) · [ROS 2 지원 조합](https://www.ros.org/reps/rep-2000.html#humble-hawksbill-may-2022-may-2027) · [Ubuntu 지원 주기](https://ubuntu.com/about/release-cycle)

Imager에서 장치를 `Raspberry Pi 4`로 선택한 뒤 `Ubuntu Server 22.04.x LTS (64-bit)`를 고른다. 목록에 없으면 Canonical 페이지의 `ubuntu-22.04.5-preinstalled-server-arm64+raspi.img.xz`를 내려받아 Imager의 **사용자 지정 이미지**에서 연다. Canonical 페이지의 `SHA256SUMS`에서 같은 이름의 해시를 찾아 Windows의 `Get-FileHash -Algorithm SHA256` 결과와 대조한다. 이미지 용량은 약 1 GB다. [Canonical 이미지 및 SHA256SUMS](https://cdimage.ubuntu.com/releases/jammy/release/) · [Raspberry Pi Imager](https://www.raspberrypi.com/software/)

### 1.2 휴대폰 핫스팟과 microSD 기록

1. 휴대폰에서 암호가 있는 **Wi-Fi 핫스팟**을 켜고 Windows PC를 연결한다. Android에서 선택할 수 있으면 첫 시험은 2.4 GHz와 WPA2로 시작한다. iPhone에서 연결이 어렵고 옵션이 있다면 **호환성 최대화**를 켜고 PC와 Pi가 붙을 때까지 개인용 핫스팟 화면을 열어 둔다. 시험 중 휴대폰의 핫스팟 자동 종료가 켜져 있다면 설정을 확인한다. [Android 핫스팟](https://support.google.com/android/answer/9059108?hl=ko) · [Samsung 대역·보안 설정](https://www.samsung.com/us/support/answer/ANS10002918/) · [Apple 연결 안내](https://support.apple.com/ko-kr/119837) · [Apple 호환성 최대화 동작](https://support.apple.com/guide/security/secfd166f620/web)
2. Windows에서 쓸 SSH 키가 없다면 PowerShell에서 `ssh-keygen -t ed25519`로 만든다. Imager에서 사용자 설정을 제공하면 호스트명 `yll-pi`, 사용자명 `yll`(예시), 해당 핫스팟의 정확한 SSID·암호, 국가 `KR`, SSH 공개 키 인증을 지정한다. SSH 키의 `.pub` 파일만 사용한다. 핫스팟 암호와 개인 키는 저장소에 넣지 않는다. [Ubuntu Pi 설치 안내](https://ubuntu.com/tutorials/how-to-install-ubuntu-on-your-raspberry-pi) · [Imager 사용자 설정](https://www.raspberrypi.com/documentation/computers/imager.html)
3. Imager에서 백업한 **64GB microSD**를 다시 확인하고 기록·검증을 완료한다. 사용자 지정 이미지에서 Wi-Fi·SSH 사용자 설정 화면이 제공되지 않으면 **첫 부팅 전에** Windows에서 SD 카드의 FAT 부팅 파티션에 있는 `network-config`와 `user-data`를 Canonical 방식으로 설정한다. `network-config`에서 `wifis → wlan0 → access-points`에 핫스팟 정보와 IPv4 DHCP를 지정하고, `user-data`에 계정·호스트명·SSH 공개 키를 설정한다. 파일 이름에 `.txt`가 붙지 않도록 유의한다. 이 설정을 적용하기 어렵다면 HDMI·키보드로 부팅해 아래의 콘솔 복구 절차를 사용한다. [Canonical 첫 부팅용 cloud-init 설정](https://ubuntu.com/hardware/docs/boards/how-to/special_hardware/headless-usage/)
4. 핫스팟을 켜 둔 채 Pi에 microSD를 넣고 전원을 연결한다. 첫 부팅 초기 설정이 끝날 때까지 기다린다. 핫스팟의 연결 기기 목록에 Windows와 Pi가 표시되는지 확인한다. 핫스팟이 IP를 표시하면 Pi의 IPv4를 적고, 표시하지 않으면 Pi 콘솔에서 `ip -4 -br addr show wlan0`으로 확인한다. `wlan0` 이름이 다르면 `ip -4 -br addr`에서 Wi-Fi 인터페이스를 찾는다. 휴대폰의 게이트웨이 주소와 Pi 주소를 구별한다.

### 1.3 Windows에서 첫 SSH 접속

PowerShell에서 `ipconfig`로 핫스팟에 연결된 **Wi-Fi 어댑터의 PC IPv4**도 확인한다. 아래 예시의 Pi IPv4와 사용자명을 실제 값으로 바꾼다. 처음 접속할 때 표시되는 호스트 키 지문은 가능하면 Pi 콘솔의 `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` 출력과 대조한다. [Microsoft TCP 연결 확인](https://learn.microsoft.com/en-us/powershell/module/nettcpip/test-netconnection) · [Ubuntu OpenSSH](https://documentation.ubuntu.com/server/how-to/security/openssh-server/)

```powershell
ipconfig
$PiIp = '172.20.10.4'  # Example. Replace with the Pi Wi-Fi IPv4.
$PiSsh = "yll@$PiIp"
Test-NetConnection -ComputerName $PiIp -Port 22
ssh -o PreferredAuthentications=publickey $PiSsh
```

이후 명령은 Pi SSH 세션의 Bash에서 실행한다.

```bash
. /etc/os-release
printf '%s %s\n' "$PRETTY_NAME" "$VERSION_CODENAME"
dpkg --print-architecture
ip -4 -br addr show wlan0
ip -4 route
systemctl is-active ssh
timedatectl status
df -h "$HOME"
```

**정상 확인** `TcpTestSucceeded : True`와 Windows에서 SSH 공개 키 로그인이 확인된다. Pi에서는 `jammy`, `arm64`, 핫스팟에서 받은 IPv4와 기본 경로, SSH `active`를 확인한다. NTP 동기 상태와 실제 시각을 확인한 다음 2절로 간다. 첫 재부팅 또는 핫스팟 재연결 뒤 주소가 바뀌면 확인한 Pi IPv4로 접속한다.

### 1.4 핫스팟과 SSH 문제 확인

| 증상 | 확인 순서 |
| --- | --- |
| Pi가 핫스팟 목록에 없거나 Wi-Fi IPv4가 없음 | 핫스팟 이름·암호·대역과 첫 부팅 완료를 확인한다. Pi 콘솔에서 `cloud-init status --wait`, `ip -4 -br addr`를 확인한 뒤 필요하면 아래 콘솔 복구를 수행한다. |
| 두 기기가 핫스팟에 연결됐지만 TCP 22 실패 | Windows가 연결된 SSID와 Pi의 실제 Wi-Fi IPv4를 다시 확인한다. Pi 콘솔에서 `systemctl is-active ssh`, `ss -ltn 'sport = :22'`, 필요 시 `sudo ufw status`를 확인한다. SSH가 리스닝하고 주소도 맞다면 휴대폰의 연결 기기 간 통신 제한 여부를 확인한다. 핫스팟에서 기기 간 통신을 허용할 수 없으면 기존 공유기 등 서로 통신 가능한 네트워크에서 TCP 22를 비교한다. |
| TCP 22 성공, `Permission denied` | Imager에서 만든 사용자명과 공개 키를 대조한다. 다른 개인 키를 지정하는 경우 PC에서 `ssh -i`로 해당 키를 선택한다. Pi 콘솔의 `~/.ssh/authorized_keys`와 소유권·권한을 확인한다. |
| SSH 성공, ROS 패키지 설치 실패 | 핫스팟의 모바일 데이터·테더링 제한, Pi의 기본 경로·DNS·시각을 확인한다. 패키지 다운로드에는 핫스팟의 인터넷 연결이 필요하다. |

콘솔 복구 시 HDMI·키보드로 로그인하고 `sudo nano /etc/netplan/50-cloud-init.yaml`에서 기존 `network`에 아래 Wi-Fi 설정을 반영한다. 실제 SSID·암호로 바꾼 뒤 콘솔에서 `sudo netplan try`로 적용한다. 같은 이름의 `network`나 `wifis` 항목이 있으면 그 안에 설정을 합친다. 첫 부팅 전의 FAT 파티션 `network-config`에서는 `network:` 줄을 빼고 `version`과 `wifis`부터 쓴다. [Ubuntu Wi-Fi 복구](https://ubuntu.com/tutorials/how-to-install-ubuntu-on-your-raspberry-pi) · [첫 부팅용 네트워크 설정](https://ubuntu.com/hardware/docs/boards/how-to/special_hardware/headless-usage/)

```yaml
network:
  version: 2
  wifis:
    wlan0:
      dhcp4: true
      optional: true
      access-points:
        "YOUR_HOTSPOT_SSID":
          password: "YOUR_HOTSPOT_PASSWORD"
```

IPv4를 확인하고 `sudo systemctl enable --now ssh`로 SSH를 켠다. 서비스가 없다면 인터넷 연결을 확인한 뒤 `sudo apt update`와 `sudo apt install openssh-server`로 설치한다. 공개 키를 수동 추가할 때는 `~/.ssh`에 `700`, `authorized_keys`에 `600` 권한을 둔다. [Ubuntu OpenSSH](https://documentation.ubuntu.com/server/how-to/security/openssh-server/)

## 2. ROS 2 Humble 설치

`source /opt/ros/humble/setup.bash`가 기존 설치에서 동작하면 저장소 등록은 건너뛴다. 신규 Ubuntu 22.04 설치에서는 ROS 설치 전에 Ubuntu 패키지를 먼저 갱신하고, `/var/run/reboot-required`가 있으면 재부팅 후 SSH로 돌아온다. ROS 공식 Jammy arm64 패키지와 Pi의 시스템 Python 3.10을 사용한다. Windows의 다른 Python 환경과 WSL은 별도 환경이다. [Humble Ubuntu 설치 원문](https://github.com/ros2/ros2_documentation/blob/humble/source/Installation/Ubuntu-Install-Debs.rst) · [Humble apt 저장소 설정 원문](https://github.com/ros2/ros2_documentation/blob/humble/source/Installation/_Apt-Repositories.rst)

```bash
sudo apt update
sudo apt upgrade
sudo apt install curl ca-certificates locales software-properties-common
sudo locale-gen en_US.UTF-8
export LANG=en_US.UTF-8
sudo add-apt-repository universe
```

```bash
ros_apt_url="$(curl -4 -fsSL --connect-timeout 10 --max-time 45 \
  -o /dev/null -w '%{url_effective}' \
  https://github.com/ros-infrastructure/ros-apt-source/releases/latest)" &&
ros_apt_version="${ros_apt_url##*/}" &&
ros_apt_deb="$(mktemp --suffix=.deb)" &&
curl -4 -fL --connect-timeout 10 --max-time 45 --progress-bar -o "$ros_apt_deb" \
  "https://github.com/ros-infrastructure/ros-apt-source/releases/download/${ros_apt_version}/ros2-apt-source_${ros_apt_version}.jammy_all.deb" &&
  sudo dpkg -i "$ros_apt_deb"
```

핫스팟 현장에서는 버전 조회 뒤 패키지 다운로드에서 대기했고, IPv4를 지정한 `curl`로 Jammy 패키지를 받았다. 명령은 조회와 다운로드 각각을 45초로 제한한다. 그래도 시간 초과되면 Windows 브라우저에서 같은 Jammy `.deb`를 받아 `scp`로 Pi 홈에 복사하고 Pi에서 그 파일에 `sudo dpkg -i`를 실행한다. [공식 저장소 패키지 릴리스](https://github.com/ros-infrastructure/ros-apt-source/releases/latest)

```bash
sudo apt update &&
sudo apt install ros-humble-ros-base ros-humble-demo-nodes-cpp ros-humble-demo-nodes-py
```

SSH 창 A와 B에서 각각 `source /opt/ros/humble/setup.bash`와 `export ROS_DOMAIN_ID=35 ROS_LOCALHOST_ONLY=1`을 실행한다. A에서 `ros2 run demo_nodes_cpp talker`, B에서 `ros2 run demo_nodes_py listener`를 실행한다. A의 `Publishing`과 B의 `I heard`가 반복되면 Pi 내부 ROS 송수신이 확인된다. 두 창에서 `Ctrl+C`로 예제를 종료한다.

이어서 센서·녹화 패키지와 빌드 도구를 준비한다.

```bash
sudo apt install ros-humble-rosbag2 ros-humble-v4l2-camera \
  ros-humble-camera-calibration ros-humble-image-view ros-dev-tools v4l-utils git \
  python3-opencv python3-numpy python3-yaml
source /opt/ros/humble/setup.bash
printenv ROS_DISTRO
python3 --version
python3 -c 'import rclpy, cv2, numpy, yaml; print(cv2.__version__, numpy.__version__)'
ros2 pkg executables v4l2_camera
ros2 pkg executables camera_calibration
ros2 bag --help
```

**정상 확인** `humble`, `v4l2_camera_node`, `cameracalibrator`, `ros2 bag`의 `record`, `info`, `play`가 표시된다. 버전을 기록할 때는 `dpkg-query -W ros-humble-ros-base ros-humble-v4l2-camera ros-humble-rosbag2`를 사용한다.

## 3. 고정과 장치 번호 확인

- 실내에서는 모빌리티 구동부 전원을 끄고, 책상 위의 한 장짜리 단단한 판에 두 센서를 고정한다. 기존 MDF·아크릴 판이나 튼튼한 선반 조각을 사용한다. 양쪽 장착 홀과 카메라 브래킷을 활용하고, 들고 움직일 때 센서가 비틀리지 않는지 확인한다.
- C1은 회전부와 360° 스캔 높이를 가리지 않는다. 카메라는 판의 전방을 향하게 고정한다. 전방 표시를 판에 긋고 라이다 스캔 높이, 카메라 렌즈 중심 높이, 앞뒤·좌우·상하 오프셋을 줄자로 재 기록한다. 케이블은 판에 묶어 USB 단자를 당기지 않게 한다. Pi는 통풍을 확보하고 판과 보드 사이를 띄운다. [YLL 장착·보정 규칙](../../docs/03_SYSTEM_ARCHITECTURE.md#캘리브레이션), [C1 제조사 자료](https://www.slamtec.com/en/C1)
- Pi 4용 5.1 V·3 A USB-C 전원과 케이블을 확인한다. 단독과 동시 실행에서 `lsusb -t`와 커널 로그를 비교한다. C1 시동과 카메라 캡처가 겹칠 때 재연결·저전압이 생기면 전원과 케이블, 포트, 낮은 영상 모드 순으로 점검하고 보유한 외부 전원 USB 허브가 있으면 비교한다. [Pi 전원 사양](https://www.raspberrypi.com/products/type-c-power-supply/) · [Pi USB 전력 한도](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html#maximum-power-output) · [C1 데이터시트](https://wiki.slamtec.com/download/attachments/83066883/SLAMTEC_rplidar_datasheet_C1_v1.0_en.pdf?api=v2)
- 체커보드 출력물은 휘지 않는 판에 붙인다. 안쪽 교차점 수와 **인쇄된 한 칸의 실제 길이**를 잰다. 예를 들어 안쪽 8×6, 한 칸 25 mm면 `8 6 0.025`다. 카메라 자동초점을 끌 수 있으면 초점을 고정해 이후에도 같은 설정을 유지한다.

```bash
lsusb
lsusb -t
ls -l /dev/serial/by-id/ /dev/v4l/by-id/ /dev/ttyUSB* /dev/ttyACM* /dev/video* 2>/dev/null
v4l2-ctl --list-devices
id -nG
```

`/dev/serial/by-id` 또는 `/dev/ttyUSB*` 후보를 보면서 C1 USB만 뺐다가 꽂아 일치하는 엔트리를 확인한다. 카메라는 라벨의 전체 모델명과 `lsusb`의 VID:PID를 남긴다. `/dev/video*`가 여러 개면 `v4l2-ctl -d 장치경로 --list-formats-ext`에서 영상 캡처 포맷이 나오는 엔트리를 쓴다. `/dev/.../by-id`가 있으면 재부팅 후에도 그 경로를 우선 사용한다. 없으면 같은 USB 포트에 꽂아 `/dev/.../by-path`를 확인한다. 현재 사용자에 `dialout` 또는 `video`가 없다면 아래 명령 뒤 SSH에서 나갔다 다시 접속한다. U20CAM의 1080p 표기는 제품군 사양으로 기록하고, 사용할 포맷과 속도는 장치에서 확인한다. [InnoMaker U20CAM 제품군](https://www.inno-maker.com/product-category/products/uvc-cameras/) · [U20CAM-1080P-S1 제조사 자료](https://github.com/INNO-MAKER/U20CAM-1080P-S1)

```bash
sudo usermod -aG dialout,video "$USER"
```

## 4. C1과 카메라 동시 실행

SSH 창 A·B·C를 열고 **각 창에서** 아래를 실행한다. 먼저 A만 켜고 C에서 `/scan`을 확인한다. A를 멈추고 B만 켜서 영상·CameraInfo를 확인한다. 마지막으로 A와 B를 함께 켜고 C의 전체 점검을 실행한다. DDS 발견과 ROS 시각은 Pi에서 확인한다. 첫 웹 브라우저 시험은 핫스팟에 연결된 PC에서 진행한다.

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

두 센서를 동시에 확인할 때는 C1과 카메라 드라이버를 각 SSH 창에서 계속 실행한다. 별도 SSH 창 두 개에서 동일한 ROS 환경을 읽고 한 창은 `ros2 topic hz /scan`, 다른 창은 `ros2 topic hz /camera/image_raw`를 실행한다. 두 창의 `average rate`가 같은 시간대에 계속 갱신되면 동시 수신이다. 관측을 끝낼 때는 측정 창에서 `Ctrl+C`를 누른다.

`timeout 12s ros2 topic hz …`는 12초 뒤 독립된 측정 프로세스를 끝내는 명령이다. Humble에서 이 종료 시점에 `rcl_shutdown already called`가 표시될 수 있다. 센서가 계속 발행하는지는 아래의 `ros2 topic info -v`와 시간 제한을 두지 않은 수신으로 확인한다. [GNU timeout](https://www.gnu.org/software/coreutils/manual/html_node/timeout-invocation.html) · [Humble 토픽 수신율 구현](https://github.com/ros2/ros2cli/blob/humble/ros2topic/ros2topic/verb/hz.py)

```bash
ros2 topic list -t
ros2 topic info -v /scan
ros2 topic info -v /camera/image_raw
timeout 10s ros2 topic echo /scan --once --field header
timeout 10s ros2 topic echo /scan --once --field time_increment
timeout 10s ros2 topic echo /camera/image_raw --once --field header
timeout 10s ros2 topic echo /camera/camera_info --once
df -h "$HOME"
```

**정상 확인** `/scan` 타입은 `sensor_msgs/msg/LaserScan`, 프레임은 `laser`다. `/camera/image_raw` 타입은 `sensor_msgs/msg/Image`, 프레임은 `camera_optical_frame`이다. `/camera/camera_info`에는 `sensor_msgs/msg/CameraInfo`가 들어온다. 단독과 동시 실행 모두에서 헤더 시각이 진행되고 `hz` 평균값이 반복 표시되어야 한다. C1은 제조사 기준 8–12 Hz(대표값 10 Hz)이며 카메라 속도는 실제 모드와 드라이버에 따라 달라진다. `topic hz` 수치는 CLI가 수신한 속도여서 Pi 부하와 QoS의 영향을 받는다. `timeout` 만료의 종료 코드 `124`는 측정창 종료다. 보정 전 `CameraInfo.k`가 0인 상태는 영상 구동 확인과 구별한다. [C1 제조사 사양](https://www.slamtec.com/en/c1/spec)

`Image`와 `CameraInfo`의 광학 프레임 일치는 보정 진입 조건이다. Humble `v4l2_camera` 0.6.2-1 소스는 영상 프레임을 설정하지만 `CameraInfo`에는 시각만 복사한다. 설치본에서 `CameraInfo.header.frame_id`가 비었거나 다르면 원본을 기록하고 5절의 화면 시험을 진행할 수 있다. 보정·자세 입력에는 프레임 수정이 확인된 드라이버 버전 또는 실제 장착 관계를 확인한 뒤 별도 토픽으로 발행한 보정 정보를 사용한다. `dpkg-query` 버전과 두 헤더를 인계 기록에 남긴다. [Humble 배포본 구현](https://github.com/ros2-gbp/ros2_v4l2_camera-release/blob/release/humble/v4l2_camera/0.6.2-1/src/v4l2_camera.cpp#L82-L106)

5절의 소스 복사 후 두 센서를 켠 상태로 YLL 루트에서 `bash tools/pi/inspect_ros_env.sh`를 실행하면 ROS 환경 기록이 `data/env_logs/`에 저장된다. 사용한 기존 워크스페이스 경로와 launch, 확인 가능한 LiDAR 펌웨어와 카메라 렌즈·화각도 함께 기록한다. 장치·장착 치수는 `configs/hardware.yaml`에, 발행 토픽과 QoS는 `configs/ros.yaml`에 기록하고 미확인 값은 `null`로 둔다.

| 증상 | 확인 |
| --- | --- |
| C1 포트 오류 | 장치 재연결 후 후보 경로 및 `id -nG` 확인. 기존 드라이버와 새 드라이버는 하나만 실행 |
| `Device or resource busy` | 카메라 장치를 직접 여는 프로그램을 닫고 카메라 드라이버 하나만 실행 |
| 토픽은 있지만 수신 없음 | 각 SSH 창의 도메인·localhost 설정과 `ros2 topic info -v`의 publisher 및 QoS 확인. Publisher가 `BEST_EFFORT`면 `echo`에 `--qos-reliability best_effort` 사용 |
| USB가 동시 연결에서 재인식됨 | `sudo journalctl -k --since '5 minutes ago'`로 USB reset·전원 메시지를 확인. 전원, 포트, 연결 상태부터 점검 |
| 영상 누락 또는 기록 과부하 | 먼저 웹·추론을 끄고 비교. 카메라 해상도를 바꿨다면 그 해상도로 내부 보정 다시 수행 |

### D. 센서 동시 실행과 수신

4절 A의 C1 빌드와 4절 B의 카메라 패키지가 설치된 Pi에서 실행한다. 먼저 **Pi SSH 창** (`yll@YLL:…$`)에서 복사 대상 폴더를 만든다.

```bash
mkdir -p "$HOME/yll/tools/pi"
```

이어서 **Windows PowerShell 탭** (`PS C:\…>`)을 열고 Windows의 YLL 프로젝트 폴더로 이동한다. `Get-Item`으로 두 파일이 보이는지 확인하고 복사한다. `$PiSsh`에는 1.3절에서 확인한 Pi SSH 주소를 사용한다.

```powershell
$PiSsh = 'yll@172.20.10.4'  # Example. Use the SSH target from section 1.3.
Get-Item .\tools\pi\run_sensors.py, .\tools\pi\check_sensor_topics.py -ErrorAction Stop
scp .\tools\pi\run_sensors.py .\tools\pi\check_sensor_topics.py "${PiSsh}:yll/tools/pi/"
```

다시 **Pi SSH 창**으로 돌아와 `ls`에서 두 파일을 확인한다. 수동 실행 중인 C1·카메라 드라이버는 각 창에서 `Ctrl+C`로 종료하고 SSH 창 A에서 실행기를 시작한다. `LIDAR`와 `CAM`은 예시다. 3절에서 확인한 각 장치의 `by-id` 경로가 있으면 우선 사용한다. `--image-size W H`에는 선택한 카메라 포맷에서 실제 지원하는 크기를 넣는다. 기본값은 640×480이다.

```bash
ls -l "$HOME/yll/tools/pi/"{run_sensors,check_sensor_topics}.py
source /opt/ros/humble/setup.bash
source "$HOME/yll_ros_ws/install/setup.bash"
export ROS_DOMAIN_ID=35 ROS_LOCALHOST_ONLY=1
LIDAR=/dev/ttyUSB0
CAM=/dev/video0
python3 "$HOME/yll/tools/pi/run_sensors.py" "$LIDAR" "$CAM"
```

실행기는 C1·카메라를 함께 시작하고, 8초 준비 후 3개의 연속 1초 창에 두 토픽의 원본 시각이 모두 갱신되면 `시작 확인`을 출력한다. 준비 시간은 장치와 DDS 초기화를 위한 첫 시험 설정이다. 드라이버 종료나 초기 수신 실패 시 실패한 단계와 로그를 출력하고 자신이 시작한 프로세스를 종료한다. 각 실행의 `lidar.log`, `camera.log`, `receive.log`는 Pi의 `~/yll-sensor-logs/run-*`에서 확인한다. SSH 창 A에서 `Ctrl+C`를 누르면 두 드라이버가 함께 종료된다.

SSH 창 B에서 독립 수신 시험을 실행한다. 두 센서의 첫·마지막 원본 헤더, 수신 건수와 평균 Hz를 확인한다. 기본 준비 시간 2초 이후 20개의 연속 1초 창에 두 원본 시각이 모두 갱신되고 각 토픽의 퍼블리셔가 하나이면 `동시 수신 확인`이 표시된다. 헤더와 집계만 출력한다. 이 확인은 두 토픽 수신이 같은 시간 구간에 이어졌음을 보여 준다. 광선과 영상의 시간 보정은 6절에서 검증한다.

```bash
source /opt/ros/humble/setup.bash
export ROS_DOMAIN_ID=35 ROS_LOCALHOST_ONLY=1
python3 "$HOME/yll/tools/pi/check_sensor_topics.py" --duration 20
```

#### 카메라 시작 시 버퍼 매핑 실패

`Starting camera` 직후 `Failed mapping device memory`가 나오면 V4L2 영상 캡처 버퍼 초기화에서 실패한 것이다. Humble 배포본에서 버퍼 요청·조회 오류가 뒤따르는 매핑 실패로 나타날 수 있다. `Camera Controls` 메시지와 보정 파일 관련 메시지는 별도다. 초기화 실패 뒤 카메라 노드가 ROS 그래프에 남는 경우도 있으므로 실제 영상 헤더 수신으로 판단한다. [Humble 버퍼 초기화 구현](https://github.com/ros2-gbp/ros2_v4l2_camera-release/blob/release/humble/v4l2_camera/0.6.2-1/src/v4l2_camera_device.cpp#L430-L470) · [V4L2 MMAP 규약](https://docs.kernel.org/userspace-api/media/v4l/func-mmap.html)

카메라 드라이버를 닫고, 확인된 카메라 경로를 아래 `CAM`에 넣어 같은 포맷으로 카메라 V4L2 단독 캡처를 실행한다. `fuser`에 영상 장치를 쓰는 프로세스가 표시되면 해당 프로그램에서 장치 사용을 종료한 뒤 시험한다. 영상 프레임은 `/dev/null`로 보내며 캡처 건수와 종료 메시지를 확인한다. [V4L2 장치 중복 열기](https://docs.kernel.org/userspace-api/media/v4l/open.html#multiple-opens)

```bash
CAM=/dev/video0
fuser -v "$CAM"
timeout --signal=INT --kill-after=5s 15s v4l2-ctl -d "$CAM" \
  --set-fmt-video=width=640,height=480,pixelformat=YUYV \
  --stream-mmap=4 --stream-count=120 --stream-to=/dev/null
```

- **MMAP 캡처 성공**이면 기본 실행기로 다시 확인한다. V4L2 도구만 성공하고 ROS에서 다시 실패한다면 `camera.log`와 `dpkg-query -W ros-humble-v4l2-camera`를 남긴다.
- **MMAP 캡처 실패**이면 `sudo journalctl -k -b --since '5 minutes ago' --no-pager`로 USB 재설정·전원 메시지를 확인한다. 카메라만 연결한 경우와 C1까지 연결한 경우를 구분해 시험한다. `--stream-user=4`로 USERPTR 자체를 비교할 수 있다. Humble의 `usb_cam` 0.8.1 USERPTR 경로에는 정상 버퍼 처리 전에 반환하는 코드가 있어 ROS 우회에는 아래 MMAP 경로를 사용한다. [V4L2 USERPTR 규약](https://docs.kernel.org/userspace-api/media/v4l/userp.html) · [usb_cam 0.8.1 버퍼 처리](https://github.com/ros-drivers/usb_cam/blob/0.8.1/src/usb_cam.cpp)
- **기본 드라이버에서 재현되고 `pixelformat=MJPG`로 바꾼 MMAP 시험은 성공**하면 `sudo apt install ros-humble-usb-cam`을 실행하고 SSH 창 A의 실행 명령에 `--camera-driver usb_cam`을 추가한다. `usb_cam`의 MMAP과 `mjpeg2rgb`를 사용해 `/camera/image_raw`에 `rgb8`을 발행한다. 선택한 해상도의 MJPG 모드를 `v4l2-ctl --list-formats-ext`에서 확인한다. 실제 Pi에서 20초 동시 수신 시험을 통과한 조합을 채택한다. [Humble usb_cam 배포](https://github.com/ros2-gbp/usb_cam-release#usb_cam-humble---081-1) · [usb_cam 변환 소스](https://github.com/ros-drivers/usb_cam/tree/0.8.1/include/usb_cam/formats)

## 5. PC와 휴대폰에서 라이브 화면

### 5.1 무가중치 웹 대시보드 확인

현재 Pi의 일반 구동은 [5.2절의 단일 실행기](#52-단일-실행기-구현과-수락)를 사용한다. 두 센서만 구동 중이고 웹 서버가 실행되지 않은 상태에서 무가중치 기준선을 확인할 때 이 절을 사용한다.

YLL 저장소 사본이 Pi의 `~/yll`에 있다고 가정한다. 처음 옮길 때는 Windows의 프로젝트 폴더를 연 PowerShell에서 아래처럼 소스와 설정을 복사한다. Pi에 같은 이름의 기존 작업 폴더가 있다면 새 폴더 이름을 사용하고 이후 `cd` 경로도 바꾼다.

```powershell
$PiSsh = 'yll@172.20.10.4'  # Example. Use the SSH target from section 1.3.
ssh $PiSsh 'mkdir -p ~/yll'
scp -r .\src .\tools .\configs .\pyproject.toml .\README.md "${PiSsh}:yll/"
git rev-parse HEAD
git status --short
```

첫 대시보드는 핫스팟에 연결된 **Windows PC**에서 확인한다. 아래 `PI_IP`와 `PC_IP`를 1절에서 확인한 두 기기의 핫스팟 IPv4로 바꾼다. 4절의 두 드라이버를 켠 채 새 Pi SSH 창에서 명령을 실행한다. 핫스팟을 다시 켜서 Pi 또는 PC 주소가 바뀌면 각각 서버 바인딩과 허용 IP를 갱신한다.

```bash
cd "$HOME/yll"
source /opt/ros/humble/setup.bash
export ROS_DOMAIN_ID=35 ROS_LOCALHOST_ONLY=1
export PYTHONPATH="$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
PI_IP=172.20.10.4
PC_IP=172.20.10.3
python3 -c 'import rclpy, cv2, numpy, yaml' && \
  python3 -m yll.dashboard.server --live --bind "$PI_IP" \
    --allow-client "$PC_IP"
```

브라우저에서 `http://<PI_IP>:8765/`를 연다. 현행 레이더형 화면은 약 0.5초간 받은 스캔의 각도별 유효 최단 거리를 그린다. 카메라 화면은 폭 480 px의 JPEG 미리보기이며 브라우저는 기본 500 ms 주기로 조회한다. 이 조건에서 두 입력이 계속 바뀌는지 확인한다. 각도별 상세와 관측 객체는 표 안에서 스크롤할 수 있다. 원본 토픽 속도는 별도로 측정한다. 프레임 단위 레이더 또는 더 빠른 영상이 필요하면 9절의 Pi 부하 시험을 기준으로 표시 경로를 조정한다.

**정상 확인** Pi에서 `ss -ltn 'sport = :8765'`로 리스닝 주소를 확인한다. Windows에서 `Test-NetConnection -ComputerName $PiIp -Port 8765`와 PC 브라우저를 확인한다. `$PiIp`에는 1.3절에서 사용한 Pi 주소가 들어 있어야 한다. 알려진 물체를 전방과 좌우로 옮기고 레이더 위치와 영상 갱신을 확인한다. 화면이 멈추면 브라우저 개발자 도구의 `/api/live/frame`에서 LiDAR·카메라 시각과 카메라 `seq`가 바뀌는지 본다. 각 드라이버를 한 번씩 중지하고 다른 입력이 계속 갱신되는 동안 해당 입력의 관측 지연 표시를 확인한다. 이 웹 경로는 장치 IP 허용 목록으로 제한한 평문 HTTP이므로 신뢰하는 사설 네트워크와 알려진 표시 기기에서 사용한다.

핫스팟을 제공하는 휴대폰 자체의 브라우저 접속은 별도 시험이다. 그 휴대폰에서 Pi로 통신이 되는지 확인한 뒤, 웹 화면을 열 수 있도록 서버에 해당 접속 IP를 `--allow-client`로 추가한다. 다른 휴대폰을 화면용으로 쓰는 경우에는 같은 핫스팟에 연결하고 그 기기의 IPv4를 등록한다.

TCP 22와 SSH 접속은 되지만 PC의 LAN HTTP 접속이 어려운 경우 SSH 터널로 화면을 시험할 수 있다. 기존 웹 프로세스를 종료하고 같은 Pi 창에서 아래 명령을 실행한 뒤 Windows에서 SSH 터널을 연다. PC 브라우저 주소는 `http://127.0.0.1:8765/`다.

```bash
python3 -m yll.dashboard.server --live --bind 127.0.0.1
```

```powershell
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:8765:127.0.0.1:8765 $PiSsh
```

### 5.2 단일 실행기 구현과 수락

Windows 복사와 Pi SSH의 센서·웹 단일 실행은 [YLL 올인원 런북](../../docs/13_PI_WEEKEND_RUNBOOK.md#구동-코드)을 따른다. 현재 명령은 Epoch 100 YOLO 가중치를 설정하며 웹은 AI OFF로 시작한다.

실행기에 표시되는 `http://<PI_IP>:8765/`를 접속 허용한 PC에서 연다. `시작 확인`은 두 ROS 토픽의 초기 수신을 뜻한다. 웹은 브라우저에서 실제 레이더와 영상 갱신으로 확인한다. [런북의 종료 방법](../../docs/13_PI_WEEKEND_RUNBOOK.md#pi-ssh에서-올인원-실행)을 따르면 실행기가 시작한 두 드라이버와 웹 서버가 함께 종료된다. 웹 시작 오류는 `~/yll-sensor-logs/run-*/dashboard.log`에 남는다. 접속을 허용할 다른 사설 IPv4는 `--allow-client`를 반복해 지정한다.

| 작업 | 구현 동작 | Pi 수락 시험 |
| --- | --- | --- |
| 입력 설정 | 장치 경로·권한과 웹의 사설 IPv4 바인딩·허용 IP를 확인한다. 웹 서버가 포트 점유 오류를 로그에 남긴다. | 장치 없음, 포트 점유, 잘못된 허용 IP에서 진단 메시지 확인 |
| 실행 | 한 실행기에서 두 센서·웹을 관리하고 원본 토픽의 초기 수신을 확인한다. | `/scan`, 영상 및 `CameraInfo`, 브라우저의 레이더·영상 갱신 확인 |
| 화면 | 관측 갱신 중에도 LiDAR 영역의 높이를 유지하고 상세 표는 내부 스크롤로 표시한다. | 상세 표를 펼치고 연속 갱신 중에도 높이와 스크롤 위치 확인 |
| 종료·복구 | `Ctrl+C` 또는 관리 중인 프로세스 실패 시 실행기가 시작한 프로세스를 정리한다. | 중복 실행 차단, 포트 점유 시 실패 로그, 종료 후 같은 명령으로 재실행 확인 |

### 5.3 센서·AI 비교와 레이더 표시 설정

라이브 화면은 넓은 화면에서 카메라를 왼쪽, 2D LiDAR를 오른쪽에 같은 너비로 배치한다. 아래의 실측 위험과 관측 객체를 페이지에서 확인한다. 각도별 표는 **각도별 거리 상세**를 누르면 펼쳐진다. 행이 많은 표는 표 안에서 한 번만 스크롤한다. 좁은 화면에서는 세로로 배치한다.

| 대시보드 조작 | 비교에 적용되는 동작 |
| --- | --- |
| 카메라 끄기 | 이 라이브 대시보드의 영상·자세·YOLO 처리를 중지한다. 켜면 새 프레임부터 받는다. |
| LiDAR 끄기 | 비교의 레이더와 LiDAR–영상 대응을 끈다. 독립 LiDAR 근접 경고는 계속 평가하고 화면에 남긴다. |
| AI 끄기 | YOLO 추론과 선택 경량 모델 점수 계산을 중지하고 이전 검출을 지운다. 카메라·LiDAR가 켜져 있으면 센서 기준선을 볼 수 있다. |
| AI 켜기 | 로컬 YOLO 가중치로 현재 프레임을 추론한다. 경량 판단 모델을 설정한 경우 검증된 센서 짝의 후보에만 실험 점수를 표시한다. |
| LiDAR 거리 표시 | 반경을 1~5 m에서 조정한다. 기본 반경 3 m, 빨강 상한 0.5 m, 노랑 상한 1.5 m다. 경계값은 해당 색에 포함되며 선택 반경 밖의 점은 레이더에서 숨긴다. |
| 실측 LiDAR 위험 | 최근 스캔의 각 15° 구간에서 유효 광선 중 최근접 거리를 위 색상으로 표시한다. 유효 거리가 반경 밖이면 회색, 유효 반사가 없으면 빗금이다. 기존 근접 경고는 별도 흰 테두리와 경고 라벨로 유지한다. |

카메라·LiDAR·AI는 버튼으로 켜고 끄며 각 센서 패널은 크기를 유지한다. 스위치는 이 실행기의 공유 상태다. 접속 허용 PC에서 같은 페이지를 여러 탭으로 열면 동일 설정을 보며 카메라와 LiDAR의 ROS 취득은 계속된다. 거리 설정은 화면에만 적용된다. `/scan`과 영상이 원본으로 계속 수신되는지는 별도 Pi SSH 창에서 4절 D의 동시 수신 코드를 실행해 확인한다. AI 옵션을 주지 않으면 AI 스위치는 비활성 상태다.

### 5.4 YOLO와 경량 판단 모델

12-08에 배포한 모델은 14만 장 본학습의 Epoch 100 `last.pt`를 320px FP32 NCNN으로 내보낸 것이다. 원본 SHA-256은 `ea2c4fb87e57144c079694f73d816883177bcf4d695b3c051b0533783d2331d0`이다. Windows 저장소 루트에서 다룬다. 같은 결과가 이미 있으면 `export_manifest.json`의 원본 해시와 산출물을 확인한다. 새로 내보낼 때는 비어 있는 출력 폴더를 사용한다.

```powershell
Get-FileHash -LiteralPath .\weights\last.pt -Algorithm SHA256
.\.venv\Scripts\python.exe .\tools\export_edge_models.py --weights .\weights\last.pt `
  --out .\weights\yll_140k_epoch100 --imgsz 320 --formats ncnn
```

가중치와 산출물은 로컬에 보관한다. 처음 배치하거나 모델을 교체할 때 허용한 같은 LAN에서 NCNN 디렉터리 전체를 복사한다. 실행 중인 모델을 교체할 때는 [런북의 전경·백그라운드 종료 방법](../../docs/13_PI_WEEKEND_RUNBOOK.md#pi-ssh에서-올인원-실행)을 따른다. 다음은 12-08의 예시 주소다. Pi에 같은 폴더가 있으면 먼저 해시를 비교하고 일치하는 파일과 현재 실행을 재사용한다.

```powershell
$PiSsh = 'yll@192.168.43.180'
$Model = '.\weights\yll_140k_epoch100\last_320_ncnn_model'
ssh $PiSsh 'mkdir -p ~/yll-models/yll_140k_epoch100'
scp -r $Model "${PiSsh}:yll-models/yll_140k_epoch100/"
Get-ChildItem -LiteralPath $Model -File | Get-FileHash -Algorithm SHA256
ssh $PiSsh 'sha256sum ~/yll-models/yll_140k_epoch100/last_320_ncnn_model/*'
```

`metadata.yaml`, `model.ncnn.param`, `model.ncnn.bin`, `model_ncnn.py`의 파일별 해시를 대조한다. Pi의 `~/yll-edge-venv`는 기존 환경을 재사용한다. 신규 설치의 기본 절차는 프로젝트 루트에서 `sudo apt install python3-venv`를 실행하고 `bash tools/pi/setup_edge_env.sh "$HOME/yll-edge-venv"`를 호출하는 것이다. 이 스크립트의 편집 가능 설치에 필요한 `pyproject.toml`과 `README.md`도 Windows에서 `~/yll`로 복사한다.

12-08에는 `--without-pip`과 PyPA의 `pip.pyz`를 사용해 가상환경을 만들고 저장소에 고정된 패키지를 설치했다. `ensurepip`를 사용할 수 없고 `~/yll-edge-venv`가 아직 없을 때 사용할 수 있는 절차다. [PyPA 독립 실행형 pip](https://pip.pypa.io/en/stable/installation/#standalone-zip-application)

```bash
(
  set -eu
  cd "$HOME/yll"
  VENV="$HOME/yll-edge-venv"
  test ! -e "$VENV"
  python3 -m venv --without-pip "$VENV"
  pip_zip="$(mktemp --suffix=.pyz)"
  trap 'rm -f -- "$pip_zip"' EXIT
  curl --fail --silent --show-error --location \
    https://bootstrap.pypa.io/pip/pip.pyz --output "$pip_zip"
  "$VENV/bin/python" "$pip_zip" install \
    --index-url https://download.pytorch.org/whl/cpu \
    --extra-index-url https://pypi.org/simple \
    -r tools/pi/requirements-edge.txt
)
```

가상환경 준비 후 Humble 환경에서 ROS와 추론 모듈을 함께 확인한다.

```bash
cd "$HOME/yll"
source /opt/ros/humble/setup.bash
"$HOME/yll-edge-venv/bin/python" -c 'import rclpy, cv2, ultralytics, ncnn; print("ROS and YOLO imports OK")'
```

가상환경과 가중치 경로가 준비되면 [올인원 실행 명령](../../docs/13_PI_WEEKEND_RUNBOOK.md#pi-ssh에서-올인원-실행)을 따른다. 12-08에는 확인한 C1·U20CAM의 `/dev/.../by-id` 경로, 640×480 `v4l2_camera`, Pi `192.168.43.180`과 허용 PC `192.168.43.176`을 사용했다. 주소나 장치 경로가 달라지면 현재 값을 적용한다.

**정상 확인** 실행기는 AI OFF로 시작한다. LAN 대시보드에서 AI ON 시 `person`·`obstacle` 박스 2개가 나타나고 OFF 시 지워지는 것을 확인했다. 모델 ID는 `yolo26n:c8f81af626768dd3`였다. 같은 Pi의 별도 계측에서 전환 직전의 추론이 끝난 뒤 5초간 새 YOLO 호출 0회·카메라 프레임 11개·LiDAR 시각 갱신 10건과 정상 JPEG 응답을 확인했다. 정확도·지연·장시간 운용 시험은 §9에서 진행한다. [배포 작업 로그](../../PROJECT_STATUS.md#작업-로그)

경량 판단 모델을 시험하려면 위 명령에 `--decision-model`로 검증할 로컬 모델 JSON, `--calibration`으로 6.2절에서 검증한 강체 리그의 보정 기록, `--clock-offset-ns`로 6.3절에서 측정한 카메라 시각−LiDAR 시각(ns)을 함께 지정한다. 현재 지원 형식은 저장소의 로지스틱 회귀 v1 산출물이다. 점수는 실험값이며 안전 경고 해제나 미확정 거리 추정에 사용하지 않는다. 학습 중인 산출물의 형식과 특징 순서는 인계 시 확인한다.

## 6. 캘리브레이션

### 6.1 내부 보정과 독립 사진 확인

카메라가 실제로 쓸 640×480 캡처 모드를 유지한다. 조명을 확보하고, 초점을 고정할 수 있으면 보정과 이후 자세 시험에서 같은 초점을 사용한다. 체커보드를 평평하게 붙인 후 안쪽 교차점 수와 인쇄된 한 칸의 실제 길이를 잰다. 예를 들어 안쪽 교차점 8×6은 사각형 9×7 배열이다. 인쇄 후 자로 측정한 값을 사용한다.

센서 통합 실행기를 켜 둔 채 새 Pi SSH 창을 연다. `image_view` 또는 `camera_calibration`이 없다면 `sudo apt install ros-humble-image-view ros-humble-camera-calibration`으로 설치한다. `rig-v1`은 리그 버전이다. 재촬영에는 새 디렉터리를 사용한다. [Humble 이미지 저장 노드](https://github.com/ros-perception/image_pipeline/blob/humble/image_view/src/image_saver_node.cpp) · [Humble 체커보드 보정기](https://github.com/ros-perception/image_pipeline/blob/humble/camera_calibration/src/camera_calibration/calibrator.py)

```bash
source /opt/ros/humble/setup.bash
export ROS_DOMAIN_ID=35 ROS_LOCALHOST_ONLY=1
umask 077
mkdir -p "$HOME/yll-calibration"
mkdir "$HOME/yll-calibration/rig-v1" &&
  cd "$HOME/yll-calibration/rig-v1" &&
  ros2 run image_view image_saver --ros-args -r image:=/camera/image_raw \
    -p save_all_image:=false -p filename_format:='left-%04i.png'
```

다른 Pi SSH 창에서 같은 Humble 환경을 읽고 아래 서비스를 호출할 때마다 체커보드 사진을 한 장 저장한다. 보드를 멈춘 뒤 호출하고 이미지 저장 창의 `Saved image`를 확인한다. 프레임 중앙·모서리, 여러 거리, 좌우·상하 기울기를 포함해 서로 다른 포즈로 약 20장을 확보한다. 마지막 4장은 적합에 쓰지 않을 독립 확인용으로 의도적으로 다른 자세에서 촬영한다. 사진 저장 중에는 체커보드 위주의 장면을 사용한다.

```bash
source /opt/ros/humble/setup.bash
export ROS_DOMAIN_ID=35 ROS_LOCALHOST_ONLY=1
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
for photo, image in zip(photos[-4:], images[-4:], strict=True):
    error = calibrator.linear_error_from_image(image)
    print(photo, 'held-out linearity error px:', error)
    if error is None:
        raise SystemExit('독립 확인 사진에서 체커보드를 찾지 못했습니다.')
with Path('camera.yaml').open('x', encoding='utf-8') as output:
    output.write(calibrator.yaml())
PY
cat intrinsics.log
```

독립 사진의 오차와 원본을 검토하고 목표 측정 정확도와 비교한다. 적용할 때는 실행기를 종료하고 같은 카메라 모드로 다시 시작하면서 `--camera-info "$HOME/yll-calibration/rig-v1/camera.yaml"`을 추가한다. 다른 Pi SSH 창에서 `ros2 topic echo /camera/camera_info --once --qos-reliability best_effort`를 실행해 원본 해상도와 `k[0]`, `k[4]`의 양수 초점거리를 확인한다. 보정 YAML의 SHA-256, 인쇄 칸 크기, 해상도·초점과 독립 사진 오차를 기록한다.

#### 체커보드가 없을 때

- **프린터가 있으면 비대칭 원형 격자.** OpenCV의 A4 파일을 출력해 평평하고 무광인 판에 붙인다. 치수 입력에 원의 지름 대신 중심 간격을 쓴다. OpenCV 예시를 한 줄에 원 4개, 11줄이 되게 놓으면 `4 11`이고, 기본 피치는 인접 줄 사이의 수직 간격이다. 같은 줄의 중심 간격은 그 두 배다. 출력 뒤 실물을 잰다. 위 촬영 절차를 그대로 쓰고, 보정 코드에서 `Patterns`를 함께 가져와 `ChessboardInfo("acircles", cols, rows, pitch_m)`와 `MonoCalibrator(..., pattern=Patterns.ACircles)`를 지정한다. [OpenCV 인쇄 표적](https://docs.opencv.org/4.13.0/da/d0d/tutorial_camera_calibration_pattern.html) · [Humble 보정 코드](https://github.com/ros-perception/image_pipeline/blob/humble/camera_calibration/src/camera_calibration/calibrator.py)
- **프린터가 없으면 평평한 모니터에 표적을 표시해 예비 보정.** 기존 체커보드 코드로 먼저 시험하려면 OpenCV 체커보드 PNG를 가로세로 비율을 유지해 표시하고 실제 화면에서 칸 간격을 잰다. 카메라를 옮겨 거리와 기울기를 바꾸고 화면 반사·줄무늬·모아레가 보이는 사진은 제외한다. 결과는 예비 보정으로 기록하고 융합 검증에 쓰기 전에 독립 실물 표적으로 같은 초점·해상도에서 재검증한다. [OpenCV 체커보드 이미지](https://github.com/opencv/opencv/blob/4.x/doc/pattern.png) · [OpenCV 카메라 보정 절차](https://docs.opencv.org/4.5.4/d4/d94/tutorial_camera_calibration.html)
- **표적이 일부 가려지는 환경에서는 ChArUco.** 실측 사각형·마커 크기와 동일한 ArUco 사전을 지정한다. Pi의 Humble Python 환경에서 `cv2.aruco`의 ChArUco 보정 API를 확인하고 시작한다. [OpenCV ChArUco 보정](https://docs.opencv.org/4.5.4/da/d13/tutorial_aruco_calibration.html) · [Humble 보정기 옵션](https://github.com/ros-perception/image_pipeline/blob/humble/camera_calibration/src/camera_calibration/nodes/cameracalibrator.py)

##### 모니터 내부 보정

**Windows PowerShell**에서 패턴을 생성하고 브라우저에서 연다. 가로 10칸·세로 7칸이므로 안쪽 교차점은 `9 6`이다.

```powershell
$PatternPath = Join-Path $env:TEMP 'yll-monitor-pattern.html'
@'
<!doctype html>
<html lang="ko">
<meta charset="utf-8">
<title>YLL monitor pattern</title>
<style>
  body { margin: 0; height: 100vh; display: grid; place-items: center; background: #242424; }
  svg { display: block; width: min(92vw, 120vh); height: auto; }
</style>
<svg viewBox="0 0 12 9" shape-rendering="crispEdges" aria-label="9 by 6 inner corners">
  <defs>
    <pattern id="tiles" width="2" height="2" patternUnits="userSpaceOnUse">
      <path d="M0 0h1v1H0z M1 1h1v1H1z" fill="black"/>
    </pattern>
  </defs>
  <rect width="12" height="9" fill="white"/>
  <rect x="1" y="1" width="10" height="7" fill="url(#tiles)"/>
</svg>
</html>
'@ | Set-Content -LiteralPath $PatternPath -Encoding utf8
Start-Process -FilePath $PatternPath
```

`F11`로 전체화면에 놓고 여러 칸의 길이를 재서 칸 수로 나눈다. 가로·세로 간격이 같은지 확인하고 촬영 중 전체화면과 배율을 유지한다. 예를 들어 6칸이 150 mm이면 1칸은 0.025 m다. 카메라의 640×480 촬영 모드와 초점도 유지한다.

올인원 실행기는 **SSH A**에서 계속 실행한다. **SSH B**에서 6.1절의 패키지를 설치한 뒤 별도 폴더에서 저장 노드를 켠다.

```bash
source /opt/ros/humble/setup.bash
export ROS_DOMAIN_ID=35 ROS_LOCALHOST_ONLY=1
umask 077
mkdir -p "$HOME/yll-calibration"
mkdir "$HOME/yll-calibration/monitor-v1" &&
cd "$HOME/yll-calibration/monitor-v1" &&
ros2 run image_view image_saver --ros-args -r image:=/camera/image_raw \
  -p save_all_image:=false -p filename_format:='left-%04i.png'
```

**SSH C**에 지연 촬영 명령을 등록한다.

```bash
source /opt/ros/humble/setup.bash
export ROS_DOMAIN_ID=35 ROS_LOCALHOST_ONLY=1
snap() {
  sleep 8
  timeout 20s ros2 service call /save std_srvs/srv/Empty '{}'
}
snap
```

`snap` 직후 `Alt+Tab`으로 패턴에 돌아가 촬영할 때까지 카메라를 고정한다. **SSH B**에서 `Saved image`를 확인한다. 거리를 바꾸고 좌우·상하 각도를 달리하며 약 20장을 촬영한다. 마지막 4장은 계산에 쓰지 않을 오차 확인용으로 둔다.

SSH B의 저장 노드를 `Ctrl+C`로 끝낸 뒤 6.1절 Python 명령의 폴더를 `monitor-v1`로, 인자를 `9 6` 및 실측한 칸 길이(m)로 바꿔 실행한다. 마지막 4장의 오차를 확인하고, `--camera-info "$HOME/yll-calibration/monitor-v1/camera.yaml"`을 올인원 실행 명령에 추가해 `/camera/camera_info`를 확인한다. 공식 거리 융합 검증에는 같은 카메라 설정에서 독립 실물 표적을 사용한다.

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

**정상 확인** 홀드아웃의 거리별·방위별 픽셀 오차와 양의 깊이를 확인하고 투영이 표적 표면에 놓이는지 확인한다. 계산기가 가능한 변환을 한 개로 확정하기 어려우면 다른 방향과 거리의 표적을 더 수집한다. 허용 오차는 적용할 표적 크기와 허용 오연결을 기준으로 **홀드아웃을 보기 전에** 정하고 로그와 같이 남긴다. 그 기준과 물리 축 확인을 통과했을 때만 `--max-held-out-rms-px`에 사전 정의한 값을 넣어 새 출력 파일을 저장한다. 리그가 이동·분해되거나 카메라 해상도·초점이 변경되면 새 버전으로 검증한다. [YLL 좌표·보정 규칙](../../docs/03_SYSTEM_ARCHITECTURE.md#캘리브레이션)

### 6.3 시간 확인

같은 Pi에서 원본 헤더를 기록하고 시계 상태를 남긴다. ROS 메시지의 `LaserScan.header.stamp`는 첫 광선의 취득 시각으로 정의된다. SLAMTEC 드라이버 소스에는 스캔 수집 함수 호출 전의 Pi 시각이 헤더에 기록되고 수집 대기 길이로 `time_increment`가 계산된다. SDK의 각도 재정렬과 드라이버의 배열 역순 처리가 있으므로 실제 광선 순서와 `time_increment`를 확인한 경우에만 `stamp + i × time_increment`를 쓴다. Humble `v4l2_camera` 배포본은 영상 버퍼 수신 뒤 Pi 시각을 기록하므로 노출 시각과의 차이도 확인한다. 센서 원본 헤더, 수신, 처리 완료, 화면 표시 시각을 각각 기록한다. [LaserScan 메시지](https://docs.ros.org/en/humble/p/sensor_msgs/msg/LaserScan.html) · [SLAMTEC 구현](https://github.com/Slamtec/sllidar_ros2/blob/main/src/sllidar_node.cpp) · [Humble 카메라 배포본](https://github.com/ros2-gbp/ros2_v4l2_camera-release/blob/release/humble/v4l2_camera/0.6.2-1/src/v4l2_camera.cpp#L82-L106)

```bash
timedatectl status
timeout 10s ros2 topic echo /scan --once --field scan_time
timeout 10s ros2 topic echo /scan --once --field time_increment
timeout 10s ros2 topic echo /camera/image_raw --once --field header
```

초기 확인은 7절의 고정 장면에서 시작한다. 동적 시간 보정은 별도 `TIME_SWEEP_01` bag에 기록한다. 수직 표적을 영상에 표시한 선과 C1에서 선택한 동일 기준선에 걸쳐 좌→우·우→좌로 여러 번 천천히 통과시킨다. 재생에서 동일 통과 이벤트의 영상 헤더와 해당 광선의 추정 시각을 짝지어 `카메라 시각 - LiDAR 시각` 차이의 중앙값과 퍼짐, 반복 횟수를 기록한다. 반대 방향을 분리해서 비교한다. 대시보드 실행 시 `--calibration <rig.json>`으로 보정 버전을 기록할 수 있다. `--clock-offset-ns`는 검증된 외부 보정 외에 실측 오프셋과 광선 시각 순서까지 확인한 뒤에만 적용한다. 첫 세 장면에서는 이 인수를 빼고 각 센서를 개별 상태로 확인한다. [YLL 시간·QoS 규칙](../../docs/04_ROS2_YOLO_PIPELINE.md)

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

[현장 수집 체크리스트](../../checklists/FIELD_CAPTURE.md)를 보면서 세션별 기록과 이후 주석을 확인한다.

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

## 8. 카메라 자세와 동서남북 구현

InnoMaker가 공개한 U20CAM 영상 인터페이스에는 자세·자력계 출력이 문서화되어 있지 않다. 현재 장비의 첫 검증은 실내 기준 마커를 사용한다. 고정 마커의 자세를 독립 측량하면 보이는 구간에서 카메라 롤·피치·요와 절대 방위를 계산할 수 있다. 진북 기준을 확보하기 전에는 로컬 자세로 표시한다. [InnoMaker 카메라 사양](https://www.inno-maker.com/product/u20cam-1080p/) · [OpenCV 마커 검출](https://docs.opencv.org/4.x/d5/dae/tutorial_aruco_detection.html)

### 8.1 기준 마커와 자세 계산

1. 6.1절의 내부 보정과 같은 해상도·초점으로 원본 영상과 보정 정보를 받는다. Pi에서 아래 명령으로 OpenCV API를 확인한다. 설치본에 따라 `detectMarkers` 또는 `ArucoDetector`를 사용한다. 검출·좌표계·만료 로직은 ROS 없이 합성 모서리와 기록 영상으로 먼저 시험한다. [OpenCV 4.5.4 마커 검출](https://docs.opencv.org/4.5.4/d5/dae/tutorial_aruco_detection.html)

   ```bash
   python3 -c 'import cv2; a = getattr(cv2, "aruco", None); print(cv2.__version__, hasattr(a, "detectMarkers"), hasattr(a, "ArucoDetector"))'
   ```

2. 인쇄한 ArUco 마커 또는 보드를 평평한 판에 붙이고 변 길이, ID, 코너 순서, 설치 위치·자세를 기록한다. 실험실 수평·수직 기준을 먼저 잡는다. 진북을 표시하려면 지리 기준에서 확인한 진북 기준선과 측정법·불확도를 함께 기록한다. 카메라가 약속된 회전 범위에서 하나 이상의 등록 보드를 볼 수 있게 배치한다. 동서남북을 모두 시험할 때는 방향별 보드 또는 동일 기준계로 측량한 여러 보드를 사용한다.
3. 등록한 마커의 모든 모서리를 공통 기준계 XYZ에 넣는다. PnP로 `T_optical_from_reference`를 구하고 역변환하여 기준계에서 본 카메라 자세를 얻는다. 평면 표적에서 가능한 해가 여러 개면 깊이와 재투영 오차로 구분하고, 해를 구분할 수 없으면 미확정으로 표시한다. 독립 표적으로 해의 부호와 오차를 검증한다. [OpenCV PnP](https://docs.opencv.org/4.x/d5/d1f/calib3d_solvePnP.html)
4. 내부 출력은 `camera_link` 기준의 쿼터니언으로 유지한다. `camera_link`는 +X 전방·+Y 좌측·+Z 상방이고 `camera_optical_frame`은 +Z 전방·+X 우측·+Y 하방이다. 고정축 X/Y/Z 기준 롤·피치·요를 화면용 도 단위로 변환한다. ENU yaw는 동쪽에서 0°, 반시계 방향으로 증가한다. 광축을 ENU에 나타낸 `(E, N, U)`에서 나침반식 방위는 `(degrees(atan2(E, N)) + 360) % 360`이다. 북쪽 0°, 동쪽 90°, 남쪽 180°, 서쪽 270°다. 북 `[315°, 360°) ∪ [0°, 45°)`, 동 `[45°, 135°)`, 남 `[135°, 225°)`, 서 `[225°, 315°)`로 표시한다. 수평 투영이 너무 작으면 방위와 방향 문자를 미확정으로 표시한다. [ROS REP-103](https://www.ros.org/reps/rep-0103.html)

### 8.2 마커 지도와 단일 실행

`DICT_4X4_50`의 ID 0 마커를 흰 여백과 함께 인쇄한다. 필요하면 Pi에서 아래 명령으로 PNG를 만들고 PC에 복사해 인쇄한다. 인쇄 후 여백을 제외한 검은 바깥 사각형의 한 변을 잰다.

```bash
cd "$HOME/yll-calibration/rig-v1" &&
python3 - <<'PY'
import cv2

aruco = cv2.aruco
dictionary = aruco.getPredefinedDictionary(aruco.DICT_4X4_50)
draw = getattr(aruco, "generateImageMarker", None) or aruco.drawMarker
marker = draw(dictionary, 0, 480)
marker = cv2.copyMakeBorder(marker, 80, 80, 80, 80, cv2.BORDER_CONSTANT, value=255)
if not cv2.imwrite("marker-0.png", marker):
    raise SystemExit("마커 이미지를 저장할 수 없습니다.")
PY
```

아래 예시에서 로컬 축은 +X 전방·+Y 왼쪽·+Z 위다. 검은 사각형의 한 변은 0.12 m이고, 마커 중심은 전방 2.0 m·높이 1.0 m에 있다. 판의 위치·기울기와 인쇄된 변 길이로 같은 평면 위의 네 모서리 좌표를 계산한다. 모서리는 인쇄 방향 기준 왼쪽 위→오른쪽 위→오른쪽 아래→왼쪽 아래 순서이며 단위는 m다. 보드가 정면에 있으면 평면 자세가 모호해질 수 있으므로 각도를 달리한 등록 마커도 시야에 넣어 시험한다.

`~/yll-calibration/rig-v1/markers.yaml`에 아래 형식을 쓰고, 마커 좌표를 실측값으로 바꾼다. 오차·만료 수치는 초기 시험 설정이다. 진북과 수평을 측량한 경우에만 `reference: TRUE_NORTH`, `reference_frame: enu`를 쓰고 `reference_note`에 근거를 기록한다. 이 경우 +X 동·+Y 북·+Z 위다.

```yaml
reference: LOCAL
reference_frame: rig_room
reference_note: "수평과 수직을 맞춘 실험실 좌표. 아래 값은 예시."
camera_optical_frame: camera_optical_frame
dictionary: DICT_4X4_50
max_reprojection_error_px: 1.5
min_reprojection_error_gap_px: 0.2
min_horizontal_projection: 0.1
max_age_ms: 1200
markers:
  0:
    - [2.0, 0.06, 1.06]
    - [2.0, -0.06, 1.06]
    - [2.0, -0.06, 0.94]
    - [2.0, 0.06, 0.94]
```

기존 실행기를 종료하고 Pi SSH 창에서 실행한다. 같은 `camera.yaml`이 카메라 드라이버와 마커 자세 계산에 전달된다. 보정에 쓴 장치 경로와 영상 모드를 유지하고, 보정할 때 MJPG를 사용했다면 `--camera-driver usb_cam`도 넣는다. 기본 640×480과 다른 크기로 보정했다면 당시 `--image-size W H`를 지정한다.

```bash
source /opt/ros/humble/setup.bash &&
source "$HOME/yll_ros_ws/install/setup.bash" &&
python3 "$HOME/yll/tools/pi/run_sensors.py" /dev/ttyUSB0 /dev/video0 \
  --dashboard-bind 192.168.43.180 --allow-client 192.168.43.176 \
  --camera-info "$HOME/yll-calibration/rig-v1/camera.yaml" \
  --pose-map "$HOME/yll-calibration/rig-v1/markers.yaml"
```

대시보드에서 롤·피치·요, 기준 종류, 재투영 오차와 진북 기준 방위를 확인한다. 원본 프레임 ID·취득 시각, 계산 완료 시각, 보정 및 마커 지도 SHA-256, 쿼터니언은 `/api/live/frame`의 `camera_pose`에 있다. 자세와 JPEG는 같은 원본 영상에서 계산된다. 현재 기본 조회 및 처리 설정은 2 Hz다. 마커 시야 이탈·모호한 자세·유효 기간 초과 시 각도를 비우며, 로컬 기준이나 광축이 거의 수직인 경우 동서남북을 비운다.

카메라만 라이다에 대해 돌리는 자세 실험에서는 `--calibration`과 센서 짝 기반 `--decision-model` 옵션을 빼고 실행한다. 기존 고정 외부 변환은 상대 배치가 유지되는 강체 리그에만 적용된다. 상대 회전 중에도 융합하려면 별도로 검증한 시각별 변환이 필요하다.

### 8.3 연속 방위가 필요한 구간과 검증

마커가 사라지는 구간에서도 절대 방위를 요구한다면 카메라에 강체 고정한 자력계 포함 9축 IMU/AHRS를 후보로 검증한다. 장비 선택은 마커 방식의 가시 범위와 동작 시험을 보고 결정한다. IMU 시각과 카메라–IMU 축 정렬, 중력 기준, 경·연자성 보정, C1 회전 중 배선·금속에 의한 자력 간섭을 확인한다. 6축 자이로·가속도계의 yaw는 시작 방향 기준이며 장시간 누적 드리프트를 별도로 측정한다. 자북을 진북으로 바꿀 때는 `heading_true = (heading_magnetic + declination_deg + 360) % 360`을 사용한다. 동편각이 양수이며 위치·날짜·모델과 드라이버의 편각 적용 여부를 기록한다. [ROS REP-145](https://www.ros.org/reps/rep-0145.html) · [NOAA 자기 편각](https://www.ncei.noaa.gov/products/magnetic-declination)

| 검증 | 남길 결과 |
| --- | --- |
| 독립 방향·각도 지그 | 북·동·남·서, 359°→0° 경계, 중립과 ±각 롤·피치에서 부호 및 원형 방위 오차를 기록. 기준각과 그 불확도를 명시 |
| 이동 중 표시 | 천천히 연속 회전하며 갱신률, 유효율, 취득→화면 p50/p95와 정지·동작 오차 측정. 카메라 미리보기와 별도로 집계 |
| 고장·복원 | 마커 시야 이탈·가림, 광축 수직, 좌우 전환, 틀린 보정, 센서 분리·복원을 재현해 미확정과 새 값의 전환 확인. AHRS를 쓰면 자력 간섭도 시험 |

후속 성능 목표는 **유효한 구간에서 자세 표시 5 Hz 이상, 취득→브라우저 표시 p95 300 ms 이하**다. 현재 2 Hz 설정으로 기능 확인을 먼저 하고, 별도 주기·렌더링 튜닝과 Pi 실측으로 목표를 검증한다. 각도 오차 허용값은 기준 지그의 불확도를 확인한 뒤 시험 전에 등록한다. 측정한 정적·동적 원형 오차 p95·최대, 표본 수, 유효·가림 구간을 같이 남긴다. 시간차는 검증한 공통 시계나 입력과 화면을 한 번에 담는 외부 측정으로 확인한다.

## 9. 통합 시험과 AI 탑재 인계

아래 칸은 실측 로그를 보고 표시한다. 최소 10분 기준선(두 센서), 30분 동시 운용(두 센서·웹·가능한 자세 입력), 별도 짧은 녹화를 순서대로 실행한다. 시험 시간은 첫 현장 수락용 목표다. 웹만 켠 경우와 웹·자세·녹화를 겹친 경우의 수신율, 디스크, CPU·온도, 메모리, USB 재설정을 비교한다. 640×480에서 기준선을 확보한 뒤 1080p는 장치와 드라이버가 지원하는 모드로 별도 비교한다. 모드를 바꿔 채택할 때는 그 해상도·초점의 내부 보정을 확인한다.

각 시험의 시작·중간·종료 시점에 Pi에서 아래 스냅샷과 4절의 토픽 수신율을 남긴다. `thermal_zone0/temp`를 읽을 수 있으면 `type`과 함께 밀리도 단위 값을 기록한다. 커널 로그의 USB reset·disconnect·저전압 메시지와 센서 탈락 시각을 대조한다.

```bash
date -u
uptime
free -h
df -h "$HOME"
lsusb -t
if [ -r /sys/class/thermal/thermal_zone0/temp ]; then
  cat /sys/class/thermal/thermal_zone0/{type,temp}
fi
sudo journalctl -k --since '35 minutes ago' --no-pager
```

- [ ] **환경** Windows와 Pi를 핫스팟에 연결하고 TCP 22·SSH 키 접속 확인. Pi 재부팅 뒤 현재 IPv4로 재연결. OS·커널·Humble·Python·패키지·드라이버 커밋, ROS 도메인·localhost·시계 상태 기록.
- [ ] **센서** 안정 경로·카메라 모델·포맷·해상도·프레임 ID·QoS, 단독/동시 수신율과 취득 시각 확인. 원본 `/scan`, 영상·카메라 보정 정보 기록.
- [ ] **웹·실행기** 허용 PC의 `http://Pi-IP:8765/`, 비허용 단말 차단, 새 레이더·영상·자세 갱신 확인. 휴대폰으로도 표시할 경우 해당 기기에서 별도 확인. 단일 실행기 종료·재시작, 포트 충돌·센서 중단·오래된 입력 시험 기록.
- [ ] **보정과 방위** `camera.yaml`, 리그 변환과 독립 표적 결과, 시간 스윕 로그 및 검증 상태, 카메라 자세 기준·오차·실패 시험 첨부. 보정되지 않은 구간은 미확정으로 기록.
- [ ] **녹화** 세 정지 장면과 시간 스윕의 원본 bag·토픽별 개수·장면 주석·재생 확인. 자세 시험 데이터는 별도 세션에 두고 시험 기준 각도와 자세·보정 버전을 연결.
- [ ] **재현·인계** 커밋과 로컬 변경, 사용한 실행 명령, 배포 설정, 보정·로그 경로, 실패와 다음 작업을 [프로젝트 상태](../../PROJECT_STATUS.md)에 기록. 원본·화면 자료는 실험용 로컬 저장소에서 관리한다. [안전·데이터 보호](../../docs/07_RISKS_SAFETY_LICENSE.md)

[§5.4의 짧은 YOLO ON/OFF 동작 확인](#54-yolo와-경량-판단-모델) 이후, 장시간 AI 부하·지연은 위 무가중치 기준선을 확보한 뒤 별도 실행으로 비교한다. 모델의 종류, SHA-256, 분할 ID, 전처리·특징 순서, 버전, 임계값과 라이선스를 확인한다. 검증된 보정·시간 설정과 안전 규칙이 있는 범위에서만 융합 결과를 사용한다. 2D 스캔의 무반사나 자세 실패는 관측이 제한된 상태로 남긴다. [Colab 인계](../../docs/11_COLAB_HANDOFF.md) · [Pi 벤치마크](../../docs/06_PERFORMANCE_DEPLOYMENT.md) · [안전 불변식](../../AGENTS.md)

### 9.1 수직 사각지대 비교와 사업화 인계

스캔 평면을 가로지르는 표적, 평면 아래의 낮은 표적, 평면 위로 돌출된 표적, 장애물 없는 장면을 준비한다. 표적 위치·높이·가시 여부와 이벤트 시작·종료 시각을 따로 기록하고 같은 원본 센서 기록에 각 조건을 적용한다. 라이브 스위치는 그 자리에서 결과를 비교하는 데 쓰고, 정량 평가에서는 같은 장면·정답을 다시 재생한다.

| 조건 | 확인할 관측 |
| --- | --- |
| 카메라·LiDAR 켜짐, AI 꺼짐 | 원본 영상과 스캔, LiDAR 독립 근접 경고. 장애물 정답은 별도 기록 |
| 같은 두 센서에 YOLO 켜짐 | 같은 장면의 영상 박스와 검출 시점. 거리 없는 영상 단독 탐지를 미탐으로 바꾸지 않음 |
| YOLO와 경량 판단 모델 적용 | 보정·시간 게이트를 통과한 후보의 점수·가용률. 앞 조건과 함께 사각지대 미탐·오탐을 별도로 집계 |

사각지대와 평면 교차 표적을 나눠 이벤트 단위 재현율·미탐률, 오탐 건수, 첫 경고까지 걸린 시간, p95 지연, 미확정 비율을 남긴다. 판정 규칙과 기준값은 시험 전에 정의한다. 상업 적용 전에 장시간 장치 중단·복구와 지연, 실환경 조도·반사체 변화, 접근 제어와 촬영 데이터 보관, 모델과 학습 데이터의 배포 권리를 검증한다. 비공개 제품에 Ultralytics 소프트웨어·모델을 통합할 때는 배포 구조에 맞는 AGPL 의무 또는 Enterprise 라이선스 조건을 확인한다. [Ultralytics 라이선스](https://www.ultralytics.com/license) · [프로젝트 수락 기준](16_ACCEPTANCE_CRITERIA.md)

`Smartcart` 링크는 이전 실습 준비 중 공개 조회에서 내용을 확인할 수 없어 C1 실행값은 SLAMTEC 공식 launch를 따랐다. [이전 실습 참조](https://github.com/Protocol314/smartcart)
