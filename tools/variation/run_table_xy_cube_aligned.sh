#!/bin/bash
#SBATCH --export=NONE
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=1
#SBATCH --time=00:20:00
#SBATCH --job-name=table-xy-cube-aligned
#SBATCH --output=/data/home/pb/table-xy-20261204-v1/cube-aligned-%j.out
set -euo pipefail
cd /data/home/pb/table-xy-20261204-v1
export PYTHONPATH="$PWD:$PWD/tools/variation" OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export ROBOCASA_ASSET_DIR=/mnt/ceph2/DexArena/assets/task_object_meshes/MealPreparation_Assets/robocasa
export TMPDIR="$PWD/tmp-$SLURM_JOB_ID"
mkdir -p "$TMPDIR"
PY=/mnt/ceph2/wj/miniconda/envs/ms3/bin/python
OUT="$PWD/cube-aligned-results-$SLURM_JOB_ID"
mkdir -p "$OUT"
reports=()
for order in 2,0,1 2,1,0 1,2,0; do
    LEFT=$("$PY" tools/variation/table_xy_unresolved_plan.py --plan joint-018-plan.json --stage long "${reports[@]}" --output "$OUT/left.json")
    if [[ "$LEFT" == 0 ]]; then break; fi
    "$PY" tools/variation/compose_table_xy_bank_pick_v10.py --plan "$OUT/left.json" --banks measured-results-157277/source1 measured-results-157277/source2 measured-results-157277/source3 --order "$order" --deposit-lift 0 --floor-slot-first --output "$OUT/pick_$order"
    "$PY" tools/variation/check_table_xy_long_v2.py --pick-root "$OUT/pick_$order" --dump-root validation-joint-results-155387/dump --plan "$OUT/left.json" --adapt-dump-start --output "$OUT/long_$order"
    reports+=(--report "$OUT/long_$order/report.json")
done
