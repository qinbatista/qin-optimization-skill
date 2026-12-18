# WebGL package and replay example

A single Unity 6000.3.6f1 lite release ran on the local Mockup host. The final ZIP contained 4,562,131 bytes. The three Brotli runtime bodies totaled 4,543,714 bytes. Adding the loader and HTML yielded 4,601,287 initial body bytes. An optional profile (269 bytes) and requested local Addressables content (4,333 bytes) brought the enhanced route to 4,605,889 bytes. The ZIP included 4,365 local group bytes. Count resources the browser actually requested separately from the installed group.

## Observed runs

The [shared procedure](../../unity-performance-skill/references/webgl-validation.md) ran sequentially at 1280 × 720 in headless Chrome 159.0.8154.112. All four cases reported ten logical processors. CPU is a slowdown factor. Each row used a fresh context and then a return visit. The action used the same control and the same first settlement.

| Case | Mbps | Latency ms | CPU | Cold visible ms | Revisit ms | Action accepted ms | Action FPS | Frame p95 ms | First-use bytes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| wifi | 20 | 40 | 1× | 2522 | 460 | 222 | 59.4 | 19.9 | 4602 |
| wifiSlowCpu | 20 | 40 | 4× | 3278 | 879 | 362 | 51.8 | 28.5 | 4602 |
| threeGNative | 1.2 | 400 | 1× | 32327 | 907 | 213 | 60.0 | 19.1 | 0 |
| threeG | 1.2 | 400 | 4× | 33327 | 1390 | 291 | 56.7 | 21.7 | 0 |

The three compressed runtime files transferred zero bytes on each revisit. Both slow-link cases used resident particles on cold entry. On re-entry the cached runtime allowed enhanced effects. The browser then fetched a 269-byte profile and recorded 569 transfer bytes including overhead. Both fast-link cases had the profile cached. The other two used enhanced effects and requested one event bundle each after input. These are individual observations. They cannot establish repeatability, a performance improvement, a native pass or a physical device class.

## Reproduce

Use the receiving game's verified artifact and [test adapter](../../unity-performance-skill/references/webgl-validation.md#run-the-shared-checks). Run the full suite on a loopback Mockup using its controls and registered browser. Match the ZIP digest, runtime file sizes, browser, viewport and reported CPU count in the stress receipts. Inspect first-use transfers, screenshots and the product ledger alongside the summary. Apply the project's budgets to its own measurements.
