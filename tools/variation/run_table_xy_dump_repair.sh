#!/bin/bash
#SBATCH --export=NONE
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=1
#SBATCH --time=00:15:00
#SBATCH --job-name=table-xy-dump-repair
#SBATCH --output=/data/home/pb/table-xy-20261204-v1/dump-repair-%j.out
set -euo pipefail
cd /data/home/pb/table-xy-20261204-v1
export PYTHONPATH="$PWD:$PWD/tools/variation" OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export ROBOCASA_ASSET_DIR=/mnt/ceph2/DexArena/assets/task_object_meshes/MealPreparation_Assets/robocasa
export TMPDIR="$PWD/tmp-$SLURM_JOB_ID"
mkdir -p "$TMPDIR"
PY=/mnt/ceph2/wj/miniconda/envs/ms3/bin/python
OUT="$PWD/dump-repair-results-$SLURM_JOB_ID"
mkdir -p "$OUT"
"$PY" -B tools/variation/rank_table_xy_dump_references.py --output "$OUT/ranking.json"
"$PY" -B tools/variation/retarget_table_xy_v2.py --stage dump --plan near-plan.json --object-progress --rigid-dump-frame --output "$OUT/original"
for index in 0 1; do
    SOURCE=$("$PY" -c 'import json,sys; print(json.load(open(sys.argv[1]))["candidates"][int(sys.argv[2])]["source"])' "$OUT/ranking.json" "$index")
    "$PY" -B tools/variation/retarget_table_xy_v2.py --stage dump --plan near-plan.json --object-progress --rigid-dump-frame --demo-source "$SOURCE" --output "$OUT/ranked_$index"
done
