#!/bin/bash
#SBATCH --export=NONE
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=1
#SBATCH --time=00:12:00
#SBATCH --job-name=table-xy-strong-pour
#SBATCH --output=/data/home/pb/table-xy-20261204-v1/strong-pour-%j.out
set -euo pipefail
cd /data/home/pb/table-xy-20261204-v1
export PYTHONPATH="$PWD:$PWD/tools/variation" OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export ROBOCASA_ASSET_DIR=/mnt/ceph2/DexArena/assets/task_object_meshes/MealPreparation_Assets/robocasa
export TMPDIR="$PWD/tmp-$SLURM_JOB_ID"
mkdir -p "$TMPDIR"
PY=/mnt/ceph2/wj/miniconda/envs/ms3/bin/python
OUT="$PWD/strong-pour-results-$SLURM_JOB_ID"
"$PY" -B tools/variation/retarget_table_xy_v7.py --stage dump --plan near-plan.json --demo-source source_d1c14dfb9aa5f92 --object-progress --rigid-dump-frame --pour-progress --output "$OUT/dump"
"$PY" -B tools/variation/check_table_xy_long.py --pick-root near-results-154612/pick --dump-root "$OUT/dump" --plan near-plan.json --output "$OUT/long"
