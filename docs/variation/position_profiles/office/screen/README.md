# Office desk evidence and reproduction

The regular point list reached native success in 320/320 cold episodes. The close-device list reached it in 45/45. Their respective 90/90 and 15/15 groups met the predeclared threshold of two-thirds. Under a fixed layout, each case supplies one run to each group containing that case. Shared corners appear on both incident edges. The recorded groups keep the denominator for each stage, yaw and neighbour condition. [Point votes and groups](votes.json) · [Regular motion manifest](regular/short-actions.json) · [Close-neighbour motion manifest](near/short-actions.json)

| Device | Geometric maximum, X × Y in world mm | Area (mm²) | Final X × Y in world mm |
|---|---|---:|---|
| Laptop | [−120, −30] × [310, 390] | 7,200 | [−120, −55] × [310, 390] |
| Keyboard | [−240, −190] × [−270, −120] | 7,500 | [−240, −190] × [−270, −120] |
| Mouse | [−80, 120] × [−290, −120] | 34,000 | [−80, 120] × [−290, −120] |

The fit enumerates axis-aligned rectangles of certified whole 10 mm cells. Ties use the lexicographic order of integer `(xmin, ymin, xmax, ymax)`. The masks include the collision outlines, the moving lid, camera visibility and bounded arm reach across the yaw intervals. Neighbours were fixed at laptop (−85, 315), keyboard (−235, −105) and mouse (25, −195) mm, all at zero relative yaw. When testing final combinations, the fixed keyboard moved to (−235, −120) mm inside its rectangle. The API also checks the full joint request. Two independent geometry builds agreed on the eleven arrays and their decoded metadata. [Geometry, camera and yaw intervals](geometry.json) · [Coarse envelope](coarse.png) · [Final envelope and sampled centres](fine.png)

The initial 320-case worklist yielded zero exact matches to the pre-round ledger. The historical representative action sequence was cold-replayed at its original revision for trajectory design. Within this campaign, identical complete requests, seeds and command bytes carried forward as the bounds changed. A new final pass cold-replayed all 365 cases through the rectangular entry. [Initial worklist](short-worklist.json.gz) · [Historical baseline](receipts/archived-reference.json) · [Reuse counts and runtime versions](receipts/environment.json)

Five successive 5 mm changes moved the laptop upper X edge from −30 to −55 mm. The +30° outer corner repeatedly lost contact before the native open-and-hold event. The regular success counts were 318/320, 318/320, 319/320, 319/320 and 319/320 at −30, −35, −40, −45 and −50 mm. The −40 mm table also ran with the final neighbouring keyboard position. The archive includes the upper-edge failures, alternate rim contacts, inward controls, and the close-device Long failure and repair. At −55 mm the outer corner reached the opening event at control step 264 in the continuous episode. [Edge ledger and controls](history/insets.json) · [Original failure archive and hash](raw-archives.json)

| Hard layout | Pressure on the task | Lid open (s) | Enter complete (s) | Click and success (s) |
|---|---|---:|---:|---:|
| A · outer-lid | Laptop at its X/Y maximum, yaw +30° | 13.20 | 42.70 | 51.30 |
| B · far-keyboard | Far keyboard corner, yaw +30° | 9.20 | 42.60 | 55.80 |
| C · far-mouse | Mouse at (120, −120) mm and −30° | 9.20 | 38.70 | 50.30 |
| D · minimum-gap | Three rotated devices, closest outline gap 1.24 mm | 9.80 | 40.10 | 50.15 |

The four cold replays matched the source robot joint positions frame by frame. The archives contain 58 commanded channels, measured positions and velocities of both arms, device poses, device joints, contact readbacks, and the stage transitions. Each H.264 recording starts at reset and includes the final success frame. The native Long environment supports one scene. Two-environment GPU isolation was exercised on its three short-task entries. [Full layouts, films and hashes](long/manifest.json) · [Display page](../../../evidence/office_workspace/boundary-review/index.html) · [Independent audit](receipts/audit.txt) · [12 directional GPU checks](receipts/cuda-paired.json)

A checkout of the GitHub merge preview passed 11/11 commands on PairPC. Its four Long runs matched the accepted joint traces exactly. The checkout used 867/867 verified office mesh files and 76/76 verified robot asset files. The integration receipt lists the tested tree, commands and source changes since the A800 run. [Merge preview and asset checks](receipts/integration.json)

## Paired CPU and A800 replays

PairPC reached the native final stage in 4/4 episodes. Replaying each of the same 58-channel command streams in its own A800 PhysX CUDA scene reached that stage in 0/4. The four GPU runs ended in the laptop stage. Their maximum hinge openings were 84.23°, 68.13°, 68.13° and 45.00°. Each replay used the original seed, layout, one reset and the complete recorded command budget. Initial robot joint coordinates matched and the maximum initial device translation difference was below 0.00002 mm. The four videos on the display page show the CPU episodes. [Paired per-layout measurements and archive hash](receipts/long-cuda.json)

