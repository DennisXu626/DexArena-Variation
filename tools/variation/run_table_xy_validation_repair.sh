#!/bin/bash
#SBATCH --export=NONE
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=1
#SBATCH --time=00:25:00
#SBATCH --job-name=table-xy-fixed-point-repair
#SBATCH --output=/data/home/pb/table-xy-20261204-v1/fixed-repair-%j.out
set -euo pipefail
cd /data/home/pb/table-xy-20261204-v1
export PYTHONPATH="$PWD:$PWD/tools/variation" OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export ROBOCASA_ASSET_DIR=/mnt/ceph2/DexArena/assets/task_object_meshes/MealPreparation_Assets/robocasa
export TMPDIR="$PWD/tmp-$SLURM_JOB_ID"
mkdir -p "$TMPDIR"
PY=/mnt/ceph2/wj/miniconda/envs/ms3/bin/python
OBJECT=$1
BASE=$2
PLAN="validation-plans/$OBJECT.json"
OUT="$PWD/fixed-$OBJECT-results-$SLURM_JOB_ID"
mkdir -p "$OUT"
reports=()
for path in "$BASE"/pick_*/report.json; do if [[ -f "$path" ]]; then reports+=(--report "$path"); fi; done
if [[ "$OBJECT" == debris_2 ]]; then
    LEFT=$("$PY" -B tools/variation/table_xy_unresolved_plan.py --plan "$PLAN" --stage pick "${reports[@]}" --output "$OUT/left.json")
    if [[ "$LEFT" != 0 ]]; then
        "$PY" -B tools/variation/retarget_table_xy_v4.py --stage pick --plan "$OUT/left.json" --output "$OUT/pick_legacy"
        reports+=(--report "$OUT/pick_legacy/report.json")
    fi
fi
for index in 3 4; do
    LEFT=$("$PY" -B tools/variation/table_xy_unresolved_plan.py --plan "$PLAN" --stage pick "${reports[@]}" --output "$OUT/left.json")
    if [[ "$LEFT" == 0 ]]; then break; fi
    "$PY" -B tools/variation/retarget_table_xy_v9.py --stage pick --plan "$OUT/left.json" --demo-index "$index" --object-progress --output "$OUT/pick_index_$index"
    reports+=(--report "$OUT/pick_index_$index/report.json")
done
"$PY" -B tools/variation/build_table_xy_action_bank.py --stage pick --plan "$PLAN" "${reports[@]}" --output "$OUT/pick"
LEFT=$("$PY" -B tools/variation/table_xy_unresolved_plan.py --plan "$PLAN" --stage long --report "$BASE/long/report.json" --output "$OUT/long-left.json")
if [[ "$LEFT" != 0 ]]; then
    "$PY" -B tools/variation/check_table_xy_long.py --pick-root "$OUT/pick" --dump-root dump-repair-results-154670/ranked_1 --plan "$OUT/long-left.json" --output "$OUT/long"
fi
