#!/usr/bin/env bash
# 짧은 rosbag2 세션을 **새 디렉터리**에 기록한다. 기존 기록은 덮어쓰지 않는다.
# 사용: source /opt/ros/humble/setup.bash
#       bash tools/pi/record_session.sh <SESSION_ID> [출력_루트] [초]
#       TOPICS="/scan /camera/image_raw /camera/camera_info /tf_static" 로 토픽 변경 가능
# 이후 노트북/Pi에서: python3 tools/rosbag_to_session.py --bag <출력>/bag --session-id <ID> --out <세션_디렉터리>
# 상태: PC에서 모의 ros2로 종료 처리 확인, Pi 녹화 미검증.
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
if ! command -v ros2 >/dev/null 2>&1; then
  echo "ros2 not found: run 'source /opt/ros/humble/setup.bash' first" >&2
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

# QoS가 publisher와 맞지 않아 메시지가 안 들어오면 --qos-profile-overrides-path 를 쓴다 (docs/04).
status=0
# shellcheck disable=SC2086
timeout --signal=INT "$SECONDS_TO_RECORD" ros2 bag record -o "$DIR/bag" $TOPICS || status=$?
# 124는 지정 시간이 끝나 SIGINT로 정상 종료를 요청한 경우다.
if [ "$status" -ne 0 ] && [ "$status" -ne 124 ]; then
  echo "recording failed (exit $status); see $DIR" >&2
  exit "$status"
fi
if [ ! -s "$DIR/bag/metadata.yaml" ]; then
  echo "recording incomplete: missing or empty $DIR/bag/metadata.yaml" >&2
  exit 1
fi

echo "recorded -> $DIR (meta.txt + bag/)"
echo "ros2 bag info $DIR/bag 에서 토픽별 메시지 수를 확인한다"
echo "다음: 세션 메타데이터(archive/docs/10_DATASET_AND_LABELING.md: 표적·거리·높이·조명)를 $DIR/annotation.txt 에 적는다"
