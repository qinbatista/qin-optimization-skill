# Draw calls in Unity

For 2D images or packaging, start with the [WebGL sprite board](sprites/README.md). It measures loose sprites, an ordinary page and a tuned page at the same resolution.

## Static grid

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

## Reproduce the Canvas

Use the same [tagged receiver](../../unity-performance-skill/references/draw-calls.md#run-the-urp-replay), Unity version and graphics API as the grid with uGUI 2.0.0. Copy [canvas.json](../../unity-performance-skill/assets/draw-calls/canvas.json) to the run as `draw-calls.json`. [PanelGrid](../../unity-performance-skill/assets/draw-calls/CanvasReplay.cs) generates 24 separate 64 × 64 RGBA32 textures with point filtering and one default UI material. The [resolved plan](canvas/plan.json), [component list](canvas/icons/audit/inventory.json), [per-frame samples](canvas/icons) and [comparison](canvas/comparison.json) capture both orientations. Run Configure and Measure before checking the private copy.

| Measured after 12 warm-up frames | Current | Candidate |
| --- | ---: | ---: |
| Draw calls per frame, both orientations | 25 | 2 |
| Sprite texture pages | 24 | 1 |
| SetPass calls | 2 | 2 |
| Triangles | 50 | 50 |
| Graphics with raycast targets | 8 | 8 |

All 24 samples in each view agreed. Each RGB pair matched exactly. The total includes the camera. The candidate uses one temporary 512 × 512 RGBA32 page. That page alone uses 1,048,576 base-level bytes compared with 393,216 for the 24 source images. The originals remain allocated during this experiment. The result shows a submission tradeoff only. Follow [Compare a Canvas](../../unity-performance-skill/references/draw-calls.md#compare-a-canvas) for atlas import, lifetime and interaction checks before adopting.

| View | Current | Candidate |
| --- | --- | --- |
| Landscape, 1280 × 720 | ![Separate icons](canvas/icons/current-0.png) | ![One page](canvas/icons/candidate-0.png) |
| Portrait, 720 × 1280 | ![Separate icons in portrait](canvas/icons/current-1.png) | ![One page in portrait](canvas/icons/candidate-1.png) |
