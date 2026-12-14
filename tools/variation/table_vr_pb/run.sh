#!/usr/bin/env bash
set -euo pipefail

tool_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
trial_root=$(cd -- "$tool_dir/../../.." && pwd)
role=${1:-}
if [[ $role == list || $role == show ]]; then
    shift
    exec python3 -B "$tool_dir/plan.py" "$@"
fi
case "$role" in
    check|teleop|mirror) ;;
    *) echo "Usage: run.sh {list|show|check|mirror|teleop} [--stage pick|dump|long --point ID]" >&2; exit 2 ;;
esac
cd "$trial_root"
python3 -B "$tool_dir/plan.py" --check >/dev/null
if [[ -f .local/teleop/workstation.env ]]; then
    source .local/teleop/workstation.env
fi
sim_python=${PB_SIM_PYTHON:?Set PB_SIM_PYTHON in .local/teleop/workstation.env}
export PYTHONDONTWRITEBYTECODE=1
export TMPDIR="$trial_root/.local/tmp"
export XDG_CACHE_HOME="$trial_root/.local/cache"
export MPLCONFIGDIR="$XDG_CACHE_HOME/matplotlib"
mkdir -p "$TMPDIR" "$XDG_CACHE_HOME"
gomp=$("$sim_python" -B -c "import glob, sysconfig; print(next(iter(glob.glob(sysconfig.get_path('purelib')+'/coacd.libs/libgomp*.so*')), ''))")
if [[ -n $gomp ]]; then
    export LD_PRELOAD="$gomp${LD_PRELOAD:+:$LD_PRELOAD}"
fi
if [[ $role == mirror && " $* " != *" --dry-run "* ]]; then
    exec bash "${PB_VRENV:?Set PB_VRENV for the mirror}" "$sim_python" -B -u "$tool_dir/trial.py" "$@"
fi
exec "$sim_python" -B -u "$tool_dir/trial.py" "$@"
