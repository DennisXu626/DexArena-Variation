#!/bin/bash
#SBATCH --export=NONE
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=1
#SBATCH --time=00:12:00
#SBATCH --job-name=table-xy-debris2-last
#SBATCH --output=/data/home/pb/table-xy-20261204-v1/debris2-last-%j.out
set -euo pipefail
cd /data/home/pb/table-xy-20261204-v1
export PYTHONPATH="$PWD:$PWD/tools/variation" OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export ROBOCASA_ASSET_DIR=/mnt/ceph2/DexArena/assets/task_object_meshes/MealPreparation_Assets/robocasa
export TMPDIR="$PWD/tmp-$SLURM_JOB_ID"
mkdir -p "$TMPDIR"
PY=/mnt/ceph2/wj/miniconda/envs/ms3/bin/python
OUT="$PWD/debris2-last-results-$SLURM_JOB_ID"
"$PY" -B tools/variation/retarget_table_xy_v5.py --stage pick --plan debris2-last-plan.json --object-progress --output "$OUT/single"
reports=()
for path in validation-debris_2-results-155182/pick_*/report.json fixed-debris_2-results-155524/pick_*/report.json "$OUT/single/report.json"; do
    if [[ -f "$path" ]]; then reports+=(--report "$path"); fi
done
"$PY" tools/variation/build_table_xy_action_bank.py --stage pick --plan validation-plans/debris_2.json "${reports[@]}" --output "$OUT/pick"
"$PY" tools/variation/table_xy_unresolved_plan.py --plan validation-plans/debris_2.json --stage long --report validation-debris_2-results-155182/long/report.json --report fixed-debris_2-results-155524/long/report.json --output "$OUT/long-plan.json"
"$PY" -B tools/variation/check_table_xy_long_v2.py --pick-root "$OUT/pick" --dump-root strong-pour-results-154794/dump --plan "$OUT/long-plan.json" --adapt-dump-start --output "$OUT/long"
