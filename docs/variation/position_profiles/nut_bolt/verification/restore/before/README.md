# Control revisions

| Probe | Source under test | Observation |
| --- | --- | --- |
| Three-scene order and Windows/Linux CRLF checkouts | `a87ca8614ec5b47f48dfbdc526f39ae17786a866` | The old ascending control succeeds. Descending swaps selected physical rows. Each clean checkout configured with autocrlf=true fails the build script hash. |
| NumPy input and workspace record | `f6ef590cafefc9dee42c34203deab8946b987ed5` | 0/6 controls passed with the intermediate checkpoint implementation. |
| Flat versus structured state | `cd6ab7c9ab55bc9efe09dac8b44d951f52fbf980` | The native SDK decoder consumes the physical prefix. The fixture records the omitted task latches and extra-width acceptance. |
| Resumed native-success donor | `a87ca8614ec5b47f48dfbdc526f39ae17786a866` | The raw donor cannot resume transfer after its next native success. |
