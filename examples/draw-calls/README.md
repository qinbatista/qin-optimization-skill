# Draw calls for a static grid

This [URP replay](../../unity-performance-skill/references/draw-calls.md#run-the-urp-replay) isolates one material and 35 stationary cubes. [MakeGrid](../../unity-performance-skill/assets/draw-calls/DrawCallReplay.cs) creates the geometry, camera, material and light. No external art is required. Unity renders the current grid, then applies StaticBatchingUtility.Combine to its 35 eligible children. The second view turns the same camera 25 degrees.

| Per view | Current | Candidate |
| --- | ---: | ---: |
| Draw calls, median and range | 36 (36–36) | 2 (2–2) |
| SetPass calls | 2 | 2 |
| Triangles | 422 | 422 |
| Shadow casters | 0 | 0 |
| Referenced mesh objects, bytes | 5,912 | 103,976 |

At both angles the 24 measured frames after 12 warm-up frames gave the same counts. The two RGB pairs had zero changed pixels. Referenced mesh memory grew despite fewer commands. This is a tradeoff for a small fixed workload. Check actual player settings, device frame times and total memory before adopting the technique.

| View | Current | Candidate |
| --- | --- | --- |
| Original | ![Current](grid/cubes/current-0.png) | ![Combined](grid/cubes/candidate-0.png) |
| Turned | ![Current turned](grid/cubes/current-1.png) | ![Combined turned](grid/cubes/candidate-1.png) |

## Reproduce the grid

Use Unity 6000.7.0f1, URP 17.7.0, Test Framework 1.9.0, Linear color and a graphics-enabled Editor. This capture used Apple M4, Metal, 1280 × 720, scale 1, MSAA 1. Follow the [receiver setup](../../unity-performance-skill/references/draw-calls.md#run-the-urp-replay) with the [unchanged input](../../unity-performance-skill/assets/draw-calls/draw-calls.json). Configure creates a default Universal Renderer and pipeline in the tagged receiver. Run the Play Mode test and check the [recorded plan](grid/plan.json), [per-frame counters](grid/cubes) and [comparison](grid/comparison.json). Use the checker on a fresh replay. The automated test rechecks published files in place without rewriting them.
