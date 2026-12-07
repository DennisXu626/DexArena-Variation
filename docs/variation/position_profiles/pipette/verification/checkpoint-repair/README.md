# Pipette Transfer checkpoint repair

Source `6f88b83c8df2ae63daf74cfc58cd078334e55a3b` on main `00cc8e0469207afa03e49981fa65aa5cb2d144fe`. The previous PR head was `285a46b797f22c5d2208c5c811e61b8781d12827`. The following measurements use the repaired source. [Environment, commands, source hashes and Slurm accounting](receipt.json)

The original review recorded the failing inputs and their native readbacks at the previous PR head. [Before repair](before.json)

## Results

Both profiles accept the parked donor after the 597th aspiration action. The receiver starts at step 0 in stage 1 with second press and success false. A controlled physical press over the tube advances the donor to stage 3 by step 599. The same transfer then refuses the donor and preserves the receiver. [Rectangular](phase-rectangular.json) · [Wide](phase-wide.json)

- 8 Windows stage, profile and observation combinations accepted the same observation returned by Gym and its checkpoint. For each combination, four malformed requests were rejected before mutation. Two injected interruptions after a real native write exercised recovery. State, clock, observation, records and profile stream were checked. [Per-case errors and preservation](windows-inputs.json)
- 16 native and legacy state controls and 25 family unit tests passed. [Flat-state readbacks](flat.json) · [Unit commands](units.json)
- 48 three-scene CUDA cases restored rows 0 and 2 in both caller orders. The held row had zero observed changes. The largest physical-channel difference was 1.19e-07. [Per-row readbacks](cuda-rows.json)
- 336 position requests were accepted and 6 were refused as expected. [Compressed point ledger](points.csv.gz) · [Measured geometry](geometry.json)

The Windows bulk check uses independent producer and consumer processes. Physics-only scene construction retains the SAPIEN material context on Windows. The CUDA job used one A800 allocation, serial across all four families. Geometry files observed on each host have individual digests. [Asset inventories](assets.json)

The earlier action and rendering receipts retain their original revisions. Manual teleoperation remains paused. [Historical campaign](../restore/README.md)
