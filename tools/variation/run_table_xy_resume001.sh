#!/bin/bash
#SBATCH --export=NONE
#SBATCH --cpus-per-task=1
#SBATCH --time=00:10:00
#SBATCH --job-name=table-xy-resume001
#SBATCH --output=/data/home/pb/table-xy-20261204-v1/resume001-%j.out
# Submit with --gres=gpu:<fresh Monica-confirmed index>.
set -euo pipefail
cd /data/home/pb/table-xy-20261204-v1
export PYTHONPATH="$PWD:$PWD/tools/variation" OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export ROBOCASA_ASSET_DIR=/mnt/ceph2/DexArena/assets/task_object_meshes/MealPreparation_Assets/robocasa
export TMPDIR="$PWD/tmp-$SLURM_JOB_ID"
mkdir -p "$TMPDIR"
PY=/mnt/ceph2/wj/miniconda/envs/ms3/bin/python
OUT="$PWD/resume001-results-$SLURM_JOB_ID"
"$PY" -B tools/variation/retarget_table_xy_v9.py --stage pick --plan resume-001-20261205.json --demo-index 10 --object-progress --output "$OUT/pick"
"$PY" -B tools/variation/check_table_xy_long_v2.py --pick-root "$OUT/pick" --dump-root validation-joint-results-155387/dump --plan resume-001-20261205.json --adapt-dump-start --output "$OUT/long"
