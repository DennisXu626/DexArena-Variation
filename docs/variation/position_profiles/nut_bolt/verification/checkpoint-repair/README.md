# Nut & Bolt checkpoint repair

Source `597b8599e42d84994cce2b5e2b688c99246cb7a5` on main `00cc8e0469207afa03e49981fa65aa5cb2d144fe`. The previous PR head was `ab12c0cbacc945f70f92f7d5b5cc09e176d2c1f9`. The following measurements use the repaired source. [Environment, commands, source hashes and Slurm accounting](receipt.json)

The original review recorded the failing inputs and their native readbacks at the previous PR head. [Before repair](before.json)

## Results

PickBolt, SeatNut and TurnNut exercised complete and physical-only states and the legacy 19-, 20- and 22-field task channels. Both profiles reran native transfer controls. [State widths](flat.json) · [Transfer controls](native-controls.json)

- 12 Windows stage, profile and observation combinations accepted the same observation returned by Gym and its checkpoint. For each combination, four malformed requests were rejected before mutation. Two injected interruptions after a real native write exercised recovery. State, clock, observation, records and profile stream were checked. [Per-case errors and preservation](windows-inputs.json)
- 36 native and legacy state controls and 57 family unit tests passed. [Flat-state readbacks](flat.json) · [Unit commands](units.json)
- 60 three-scene CUDA cases restored rows 0 and 2 in both caller orders. The held row had zero observed changes. The largest physical-channel difference was 4.77e-07. [Per-row readbacks](cuda-rows.json)
- 272 position requests were accepted and 22 were refused as expected. [Compressed point ledger](points.csv.gz) · [Measured geometry](geometry.json)

The Windows bulk check uses independent producer and consumer processes. Physics-only scene construction retains the SAPIEN material context on Windows. The CUDA job used one A800 allocation, serial across all four families. Geometry files observed on each host have individual digests. [Asset inventories](assets.json)

The earlier action and rendering receipts retain their original revisions. Manual teleoperation remains paused. [Historical campaign](../restore/README.md)
