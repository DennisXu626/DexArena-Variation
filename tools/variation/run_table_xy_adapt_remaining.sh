#!/bin/bash
#SBATCH --export=NONE
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=1
#SBATCH --time=00:12:00
#SBATCH --job-name=table-xy-adapt-remaining
#SBATCH --output=/data/home/pb/table-xy-20261204-v1/adapt-remaining-%j.out
set -euo pipefail
cd /data/home/pb/table-xy-20261204-v1
export PYTHONPATH="$PWD:$PWD/tools/variation" OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export ROBOCASA_ASSET_DIR=/mnt/ceph2/DexArena/assets/task_object_meshes/MealPreparation_Assets/robocasa
export TMPDIR="$PWD/tmp-$SLURM_JOB_ID"
mkdir -p "$TMPDIR"
PY=/mnt/ceph2/wj/miniconda/envs/ms3/bin/python
OBJECT=$1; PICK=$2; DUMP=$3; shift 3
OUT="$PWD/adapt-$OBJECT-results-$SLURM_JOB_ID"
mkdir -p "$OUT"
reports=()
for path in "$@"; do reports+=(--report "$path/report.json"); done
"$PY" tools/variation/table_xy_unresolved_plan.py --plan "validation-plans/$OBJECT.json" --stage long "${reports[@]}" --output "$OUT/plan.json"
"$PY" -B tools/variation/check_table_xy_long_v2.py --pick-root "$PICK" --dump-root "$DUMP" --plan "$OUT/plan.json" --adapt-dump-start --output "$OUT/long"
