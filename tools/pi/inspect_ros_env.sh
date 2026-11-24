#!/usr/bin/env bash
# 라즈베리파이(ROS 2 Humble)의 현재 환경을 **읽기 전용**으로 기록한다.
# 기존 작업공간·launch·설정·서비스를 바꾸지 않는다. 출력 파일만 새로 만든다.
# 사용: source /opt/ros/humble/setup.bash  (드라이버는 평소처럼 다른 터미널에서 실행 중)
#       bash tools/pi/inspect_ros_env.sh [출력_디렉터리]
# 상태: 미검증 (장비 미접근 상태에서 작성, PROJECT_STATUS 보류 항목)
set -u

OUT_DIR="${1:-data/env_logs}"
SCAN_TOPIC="${SCAN_TOPIC:-/scan}"
mkdir -p "$OUT_DIR"
OUT="$OUT_DIR/ros_env_$(date -u +%Y%m%dT%H%M%SZ).txt"

if ! command -v ros2 >/dev/null 2>&1; then
  echo "ros2 not found: run 'source /opt/ros/humble/setup.bash' first" >&2
  exit 1
fi

section() { printf '\n===== %s =====\n' "$1"; }
{
  section "date (UTC)"; date -u
  section "uname"; uname -a
  section "os-release"; cat /etc/os-release
  section "ROS_DISTRO / RMW / DOMAIN"
  echo "ROS_DISTRO=${ROS_DISTRO:-unset} RMW_IMPLEMENTATION=${RMW_IMPLEMENTATION:-default} ROS_DOMAIN_ID=${ROS_DOMAIN_ID:-0}"
  section "ros2 topic list -t"; timeout 10 ros2 topic list -t
  section "ros2 topic info -v $SCAN_TOPIC  (publisher QoS)"; timeout 10 ros2 topic info -v "$SCAN_TOPIC"
  section "one $SCAN_TOPIC message (header, angle_*, time_increment, scan_time, range_*)"
  timeout 10 ros2 topic echo "$SCAN_TOPIC" --once
  section "ros2 topic hz $SCAN_TOPIC (about 10 s)"; timeout 12 ros2 topic hz "$SCAN_TOPIC"
  section "/tf_static (once)"; timeout 5 ros2 topic echo /tf_static --once
  section "ros2 node list"; timeout 10 ros2 node list
  section "chrony / timedatectl (clock sync)"
  (command -v chronyc >/dev/null && chronyc tracking) || timedatectl status
} >"$OUT" 2>&1

echo "wrote $OUT"
echo "확인할 것: frame_id, time_increment(0이면 광선별 시각 없음), scan_time, ranges 길이, QoS reliability"
