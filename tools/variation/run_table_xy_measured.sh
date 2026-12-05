#!/bin/bash
#SBATCH --export=NONE
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=1
#SBATCH --time=00:20:00
#SBATCH --job-name=table-xy-measured
#SBATCH --output=/data/home/pb/table-xy-20261204-v1/measured-%j.out
set -euo pipefail
cd /data/home/pb/table-xy-20261204-v1
export PYTHONPATH="$PWD:$PWD/tools/variation" OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export ROBOCASA_ASSET_DIR=/mnt/ceph2/DexArena/assets/task_object_meshes/MealPreparation_Assets/robocasa
export TMPDIR="$PWD/tmp-$SLURM_JOB_ID"
mkdir -p "$TMPDIR"
PY=/mnt/ceph2/wj/miniconda/envs/ms3/bin/python
OUT="$PWD/measured-results-$SLURM_JOB_ID"
"$PY" tools/variation/measure_table_xy_bank_joints.py --bank fixed-debris_1-results-155523/pick --joint-plan joint-four-plan.json --object-index 0 --output "$OUT/source1"
"$PY" tools/variation/measure_table_xy_bank_joints.py --bank debris2-last-results-155661/pick --joint-plan joint-four-plan.json --object-index 1 --output "$OUT/source2"
"$PY" tools/variation/measure_table_xy_bank_joints.py --bank fixed-debris_3-results-155525/pick --joint-plan joint-four-plan.json --object-index 2 --output "$OUT/source3"
"$PY" tools/variation/compose_table_xy_bank_pick_v6.py --plan joint-four-plan.json --banks "$OUT/source1" "$OUT/source2" "$OUT/source3" --output "$OUT/proposal"
"$PY" tools/variation/check_table_xy_long_v2.py --pick-root "$OUT/proposal" --dump-root validation-joint-results-155387/dump --plan joint-four-plan.json --adapt-dump-start --output "$OUT/long"
