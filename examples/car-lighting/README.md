# Car lighting in Unity 6.7

The [lighting lab](https://qinbatista.github.io/qin-optimization-skill/examples/car-lighting/) uses [46 recorded setups](https://github.com/qinbatista/UnityLightingSystem/tree/e059a0dbd1cbde1c7187f5e2e9b761a9d377fbd0/LightingBench/Results). Drag the split, play both clips or scrub to one camera pose. Select a cost to inspect the calculation, samples and runtime settings. The [local page](index.html) uses the same network recordings. Only the two scale reference images are bundled.

Start with the showroom, then compare [scale alone](https://qinbatista.github.io/qin-optimization-skill/examples/car-lighting/#case=native) and [styling at equal scale](https://qinbatista.github.io/qin-optimization-skill/examples/car-lighting/#case=grade). The latter pairs two existing runs, `balanced` and `showroom`. It measures the lights and grading together. The main viewer retains the scale comparison below. Repeat decisions on the target device and scene.

To check the site, use the linked revision's `data.json` and `evidence.zip` in one directory. Run `python3 -B <checkout>/unity-performance-skill/scripts/lighting_site.py <results-directory> --check`. The [exporter](../../unity-performance-skill/scripts/lighting_site.py) pins the public report, matches states and images, and recomputes the three windows per setup. Omit `--check` to rebuild [data.js](../../site/lighting/data.js) from these inputs. Review the [lesson pairs](../../site/lighting/lessons.js) and recording revision together before replacing the dataset.

## Replay the car

Use the [demo entry](https://github.com/qinbatista/UnityLightingSystem/blob/master/AI-INDEX.md) and run `./Run\ Lighting.command` in that checkout on a licensed Mac. Compare `current` against `native`. Keep the original top spot, Forward, GTAO Medium, baked 128 probe, 1× MSAA, Bloom and 1280×720 output. Only change Render Scale. The source project lacks ProjectSettings, so both use reconstructed settings, new lightmaps, no static batching and the same camera path. The baseline is the reconstructed scene.

| Player measurement | Current · 2× | Candidate · 1× |
| --- | ---: | ---: |
| Captured at the same pose | [current.jpg](current.jpg) | [native.jpg](native.jpg) |
| Internal render dimensions | 2560×1440 | 1280×720 |
| 480-frame windows in ms | 1551.4233, 1565.8456, 1556.9718 | 715.5677, 706.6270, 696.3705 |
| Mean frame interval in ms | 3.246 | 1.471 |
| Throughput in FPS | 308.071 | 679.705 |
| P95 interval in ms | 4.037 | 2.235 |
| Mean GPU frame time in ms | 5.312 | 2.064 |
| Process CPU, one core = 100% | 48.532% | 75.814% |
| Whole-device GPU | 98.851% | 99.950% |
| Mean sampled resident MiB | 456.136 | 458.010 |

Apple M4, Metal, Unity 6000.7.0f1 and URP 17.7.0. With VSync off and no frame cap, divide total window milliseconds by 1,440 to obtain frame interval. GPU timings may overlap. Recording follows the timed runs. The CPU works on more frames per second. CPU cost per frame fell from 1.575 to 1.115 ms. The machine had other workloads. Keep a close look at the roof outline, floor and wheels, especially during motion. Lower sampling changes edges and the RSS readings give no evidence of a memory saving.

Then compare `key` and `static` for a fixed display (620.763 and 697.999 FPS). A moving vehicle invalidates baked shadows. For the unchanged garage compare `native`, `each` and `sliced` (679.705, 77.724 and 351.437 FPS). An every-frame cube capture was expensive even after lowering resolution to 64 (88.663 FPS). Use the baked probe when nothing must move in the reflection. Compare `moving` and `surface` when the bounce must actually respond to a moving light.

## Verify the evidence

Run [lighting_results.py](../../unity-performance-skill/scripts/lighting_results.py) with the receiving project and its Results directory. The [verification guide](../../unity-performance-skill/references/lighting-results.md) defines the supported evidence and failure cases. Retain dated results with the game. Never copy private inputs or a game report into this public case library.
