# Package Opening VR evidence v3

Start with the [validation report](../../PACKAGE_VR_VALIDATED_V3.md).

| File | Purpose |
|---|---|
| `REGIONS.json` | Retained envelopes, maximum axis-aligned rectangles, N0 yaw endpoints and explicit scope limits |
| `VR_TEST_HISTORY.csv` | 50 portable stage/point records, including 31 reported strict passes, four non-completions, one drop-only completion and 14 unreported cases |
| `OPERATOR_REPORTS.json` | English operator-event summaries, point outcomes and source-report digests |
| `INITIAL_POSE_READBACKS.json` | 36 saved requested/actual initial-pose snapshots; not task-outcome evidence |
| `LEGACY_BASELINES.json` | Original native position parameters, archived v1 simulation shapes and v2 exploration rectangles |
| `MAX_RECTANGLE_CERTIFICATE.json` | Numerical cross-checks plus an exact certificate for the 384 cm2 plate rectangle |
| `HISTORY_MEMBERSHIP.csv` | Geometric XY membership of each history row; it ignores yaw and does not assign task success |
| `REPORT_CHECKS.json` | Evidence-consistency and geometry checks with explicit denominators |
| `SOURCE_MANIFEST.json` | Tested source and local adapter/plan digests without machine-specific paths or credentials |
| `01_RANGES_ZH.png` | Chinese comparison of current envelopes, selected rectangles and native position variation |
| `02_TEST_HISTORY_ZH.png` | Chinese single-variable point outcomes |
| `03_LEGACY_COMPARISON_ZH.png` | Chinese comparison with archived v1 and v2 proposals |
| `04_JOINT_HISTORY_ZH.png` | Chinese joint-layout history; connecting segments are initial distances, not trajectories |
| `05_YAW_QUICK_ZH.png` | Chinese N0 yaw endpoint history |
| `PACKAGE_VR_REVIEW_ZH.pdf` | Five-page Chinese review |

Canonical geometry uses metres; figures use centimetres. Yaw uses degrees. Box and plate are world-frame roots; apple XY and yaw are relative to the box root. `stage + point_id` identifies a case.

Outcome categories are operator reports. The term `operator_strict_pass` means no elevated-drop caveat was supplied with reported completion. It does not imply an independent recording audit or an attempt-level success rate. The drop-only case retains its reported completion while remaining excluded from the controlled-placement envelope.

The original PR58 inputs remain archived and unchanged. No live-machine launch script, calibration, credential, raw trajectory or task-physics modification is included here.
