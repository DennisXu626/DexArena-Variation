#!/bin/bash
#SBATCH --export=NONE
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=1
#SBATCH --time=00:15:00
#SBATCH --job-name=table-xy-floor-flags
#SBATCH --output=/data/home/pb/table-xy-20261204-v1/floor-flags-%j.out
set -euo pipefail
cd /data/home/pb/table-xy-20261204-v1
export PYTHONPATH="$PWD:$PWD/tools/variation" OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export ROBOCASA_ASSET_DIR=/mnt/ceph2/DexArena/assets/task_object_meshes/MealPreparation_Assets/robocasa
export TMPDIR="$PWD/tmp-$SLURM_JOB_ID"
mkdir -p "$TMPDIR"
PY=/mnt/ceph2/wj/miniconda/envs/ms3/bin/python
OUT="$PWD/floor-flags-results-$SLURM_JOB_ID"
"$PY" tools/variation/check_table_xy_long_v2.py --pick-root validation-pan-results-155179/pick --dump-root validation-pan-results-155179/dump --plan floor-flags-pan-plan.json --adapt-dump-start --output "$OUT/pan"
"$PY" tools/variation/check_table_xy_long_v2.py --pick-root debris2-last-results-155661/pick --dump-root strong-pour-results-154794/dump --plan floor-flags-debris_2-plan.json --adapt-dump-start --output "$OUT/debris_2"
