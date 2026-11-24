#!/usr/bin/env bash
# 라즈베리파이 4B (Ubuntu 22.04 arm64, Python 3.10)에 보드 추론용 가상환경을 **새로** 만든다.
# 시스템 Python 패키지, ROS 2 작업공간, 기존 가상환경은 건드리지 않는다. sudo를 쓰지 않는다.
# 사용: bash tools/pi/setup_edge_env.sh [새_venv_경로]    (기본: ~/yll-edge-venv)
# 필요: python3-venv (없으면 'python3 -m venv'가 실패한다. 설치 여부는 사용자가 판단)
# 상태: 미검증. 패키지 조합은 PC에서 aarch64/cp310 해석으로만 확인했다(tools/pi/requirements-edge.txt).
set -eu

REPO_DIR="$(cd "$(dirname "$0")/../.." && pwd)"
VENV="${1:-$HOME/yll-edge-venv}"

if [ -e "$VENV" ]; then
  echo "$VENV already exists; pass a new path (existing environments are never modified)" >&2
  exit 1
fi
python3 -c 'import sys; assert sys.version_info[:2] == (3, 10), sys.version' || {
  echo "requirements-edge.txt is pinned for Python 3.10 (Ubuntu 22.04). Re-lock for other versions." >&2
  exit 1
}

python3 -m venv "$VENV"
"$VENV/bin/python" -m pip install --upgrade pip
"$VENV/bin/pip" install \
  --index-url https://download.pytorch.org/whl/cpu \
  --extra-index-url https://pypi.org/simple \
  -r "$REPO_DIR/tools/pi/requirements-edge.txt"
"$VENV/bin/pip" install --no-deps -e "$REPO_DIR"

"$VENV/bin/python" - <<'PY'
import platform, torch, ultralytics, ncnn, onnxruntime, cv2, yll
print("python", platform.python_version(), platform.machine())
print("torch", torch.__version__, "| ultralytics", ultralytics.__version__)
print("ncnn", ncnn.__version__, "| onnxruntime", onnxruntime.__version__, "| opencv", cv2.__version__)
print("yll", yll.__version__)
PY
echo "ok: $VENV  (다음: bash tools/pi/bench_edge.sh $VENV)"
