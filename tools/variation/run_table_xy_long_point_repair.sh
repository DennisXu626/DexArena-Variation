#!/bin/bash
#SBATCH --export=NONE
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=1
#SBATCH --time=00:10:00
#SBATCH --job-name=table-xy-long-point
#SBATCH --output=/data/home/pb/table-xy-20261204-v1/long-point-%j.out
set -euo pipefail
cd /data/home/pb/table-xy-20261204-v1
export PYTHONPATH="$PWD:$PWD/tools/variation" OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export ROBOCASA_ASSET_DIR=/mnt/ceph2/DexArena/assets/task_object_meshes/MealPreparation_Assets/robocasa
export TMPDIR="$PWD/tmp-$SLURM_JOB_ID"
mkdir -p "$TMPDIR"
PY=/mnt/ceph2/wj/miniconda/envs/ms3/bin/python
OUT="$PWD/long-point-results-$SLURM_JOB_ID"
for source in source_bc8da331be52582 source_01615171e49cf20 source_e5de42451e469ee; do
    "$PY" -B tools/variation/retarget_table_xy_v8.py --stage dump --plan long-point-plan.json --demo-source "$source" --object-progress --rigid-dump-frame --pour-progress --output "$OUT/$source/dump"
    "$PY" -B tools/variation/check_table_xy_long.py --pick-root near-results-154612/pick --dump-root "$OUT/$source/dump" --plan long-point-plan.json --output "$OUT/$source/long"
done
