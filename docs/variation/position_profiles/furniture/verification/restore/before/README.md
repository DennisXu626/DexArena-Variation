# Control revisions

| Probe | Source under test | Observation |
| --- | --- | --- |
| Three-scene order and Windows/Linux CRLF checkouts | `b6e08dd9fae870fed334f42b71c0f2f1f90bfc02` | The old ascending control succeeds. Descending swaps selected physical rows. Each clean checkout configured with autocrlf=true fails the build script hash. |
| NumPy input and workspace record | `b18c3dba62acf7ca0b9f66563c38ce52d0af8e5b` | 0/6 controls passed with the intermediate checkpoint implementation. |
| Flat versus structured state | `f63822f064be32421890a2ed678f2b1ea6c11c2c` | The native SDK decoder consumes the physical prefix. The fixture records the omitted task latches and extra-width acceptance. |
| Resumed native-success donor | `b6e08dd9fae870fed334f42b71c0f2f1f90bfc02` | The raw donor cannot resume transfer after its next native success. |
