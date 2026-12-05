#!/bin/bash
#SBATCH --export=NONE
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=1
#SBATCH --time=00:20:00
#SBATCH --job-name=table-xy-coarse
#SBATCH --output=/data/home/pb/table-xy-20261204-v1/coarse-%j.out
set -euo pipefail
cd /data/home/pb/table-xy-20261204-v1
export PYTHONPATH="$PWD:$PWD/tools/variation" OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export ROBOCASA_ASSET_DIR=/mnt/ceph2/DexArena/assets/task_object_meshes/MealPreparation_Assets/robocasa
export TMPDIR="$PWD/tmp-$SLURM_JOB_ID"
mkdir -p "$TMPDIR"
PY=/mnt/ceph2/wj/miniconda/envs/ms3/bin/python
OBJECT=$1
OUT="$PWD/coarse-$OBJECT-results-$SLURM_JOB_ID"
mkdir -p "$OUT/inputs"
cp tools/variation/*table_xy*.py "$OUT/inputs/"
"$PY" -B tools/variation/retarget_table_xy_v4.py --stage pick --plan "coarse-plans/$OBJECT.json" --output "$OUT/pick"
if [[ "$OBJECT" == pan || "$OBJECT" == bin ]]; then
    "$PY" -B tools/variation/retarget_table_xy_v4.py --stage dump --plan "coarse-plans/$OBJECT.json" --demo-source source_711e98d9b6bf6a5 --object-progress --rigid-dump-frame --pour-progress --output "$OUT/dump"
fi
