#!/usr/bin/env bash
# 라즈베리파이에서 YOLO26n NCNN/ONNX를 입력 320·640으로 재고, PC 결과(.pt)와 검출 일치를 확인한다.
# 사전 준비 (PC → Pi 복사):
#   data/bench/bus.jpg     (PC 측정과 같은 이미지; ultralytics 예제 이미지)
#   weights/edge/          (기본: 사전학습 모델)
#   weights/colab_yolo26n/edge/export_recovery_20261126T154412Z_833db5dd/ (colab)
# 사용: bash tools/pi/bench_edge.sh [venv_경로] [반복_횟수] [pretrained|colab]
# 결과: results/bench/pi_<host>_<UTC>/ 또는 results/bench/pi_colab_<host>_<UTC>/
# 측정 중에는 다른 무거운 작업을 멈추고, 전원·냉각 상태를 기록한다(쓰로틀링이 결과를 바꾼다).
# 상태: PC에서 명령과 경로 확인, Pi 추론 미검증.
set -eu

REPO_DIR="$(cd "$(dirname "$0")/../.." && pwd)"
VENV="${1:-$HOME/yll-edge-venv}"
RUNS="${2:-50}"
PY="$VENV/bin/python"
case "${3:-pretrained}" in
  pretrained)
    MODEL_DIR="$REPO_DIR/weights/edge"
    MODEL_PREFIX=yolo26n
    REF_DIR="$REPO_DIR/results/summaries/bench/pc_cpu"
    REF_PREFIX=pc_pt
    OUT_PREFIX=pi
    ;;
  colab)
    MODEL_DIR="$REPO_DIR/weights/colab_yolo26n/edge/export_recovery_20261126T154412Z_833db5dd"
    MODEL_PREFIX=best
    REF_DIR="$REPO_DIR/results/summaries/bench/colab_20261127"
    REF_PREFIX=pt
    OUT_PREFIX=pi_colab
    ;;
  *)
    echo "profile must be pretrained or colab" >&2
    exit 2
    ;;
esac

[[ "$RUNS" =~ ^[1-9][0-9]*$ ]] || { echo "runs must be a positive integer" >&2; exit 2; }
[ -x "$PY" ] || { echo "missing Python: $PY" >&2; exit 1; }
IMAGE="$REPO_DIR/data/bench/bus.jpg"
[ -f "$IMAGE" ] || IMAGE="$REPO_DIR/bus.jpg"
for input in "$IMAGE" "$REF_DIR/${REF_PREFIX}_320.json" "$REF_DIR/${REF_PREFIX}_640.json"; do
  [ -f "$input" ] || { echo "missing input: $input" >&2; exit 1; }
done
for SZ in 320 640; do
  for input in "$MODEL_DIR/${MODEL_PREFIX}_${SZ}_ncnn_model" "$MODEL_DIR/${MODEL_PREFIX}_${SZ}.onnx"; do
    [ -e "$input" ] || { echo "missing model: $input" >&2; exit 1; }
  done
done
OUT_DIR="$REPO_DIR/results/bench/${OUT_PREFIX}_$(hostname)_$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$REPO_DIR/results/bench"
mkdir "$OUT_DIR"

{
  echo "date_utc=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "model=$(tr -d '\0' </proc/device-tree/model 2>/dev/null || echo unknown)"
  (command -v vcgencmd >/dev/null && vcgencmd measure_temp && vcgencmd get_throttled) || echo "vcgencmd not available"
  echo "governor=$(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null || echo unknown)"
  free -m
} >"$OUT_DIR/device.txt" 2>&1

for SZ in 320 640; do
  for M in "${MODEL_PREFIX}_${SZ}_ncnn_model" "${MODEL_PREFIX}_${SZ}.onnx"; do
    "$PY" "$REPO_DIR/tools/bench_yolo.py" \
      --model "$MODEL_DIR/$M" --imgsz "$SZ" --image "$IMAGE" \
      --runs "$RUNS" --out "$OUT_DIR/${M}.json" --reference "$REF_DIR/${REF_PREFIX}_${SZ}.json"
  done
done
echo "results -> $OUT_DIR  (요약을 results/summaries/bench/ 로 옮겨 커밋)"
