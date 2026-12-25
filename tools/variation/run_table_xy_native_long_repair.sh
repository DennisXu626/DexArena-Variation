#!/bin/bash
#SBATCH --export=NONE
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=1
#SBATCH --time=00:15:00
#SBATCH --job-name=table-xy-native-long
#SBATCH --output=/data/home/pb/table-xy-20261204-v1/native-long-%j.out
set -euo pipefail
cd /data/home/pb/table-xy-20261204-v1
export PYTHONPATH="$PWD:$PWD/tools/variation" OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export ROBOCASA_ASSET_DIR=/mnt/ceph2/DexArena/assets/task_object_meshes/MealPreparation_Assets/robocasa
export TMPDIR="$PWD/tmp-$SLURM_JOB_ID"
mkdir -p "$TMPDIR"
PY=/mnt/ceph2/wj/miniconda/envs/ms3/bin/python
OBJECT=$1
PICK=$2
LONG=$3
OUT="$PWD/native-long-$OBJECT-results-$SLURM_JOB_ID"
mkdir -p "$OUT"
reports=(--report "$LONG/report.json")
for source in source_01615171e49cf20 source_e5de42451e469ee source_bc8da331be52582; do
    LEFT=$("$PY" -B tools/variation/table_xy_unresolved_plan.py --plan "validation-plans/$OBJECT.json" --stage long "${reports[@]}" --output "$OUT/left.json")
    if [[ "$LEFT" == 0 ]]; then break; fi
    "$PY" -B tools/variation/retarget_table_xy_v9.py --stage dump --plan native-dump-plan.json --demo-source "$source" --object-progress --rigid-dump-frame --pour-progress --output "$OUT/$source/dump"
    "$PY" -B tools/variation/check_table_xy_long.py --pick-root "$PICK" --dump-root "$OUT/$source/dump" --plan "$OUT/left.json" --output "$OUT/$source/long"
    reports+=(--report "$OUT/$source/long/report.json")
done
