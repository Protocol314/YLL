#!/usr/bin/env bash
# 라즈베리파이에서 YOLO26n NCNN/ONNX를 입력 320·640으로 재고, PC 결과(.pt)와 검출 일치를 확인한다.
# 사전 준비 (PC → Pi 복사):
#   weights/edge/          (tools/export_edge_models.py 출력)
#   bus.jpg                (PC 측정과 같은 이미지; ultralytics 예제 이미지)
# 사용: bash tools/pi/bench_edge.sh [venv_경로] [반복_횟수]
# 결과: results/bench/pi_<host>_<UTC>/*.json  (기존 결과 덮어쓰지 않음)
# 측정 중에는 다른 무거운 작업을 멈추고, 전원·냉각 상태를 기록한다(쓰로틀링이 결과를 바꾼다).
# 상태: 미검증
set -eu

REPO_DIR="$(cd "$(dirname "$0")/../.." && pwd)"
VENV="${1:-$HOME/yll-edge-venv}"
RUNS="${2:-50}"
PY="$VENV/bin/python"
REF_DIR="$REPO_DIR/results/summaries/bench/pc_cpu"
OUT_DIR="$REPO_DIR/results/bench/pi_$(hostname)_$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$OUT_DIR"

{
  echo "date_utc=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "model=$(tr -d '\0' </proc/device-tree/model 2>/dev/null || echo unknown)"
  (command -v vcgencmd >/dev/null && vcgencmd measure_temp && vcgencmd get_throttled) || echo "vcgencmd not available"
  echo "governor=$(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null || echo unknown)"
  free -m
} >"$OUT_DIR/device.txt" 2>&1

for SZ in 320 640; do
  for M in "yolo26n_${SZ}_ncnn_model" "yolo26n_${SZ}.onnx"; do
    "$PY" "$REPO_DIR/tools/bench_yolo.py" \
      --model "$REPO_DIR/weights/edge/$M" --imgsz "$SZ" --image "$REPO_DIR/bus.jpg" \
      --runs "$RUNS" --out "$OUT_DIR/${M}.json" --reference "$REF_DIR/pc_pt_${SZ}.json"
  done
done
echo "results -> $OUT_DIR  (요약을 results/summaries/bench/ 로 옮겨 커밋)"
