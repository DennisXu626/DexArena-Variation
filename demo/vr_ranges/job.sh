#!/bin/bash
#SBATCH --export=NONE
#SBATCH --gres=gpu:0
#SBATCH --cpus-per-task=2
#SBATCH --mem=24G
#SBATCH --time=01:00:00
#SBATCH --job-name=vr-range-demo
set -euo pipefail
cd /data/home/pb/vr-range-demo-20261214/run
export PYTHONPATH="/data/home/pb/vr-range-demo-20261214/deps:$PWD" OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export ROBOCASA_ASSET_DIR=/mnt/ceph2/DexArena/assets/task_object_meshes/MealPreparation_Assets/robocasa
export TMPDIR=/data/home/pb/vr-range-demo-20261214/tmp
mkdir -p "$TMPDIR"
printf 'JOB=%s GPU_INDEX=%s CUDA=%s\n' "$SLURM_JOB_ID" "$SLURM_JOB_GPUS" "$CUDA_VISIBLE_DEVICES"
/mnt/ceph2/wj/miniconda/envs/ms3/bin/python -B demo/vr_ranges/server.py --port 18773