| Layout | PairPC success step | A800 job | A800 peak hinge angle | Scheduler receipt |
| --- | ---: | ---: | ---: | --- |
| outer-lid | 1026 | 165677 | 84.23° | Completed, exit 0:0, 5110 allocated shard-seconds |
| far-keyboard | 1116 | 165678 | 68.13° | Completed, exit 0:0, 6688 allocated shard-seconds |
| far-mouse | 1006 | 165679 | 68.13° | Native trace and SDK receipt returned. Controller record expired. |
| minimum-gap | 1003 | 165680 | 45.00° | Native trace and SDK receipt returned. Controller record expired. |

The raw archive contains the commands, native events, joint states, device motion and runtime receipts. It was opened and hashed on lyg0295 as `lyt`. The team can read the archive at `/mnt/ceph2/DexArena/position-variation-20261208/pr-43/cross-backend/office-long-cuda-raw.zip`. Its SHA-256 is `dfa4ca67487a1f5cb600f928be4f68729f679e16e831434c45f84335bd176e97`. The two jobs with expired controller entries have no verified exit code or allocation time in this report.

To reproduce a GPU run on the tested Slurm installation, submit from the retained office run directory under the same account. Replace `outer-lid` with any layout ID in the table. Each submission creates a separate output directory keyed by its job ID.

```bash
cd /data/home/lyt/variation-20261208-run/office-long-cuda
sbatch -p a800 --gres=gpu:0 --cpus-per-task=2 --mem=8G --time=04:00:00 \
  --output="$PWD/output/%j.log" ../office-merge-fc5fea30/gpu_task.sh \
  office "$PWD/replay_one.py" "$PWD" outer-lid
```

## Commands

Run from the root of the office PR checkout with the matching Sharpa assets, ManiSkill and SAPIEN. The archived environment records the CPU binding, A800 SDK digest, source-file hashes, and the head and base observed before publication. Geometry rebuilds can be directed to a separate folder. The two short manifests contain one fixed tape per complete layout. Replace `--all` with `--case ID` to replay any row from the votes.

```bash
# Run where team storage is mounted, or add --archive-dir /path/to/pr-43.
python -m tools.variation.position_profiles.verify_office_evidence
python -m tools.variation.position_profiles.office_screen --output replay/geometry --mask replay/geometry/office_screen.npz
python -m tools.variation.position_profiles.office_figures --output replay/maps
python -m tools.variation.position_profiles.office_replay --all --output replay/regular
python -m tools.variation.position_profiles.office_replay --manifest docs/variation/position_profiles/office/screen/near/short-actions.json --all --output replay/near
python -m tools.variation.position_profiles.office_long_replay --output replay/long --video
python -m tools.variation.position_profiles.verify_sampling office replay/sampling.json
python -m tools.variation.position_profiles.verify_flat_state office replay/flat-state.json
python -m tools.variation.position_profiles.verify_office_rows replay/paired-gpu.json
python -m unittest discover -s tests -p 'test_office*.py'
```

The sampling command covers the three short entries in both profiles, including a partial wide request. The flat-state cases exercise complete, physical-only and malformed inputs. Run the final positional row check inside an allocated GPU job with the indexed SAPIEN binding. Job 165649 used one A800 shard for 197 s and exited 0 on its first submission. [Sampling readbacks](receipts/sampling.json) · [Flat-state readbacks](receipts/flat-state.json) · [Family unit tests](receipts/office-unit.txt) · [Runtime and source hashes](receipts/environment.json) · [Asset inventories](../verification/assets.json)

The five raw ZIP files reside in `/mnt/ceph2/DexArena/position-variation-20261208/pr-43` on lyg0295. The `receipts/` directory contains OpenLaptop, TypeKeys, ClickMouse and the close-neighbour runs. The `history/` directory contains edge failures and repairs. Each cold receipt gives the requested and measured reset, per-step native events, first success, contacts and terminal device states. The storage group is `cephusers`. The recorded server-side hashes came from reads under `lyt`. [File names, sizes and hashes](raw-archives.json)

To audit from a machine without the project mount, copy the two subdirectories using the SSH alias for your project login and pass their local parent directory to the verifier. The short and Long simulation commands above can run from the checkout alone.

```bash
mkdir -p replay/office-archives
rsync -rt lyt@lyg0295:/mnt/ceph2/DexArena/position-variation-20261208/pr-43/{receipts,history} replay/office-archives/
python -m tools.variation.position_profiles.verify_office_evidence --archive-dir replay/office-archives
```
