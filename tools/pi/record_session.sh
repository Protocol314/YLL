#!/usr/bin/env bash
# 짧은 rosbag2 세션을 **새 디렉터리**에 기록한다. 기존 기록은 덮어쓰지 않는다.
# 사용: source /opt/ros/humble/setup.bash
#       bash tools/pi/record_session.sh <SESSION_ID> [출력_루트] [초]
#       TOPICS="/scan /camera/image_raw /camera/camera_info /tf_static" 로 토픽 변경 가능
# 이후 노트북/Pi에서: python3 tools/rosbag_to_session.py --bag <출력>/bag --session-id <ID> --out <세션_디렉터리>
# 상태: 미검증 (장비 미접근 상태에서 작성, PROJECT_STATUS 보류 항목)
set -eu

SESSION_ID="${1:?usage: record_session.sh <SESSION_ID> [OUT_ROOT] [SECONDS]}"
OUT_ROOT="${2:-data/recordings}"
SECONDS_TO_RECORD="${3:-20}"
TOPICS="${TOPICS:-/scan /camera/image_raw /camera/camera_info /tf_static}"
DIR="$OUT_ROOT/$SESSION_ID"

if [ -e "$DIR" ]; then
  echo "$DIR already exists; choose a new SESSION_ID (recordings are never overwritten)" >&2
  exit 1
fi
mkdir -p "$DIR"

{
  echo "session_id=$SESSION_ID"
  echo "recording_start_utc=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "host=$(hostname)"
  echo "topics=$TOPICS"
  echo "seconds=$SECONDS_TO_RECORD"
  for t in $TOPICS; do echo "--- ros2 topic info -v $t"; timeout 10 ros2 topic info -v "$t" || true; done
} >"$DIR/meta.txt" 2>&1

# QoS가 publisher와 맞지 않아 메시지가 안 들어오면 --qos-profile-overrides-path 를 쓴다 (docs/05).
# shellcheck disable=SC2086
timeout --signal=INT "$SECONDS_TO_RECORD" ros2 bag record -o "$DIR/bag" $TOPICS || true

echo "recorded -> $DIR (meta.txt + bag/)"
echo "다음: 세션 메타데이터(docs/10: 표적·거리·높이·조명)를 $DIR/annotation.txt 에 적는다"
