#!/bin/bash
#SBATCH --export=NONE
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=1
#SBATCH --time=00:15:00
#SBATCH --job-name=table-xy-pour-repair
#SBATCH --output=/data/home/pb/table-xy-20261204-v1/pour-repair-%j.out
set -euo pipefail
cd /data/home/pb/table-xy-20261204-v1
export PYTHONPATH="$PWD:$PWD/tools/variation" OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export ROBOCASA_ASSET_DIR=/mnt/ceph2/DexArena/assets/task_object_meshes/MealPreparation_Assets/robocasa
export TMPDIR="$PWD/tmp-$SLURM_JOB_ID"
mkdir -p "$TMPDIR"
PY=/mnt/ceph2/wj/miniconda/envs/ms3/bin/python
OUT="$PWD/pour-repair-results-$SLURM_JOB_ID"
"$PY" -B tools/variation/retarget_table_xy_v3.py --stage dump --plan near-plan.json --object-progress --rigid-dump-frame --pour-boost-deg 25 --pour-dwell 15 --output "$OUT/original_boost25"
"$PY" -B tools/variation/retarget_table_xy_v3.py --stage dump --plan near-plan.json --object-progress --rigid-dump-frame --pour-boost-deg 25 --pour-dwell 15 --demo-source source_53336f164580b18 --output "$OUT/ranked_boost25"
