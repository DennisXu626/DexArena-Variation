# Control revisions

| Probe | Source under test | Observation |
| --- | --- | --- |
| Three-scene order and Windows/Linux CRLF checkouts | `ae562b182affadcefbfda4f4ae6182ab4274d80d` | The old ascending control succeeds. Descending swaps selected physical rows. Each clean checkout configured with autocrlf=true fails the build script hash. |
| NumPy input and workspace record | `7f55836bc13b59b2d6d96e3b84284ae0230438cf` | 0/6 controls passed with the intermediate checkpoint implementation. |
| Flat versus structured state | `70a16f778f8b05596d137a0177ed8a3b44ddb8c4` | The native SDK decoder consumes the physical prefix. The fixture records the omitted task latches and extra-width acceptance. |
| Independently saved Office observation | `70a16f778f8b05596d137a0177ed8a3b44ddb8c4` | The three saved spawn XY observations diverge with a flat restore. |
