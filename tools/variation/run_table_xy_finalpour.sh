#!/bin/bash
#SBATCH --export=NONE
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=1
#SBATCH --time=00:10:00
#SBATCH --job-name=table-xy-finalpour
#SBATCH --output=/data/home/pb/table-xy-20261204-v1/finalpour-%j.out
set -euo pipefail
cd /data/home/pb/table-xy-20261204-v1
export PYTHONPATH="$PWD:$PWD/tools/variation" OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export ROBOCASA_ASSET_DIR=/mnt/ceph2/DexArena/assets/task_object_meshes/MealPreparation_Assets/robocasa
export TMPDIR="$PWD/tmp-$SLURM_JOB_ID"
mkdir -p "$TMPDIR"
PY=/mnt/ceph2/wj/miniconda/envs/ms3/bin/python
OUT="$PWD/finalpour-results-$SLURM_JOB_ID"
mkdir -p "$OUT"
reports=()
for path in orders-results-157280/long_*/report.json; do if [[ -f "$path" ]]; then reports+=(--report "$path"); fi; done
for source in source_01615171e49cf20 source_e5de42451e469ee source_bc8da331be52582; do
    LEFT=$("$PY" tools/variation/table_xy_unresolved_plan.py --plan joint-018-plan.json --stage long "${reports[@]}" --output "$OUT/left.json")
    if [[ "$LEFT" == 0 ]]; then break; fi
    "$PY" tools/variation/check_table_xy_long_v2.py --pick-root orders-results-157280/pick_2,0,1 --dump-root "joint-newpour-results-157279/$source/dump" --plan "$OUT/left.json" --adapt-dump-start --output "$OUT/long_$source"
    reports+=(--report "$OUT/long_$source/report.json")
done
