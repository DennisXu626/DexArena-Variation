#!/bin/bash
#SBATCH --export=NONE
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=1
#SBATCH --time=00:12:00
#SBATCH --job-name=table-xy-slow-pick
#SBATCH --output=/data/home/pb/table-xy-20261204-v1/slow-pick-%j.out
set -euo pipefail
cd /data/home/pb/table-xy-20261204-v1
export PYTHONPATH="$PWD:$PWD/tools/variation" OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export ROBOCASA_ASSET_DIR=/mnt/ceph2/DexArena/assets/task_object_meshes/MealPreparation_Assets/robocasa
export TMPDIR="$PWD/tmp-$SLURM_JOB_ID"
mkdir -p "$TMPDIR"
for scale in 0 0.5; do
    /mnt/ceph2/wj/miniconda/envs/ms3/bin/python -B tools/variation/compose_table_xy_pick.py --plan slow-pick-plan.json --repeat 2 --tracking-scale "$scale" --output "$PWD/slow-pick-results-$SLURM_JOB_ID/scale_$scale"
done
