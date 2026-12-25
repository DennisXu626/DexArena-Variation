#!/bin/bash
#SBATCH --export=NONE
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=1
#SBATCH --time=00:35:00
#SBATCH --job-name=table-xy-joint-nextrefs
#SBATCH --output=/data/home/pb/table-xy-20261204-v1/joint-nextrefs-%j.out
set -euo pipefail
cd /data/home/pb/table-xy-20261204-v1
export PYTHONPATH="$PWD:$PWD/tools/variation" OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export ROBOCASA_ASSET_DIR=/mnt/ceph2/DexArena/assets/task_object_meshes/MealPreparation_Assets/robocasa
export TMPDIR="$PWD/tmp-$SLURM_JOB_ID"
mkdir -p "$TMPDIR"
PY=/mnt/ceph2/wj/miniconda/envs/ms3/bin/python
OUT="$PWD/joint-nextrefs-results-$SLURM_JOB_ID"
mkdir -p "$OUT"
reports=(--report measured-results-157277/long/report.json --report resume001-results-157276/long/report.json)
for index in 10 11 12; do
    LEFT=$("$PY" tools/variation/table_xy_unresolved_plan.py --plan joint-four-plan.json --stage long "${reports[@]}" --output "$OUT/left.json")
    if [[ "$LEFT" == 0 ]]; then break; fi
    "$PY" -B tools/variation/retarget_table_xy_v9.py --stage pick --plan "$OUT/left.json" --demo-index "$index" --object-progress --output "$OUT/pick_$index"
    "$PY" -B tools/variation/check_table_xy_long_v2.py --pick-root "$OUT/pick_$index" --dump-root validation-joint-results-155387/dump --plan "$OUT/left.json" --adapt-dump-start --output "$OUT/long_$index"
    reports+=(--report "$OUT/long_$index/report.json")
done
