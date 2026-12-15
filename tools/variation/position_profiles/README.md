# Rectangular operator profiles

The public review profile is `rectangular`. Use the guide under `docs/variation/position_profiles/<family>/README.md` for the numeric limits, stage names, sample layouts and current checks in this checkout.

```sh
python -m tools.variation.position_profiles --help
```

Use the registered environment with the operator's controller. The desktop launcher previews the scene. Add `--headless` to inspect the selected layout. Explicit `profile_layout` requests use world XY in metres, with angles in degrees. Reset before the first action and keep the actual scene through all handoffs.

For a MANUS short task, use the family and stage names from its guide. The external teleoperation checkout must contain `data_gen/teleop/manus_teleop.py`. Install the native task dependencies and assets, including CoACD for the desk mouse (tested with 1.0.14). Hardware review is pending.

```sh
python -m tools.variation.position_profiles.operator FAMILY rectangular STAGE --teleop-root /path/to/teleop --seed 717
```

The operator adapter accepts short tasks only. For Long, call `register(FAMILY, "rectangular", "Long")` and connect your dual-arm controller to the resulting Gym environment.

These provisional ranges are for operator review. Native task defaults remain available. Older wide-profile examples and replay archives refer to their original revisions.
