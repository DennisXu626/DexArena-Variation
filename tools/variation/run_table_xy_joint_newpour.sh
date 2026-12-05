#!/bin/bash
#SBATCH --export=NONE
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=1
#SBATCH --time=00:15:00
#SBATCH --job-name=table-xy-joint-newpour
#SBATCH --output=/data/home/pb/table-xy-20261204-v1/joint-newpour-%j.out
set -euo pipefail
cd /data/home/pb/table-xy-20261204-v1
export PYTHONPATH="$PWD:$PWD/tools/variation" OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export ROBOCASA_ASSET_DIR=/mnt/ceph2/DexArena/assets/task_object_meshes/MealPreparation_Assets/robocasa
export TMPDIR="$PWD/tmp-$SLURM_JOB_ID"
mkdir -p "$TMPDIR"
PY=/mnt/ceph2/wj/miniconda/envs/ms3/bin/python
OUT="$PWD/joint-newpour-results-$SLURM_JOB_ID"
mkdir -p "$OUT"
PLAN=joint-four-plan.json
reports=(--report measured-results-157277/long/report.json --report resume001-results-157276/long/report.json)
for path in joint-nextrefs-results-157278/long_*/report.json; do if [[ -f "$path" ]]; then reports+=(--report "$path"); fi; done
for source in source_01615171e49cf20 source_e5de42451e469ee source_bc8da331be52582; do
    LEFT=$("$PY" tools/variation/table_xy_unresolved_plan.py --plan "$PLAN" --stage long "${reports[@]}" --output "$OUT/left.json")
    if [[ "$LEFT" == 0 ]]; then break; fi
    "$PY" -B tools/variation/retarget_table_xy_v9.py --stage dump --plan "$OUT/left.json" --demo-source "$source" --object-progress --rigid-dump-frame --pour-progress --output "$OUT/$source/dump"
    "$PY" -B tools/variation/check_table_xy_long_v2.py --pick-root measured-results-157277/proposal --dump-root "$OUT/$source/dump" --plan "$OUT/left.json" --adapt-dump-start --output "$OUT/$source/long"
    reports+=(--report "$OUT/$source/long/report.json")
done
