# Table Cleaning XY tools

The reusable CLI tools configure explicit native resets, retarget controls,
validate continuous Pick-to-Dump, fit supported polygons and inset rectangles,
and independently verify finite evidence. Start with
`docs/variation/TABLE_XY_WORKFLOW.md` and the evidence README.

The `run_table_xy_*.sh` files are experiment job recipes tied to the recorded
server directory and input plans. They are not a standalone clean-checkout
launcher. Their `_vN.py` dependencies are immutable executed snapshots in the
raw metadata archive; they are intentionally distinct from the current reusable
Python tools. Use the archive to reproduce a historical run and its hashes.
`run_table_xy_floor_near.sh` now has its argument typo corrected; the original
failed 157284 recipe remains in the raw execution archive and is not evidence
of a completed rollout.

SAPIEN/assets/recordings and Slurm are external prerequisites. Read the
pair-slurm skill before resource submission. No random sampling policy, native
physics, task predicates, or robot configuration is changed by this tooling.

Monica cached authentication and occupancy parsing are documented in
`tools/monica/README.md`. Credentials and raw HTML never belong in Git.
