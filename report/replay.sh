#!/usr/bin/env bash
set -eo pipefail
export S_HOME="${S_HOME:-$HOME/sensor-study-20270102}"
export ROOT="$PWD"
export PATH="$HOME/.local/bin:$PATH"
export LD_LIBRARY_PATH="$S_HOME/mesa/usr/lib/x86_64-linux-gnu:${LD_LIBRARY_PATH:-}"
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMBA_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 LP_NUM_THREADS=1 PYOPENGL_PLATFORM=osmesa MUJOCO_GL=osmesa PYTHONDONTWRITEBYTECODE=1 SKILLBOOK_WORK="$S_HOME/Bench-Kit/cache"
cd "$S_HOME/Bench-Kit"

export MALLOC_ARENA_MAX=2 MALLOC_MMAP_THRESHOLD_=131072 MALLOC_TRIM_THRESHOLD_=131072
EXE=.venv/bin/python
case "$1" in M3L-*) EXE=env-m3l/bin/python;; esac
exec "$EXE" -u "$ROOT/report/admit.py" "$ROOT/report/replay.py" "$1" --check
