#!/bin/bash
#SBATCH --export=NONE
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=1
#SBATCH --time=00:15:00
#SBATCH --job-name=table-xy-robust-dump
#SBATCH --output=/data/home/pb/table-xy-20261204-v1/robust-dump-%j.out
set -euo pipefail
cd /data/home/pb/table-xy-20261204-v1
export PYTHONPATH="$PWD:$PWD/tools/variation" OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export ROBOCASA_ASSET_DIR=/mnt/ceph2/DexArena/assets/task_object_meshes/MealPreparation_Assets/robocasa
export TMPDIR="$PWD/tmp-$SLURM_JOB_ID"
mkdir -p "$TMPDIR"
/mnt/ceph2/wj/miniconda/envs/ms3/bin/python -B tools/variation/retarget_table_xy_v8.py --stage dump --plan "coarse-plans/$1.json" --demo-source source_d1c14dfb9aa5f92 --object-progress --rigid-dump-frame --pour-progress --output "$PWD/robust-dump-$1-results-$SLURM_JOB_ID"
