#!/bin/bash
#SBATCH --export=NONE
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=1
#SBATCH --time=00:15:00
#SBATCH --job-name=table-xy-bank-joint
#SBATCH --output=/data/home/pb/table-xy-20261204-v1/bank-joint-%j.out
set -euo pipefail
cd /data/home/pb/table-xy-20261204-v1
export PYTHONPATH="$PWD:$PWD/tools/variation" OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export ROBOCASA_ASSET_DIR=/mnt/ceph2/DexArena/assets/task_object_meshes/MealPreparation_Assets/robocasa
export TMPDIR="$PWD/tmp-$SLURM_JOB_ID"
mkdir -p "$TMPDIR"
PY=/mnt/ceph2/wj/miniconda/envs/ms3/bin/python
OUT="$PWD/bank-joint-results-$SLURM_JOB_ID"
"$PY" -B tools/variation/compose_table_xy_bank_pick.py --plan joint-probe-plan.json --banks fixed-debris_1-results-155523/pick debris2-last-results-155661/pick fixed-debris_3-results-155525/pick --output "$OUT/pick"
"$PY" -B tools/variation/check_table_xy_long_v2.py --pick-root "$OUT/pick" --dump-root validation-joint-results-155387/dump --plan joint-probe-plan.json --adapt-dump-start --output "$OUT/long"
