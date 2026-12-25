#!/bin/bash
#SBATCH --export=NONE
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=1
#SBATCH --time=00:15:00
#SBATCH --job-name=table-xy-bank-timing
#SBATCH --output=/data/home/pb/table-xy-20261204-v1/bank-timing-%j.out
set -euo pipefail
cd /data/home/pb/table-xy-20261204-v1
export PYTHONPATH="$PWD:$PWD/tools/variation" OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export ROBOCASA_ASSET_DIR=/mnt/ceph2/DexArena/assets/task_object_meshes/MealPreparation_Assets/robocasa
export TMPDIR="$PWD/tmp-$SLURM_JOB_ID"
mkdir -p "$TMPDIR"
PY=/mnt/ceph2/wj/miniconda/envs/ms3/bin/python
OUT="$PWD/bank-timing-results-$SLURM_JOB_ID"
"$PY" -B tools/variation/compose_table_xy_bank_pick_v5.py --plan joint-last-plan.json --banks fixed-debris_1-results-155523/pick debris2-last-results-155661/pick fixed-debris_3-results-155525/pick --output "$OUT/proposal"
"$PY" tools/variation/build_table_xy_action_bank.py --stage pick --plan validation-plans/joint.json --report bank-remaining-results-155816/pick/report.json --report "$OUT/proposal/report.json" --output "$OUT/pick"
reports=(--report validation-joint-results-155387/long/report.json --report fixed-joint-results-155717/long/report.json --report bank-remaining-results-155816/long/report.json)
for path in joint-pour-results-155869/*/long/report.json; do
    if [[ -f "$path" ]]; then reports+=(--report "$path"); fi
done
"$PY" tools/variation/table_xy_unresolved_plan.py --plan validation-plans/joint.json --stage long "${reports[@]}" --output "$OUT/long-left.json"
"$PY" -B tools/variation/check_table_xy_long_v2.py --pick-root "$OUT/pick" --dump-root validation-joint-results-155387/dump --plan "$OUT/long-left.json" --adapt-dump-start --output "$OUT/long"
