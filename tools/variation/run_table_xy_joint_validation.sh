#!/bin/bash
#SBATCH --export=NONE
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=1
#SBATCH --time=00:40:00
#SBATCH --job-name=table-xy-joint
#SBATCH --output=/data/home/pb/table-xy-20261204-v1/joint-%j.out
set -euo pipefail
cd /data/home/pb/table-xy-20261204-v1
export PYTHONPATH="$PWD:$PWD/tools/variation" OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export ROBOCASA_ASSET_DIR=/mnt/ceph2/DexArena/assets/task_object_meshes/MealPreparation_Assets/robocasa
export TMPDIR="$PWD/tmp-$SLURM_JOB_ID"
mkdir -p "$TMPDIR"
PY=/mnt/ceph2/wj/miniconda/envs/ms3/bin/python
OBJECT=$1
PLAN="validation-plans/$OBJECT.json"
OUT="$PWD/validation-$OBJECT-results-$SLURM_JOB_ID"
mkdir -p "$OUT/inputs"
cp tools/variation/*table_xy*.py "$OUT/inputs/"
pick_reports=()
if [[ "$OBJECT" == pan || "$OBJECT" == bin ]]; then
    "$PY" -B tools/variation/retarget_table_xy_v4.py --stage pick --plan "$PLAN" --output "$OUT/pick_base"
else
    "$PY" -B tools/variation/retarget_table_xy_v9.py --stage pick --plan "$PLAN" --object-progress --output "$OUT/pick_base"
fi
pick_reports+=(--report "$OUT/pick_base/report.json")
for source in source_9564eb031ed2393 source_b5bfc4293a04e49; do
    if [[ "$OBJECT" == debris_* && "$source" == source_9564eb031ed2393 ]]; then continue; fi
    LEFT=$("$PY" -B tools/variation/table_xy_unresolved_plan.py --plan "$PLAN" --stage pick "${pick_reports[@]}" --output "$OUT/pick-left.json")
    if [[ "$LEFT" == 0 ]]; then break; fi
    "$PY" -B tools/variation/retarget_table_xy_v9.py --stage pick --plan "$OUT/pick-left.json" --demo-source "$source" --object-progress --output "$OUT/pick_$source"
    pick_reports+=(--report "$OUT/pick_$source/report.json")
done
"$PY" -B tools/variation/build_table_xy_action_bank.py --stage pick --plan "$PLAN" "${pick_reports[@]}" --output "$OUT/pick"
if [[ "$OBJECT" == pan || "$OBJECT" == bin || "$OBJECT" == joint ]]; then
    dump_reports=()
    for source in source_d1c14dfb9aa5f92 source_01615171e49cf20 source_e5de42451e469ee; do
        LEFT=$("$PY" -B tools/variation/table_xy_unresolved_plan.py --plan "$PLAN" --stage dump "${dump_reports[@]}" --output "$OUT/dump-left.json")
        if [[ "$LEFT" == 0 ]]; then break; fi
        "$PY" -B tools/variation/retarget_table_xy_v9.py --stage dump --plan "$OUT/dump-left.json" --demo-source "$source" --object-progress --rigid-dump-frame --pour-progress --output "$OUT/dump_$source"
        dump_reports+=(--report "$OUT/dump_$source/report.json")
    done
    "$PY" -B tools/variation/build_table_xy_action_bank.py --stage dump --plan "$PLAN" "${dump_reports[@]}" --output "$OUT/dump"
    DUMP="$OUT/dump"
else
    DUMP="$PWD/strong-pour-results-154794/dump"
fi
"$PY" -B tools/variation/check_table_xy_long.py --pick-root "$OUT/pick" --dump-root "$DUMP" --plan "$PLAN" --output "$OUT/long"
