# Furniture Assembly checkpoint repair

Source `85eb1b67d6b1a3b6206e9919b70a98985d40caba` on main `00cc8e0469207afa03e49981fa65aa5cb2d144fe`. The previous PR head was `e47380bd96a5ca8bde916df232f13e8cdd2cfc68`. The following measurements use the repaired source. [Environment, commands, source hashes and Slurm accounting](receipt.json)

The original review recorded the failing inputs and their native readbacks at the previous PR head. [Before repair](before.json)

## Results

The three stages are LayFlatPanel, InsertRail and FastenScrew. Both profiles also reran verified and raw handoffs, damaged checkpoints and continuation from a restored physical state. [Transfer controls](native-controls.json)

- 12 Windows stage, profile and observation combinations accepted the same observation returned by Gym and its checkpoint. For each combination, four malformed requests were rejected before mutation. Two injected interruptions after a real native write exercised recovery. State, clock, observation, records and profile stream were checked. [Per-case errors and preservation](windows-inputs.json)
- 18 native and legacy state controls and 57 family unit tests passed. [Flat-state readbacks](flat.json) · [Unit commands](units.json)
- 60 three-scene CUDA cases restored rows 0 and 2 in both caller orders. The held row had zero observed changes. The largest physical-channel difference was 1.19e-07. [Per-row readbacks](cuda-rows.json)
- 407 position requests were accepted and 8 were refused as expected. [Compressed point ledger](points.csv.gz) · [Measured geometry](geometry.json)

The Windows bulk check uses independent producer and consumer processes. Physics-only scene construction retains the SAPIEN material context on Windows. The CUDA job used one A800 allocation, serial across all four families. Geometry files observed on each host have individual digests. [Asset inventories](assets.json)

The earlier action and rendering receipts retain their original revisions. Manual teleoperation remains paused. [Historical campaign](../restore/README.md)
