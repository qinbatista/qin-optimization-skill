# Reproduce a performance decision

The WebGL builds ran on a remote Mac mini. Most checks ran on a second Mac. Six Unity Test Framework selections passed 20 distinct tests. The other rows identify separate probes. The [original 6000.6.7f1 report](Verification.json) stays separate. Recheck each choice on the receiving player.

## Run a native case

Use the [tagged workspace](../../unity-performance-skill/references/performance-cases.md#run-the-installed-casebook). Set `repo` to this checkout, `run` to the allocated directory and `host` to the Qin Unity 3.83.0 pack root. The trials started on 3.82.1 and used the 3.83.0 runner for water. Run Python with the [reader dependencies](../../requirements.txt). The native casebook used Unity CLI 1.4.0, Editor 6000.7.0f1 and Test Framework 1.9.0. Replace `hud` with a listed case ID to locate its offline lesson.

```sh
scripts="$repo/unity-performance-skill/scripts"
editor="/Applications/Unity/Hub/Editor/6000.7.0f1/Unity.app"
python3 -B "$host/unity-code-skill/scripts/optimization_link.py" site --no-open hud
replay_qin_selection() {
  local output="$1"
  shift
  python3 -B "$scripts/replay_cases.py" --editor "$editor" --work "$run/$output" "$@"
}
replay_qin_selection runtime --case RuntimeCases \
  --case AdjacentCostCases.DisabledDiagnosticsSkipPerActorFormattingAndEnabledLogsStillArrive
replay_qin_selection loading --case AddressableCases --case BuiltContentCases
replay_qin_selection physics --case SimulationCases
replay_qin_selection tail --case MeasurementCases
replay_qin_selection passes --case AdjacentCostCases.SharedSpriteMaterialSurvivesIndependentTintAndActorRetirement \
  --case RenderingCases.CombinedShaderPreservesOverlappingCuesWithFewerSubmittedDraws
replay_qin_selection effects --case RenderingCases.SharedImpactKeepsConcurrentPayloadsAtTheirHitPositions \
  --case RenderingCases.WorldSpaceEmitterPreservesOldBurstWhenHostMoves
```

Choose the relevant command. Each needs a fresh output directory. Check both engine logs, the package lock, `results.xml` and `case-results.json`. The [fixture sources](../../unity-performance-skill/assets/cases/Editor) define the assertions. The Edit Mode suite enters Play Mode where needed.

## Scripts and memory

| Input and ID | Observed work | Decision and rejection check |
| --- | --- | --- |
| 60 simulated HUD frames, 7 → 6 once, same value set twice · `hud` | 60 polling writes → 2 including attach. Four total after reopening and rebinding. | Draw on attach and change. Verify 5 on reopen and no stale write over 12. |
| Eight bursts of two · `pool` | 16 creations → 2 prewarmed objects. Both paths delivered 16 hits. | Bound active leases. Reject a third request, stale generation and duplicate hit. Recheck higher peaks. |
| 64 filters · `alloc` | Main-thread GC.Alloc events 128 → 0 warm. Idle, control and cold growth gave 0, 1 and 1. | Reuse the list while checksum 1,658 and final [5, 8, 13] agree. Remeasure capacity growth. Events do not measure bytes. |
| 128 slots × 16 ticks · `active` | 2,048 visits → 45. Order and positions matched every tick. | Track joins and retirements. Keep scanning if dense set maintenance costs more. |
| Disabled logger · `logs` | Formatting calls 128 → 0. Neither path delivered a disabled message. | Guard formatting with `IsLogTypeAllowed`. Enabling must deliver one `actor 127`. |

## Rendering and batching

Use Metal, Linear color and URP 17.7.0 for the [grid](../draw-calls/README.md#reproduce-the-grid) and [Canvas](../draw-calls/README.md#reproduce-the-canvas). Configure the specified receiver, run `Qin.DrawCalls.DrawCallReplay.Measure` and check each private review with `python3 -B "$scripts/draw_calls.py" "$run/review/grid"` or the corresponding `canvas` path.

| Input and ID | Result | Decision and rejection check |
| --- | --- | --- |
| 35 cubes at 0° and 25° · `draws` | 36 → 2 draws. Mesh bytes 5,912 → 103,976. | Combine static geometry only within memory and culling budgets. |
| 24 icons in both orientations · `canvas` | 25 → 2 draws. Both grid and Canvas kept SetPass at 2 with zero RGB differences. | Check atlas residency and interaction before sharing a page. |
| 120 buttons, Metal Editor Play Mode, Gamma · `sprites` | Pages and draws each fell 15 → 1. Click scale 0.76 and rotation 18° survived. | Reject the extra 240 → 128 px resize. DXT5 stayed at 131,072 bytes and changed pixels versus loose rose from 141,992 to 182,688. |
| Two sprites · `tint` | Independent tints shared one material. The survivor kept its binding. | Reject shared state that leaks color. |
| Overlapping shader cues · `passes` | 16 → 8 submitted draws. 836 overlap pixels, maximum RGB delta 1.788139 × 10⁻⁷. | Preserve both cues. GPU duration was unmeasured. |

Generate the [badge board](../draw-calls/sprites/README.md#replay-the-board) in a separate 6000.7.0f1 Editor receiver. Run `Qin.Optimization.SpriteAtlasBatch.Run` with `-atlasFormat DXT5`. Compare 1280 × 720 frames before packing, after packing and after recreating the page with `-atlasApply resize -atlasPath Assets/Badge00.png -atlasMax 128`. Both packed frames differ from loose. The published WebGL player is a separate trial.

## Asset loading

| Addressables 4.2.0 input | Editor Play Mode result | Decision and rejection check |
| --- | --- | --- |
| Same key twice · `load` | 99.534 ms cold → 0.035 ms warm. Same asset. | Retain through the last clone. Measure real storage separately. |
| Peers and late results · `leases`, `late` | Peers retired independently. Missing key retry succeeded. One stale result released once. | Give each instance a lease. An old completion must leave its successor intact. |
| Two local bundle visits · `bundle` | Optional dependencies 1 → 0 with lightweight catalog. Zero after exit. | Defer only when first use and reentry work. |

## Effect reuse

| Input and ID | Result | Decision and rejection check |
| --- | --- | --- |
| One VFX Graph 17.7.0 host · `hits` | Red, green and blue covered 256, 256 and 160 pixels. Panning right gave 240 blue pixels. All particles retired. | Preserve independent impact positions and lifetimes. |
| Moving emitter · `emit` | Two World-space particles kept position, expired and allowed another burst. | Use World space for detached bursts. Keep local space for attached effects. |
| Four water casts in two fresh projects · `water` | Solver owners, buffers and film textures each fell 4 → 1. Idle solver steps stayed at zero. GPU state hashes matched. | Share resources only while casts retire independently and state agrees. |

Run the water comparison in a separate tagged workspace.

```sh
python3 -B "$host/unity-effects-skill/scripts/replay_fluids.py" --case reuse --editor "$editor" --work "$run/water"
```

## Characters and collisions

| Entities and Physics 6.7.0, Burst 2.0.0 | Result | Decision and rejection check |
| --- | --- | --- |
| 3,000 actors, 24 chunks, three ticks · `chunk`, `actors` | Serial positions matched. Authored actors retained independent presentation. | Batch uniform work. Sample the shared target once per follower tick. |
| Swept cells · `grid` | 1,378 exhaustive pairs → 70 candidates. Same 68 contacts. | Keep exact tests. Reject missed crossings or duplicates. |
| World and plane · `world`, `depth` | Contacts stayed local. Ray hit at fraction 0.25 at Z = 0 and missed at Z = 0.5. | Verify the owning world and depth. |
| Competing pickup claims · `pickup` | Target loss released the claim. Reuse awarded seven coins once. | Reject old callbacks and double awards. |

## Frame timing

| Input and ID | Result | Decision and rejection check |
| --- | --- | --- |
| 128 paired ticks, 4,096 records, full every eighth tick · `tail` | 524,288 → 65,984 visits, equal sums. Editor p95 2.4 → 2.0 µs. Median 0 reflects timer resolution. | Bound the active range only if every sum matches. Repeat on hardware. |
| Controlled samples · `pacing` | Eight packaged and seven supplemental checks passed. Exactly 20.000 ms at 60 Hz was within the threshold. | Check requested tiers and handoff. These inputs establish no achieved device FPS. |

Follow the [frame controller setup](../../tests/native-replays.md#run-the-mobile-frame-pacing-replay) with 6000.7.0f1 and Test Framework 1.9.0. Run `unity test <receiver> --mode EditMode --filter MobileFramePacingCases --output <run>/pacing.xml`. Repeat the supplemental inputs in that assembly using `DevicePerformanceMonitor.Sample`.

- At 120 Hz use 100 samples per window, slow first at 11 ms then fast at 9.1 ms. Slow counts (49,50,50), (50,49,50), (50,50,49), (50,50,50), (51,50,51) yield streaks 2, 1, 0, 3, 3.
- Reset after two qualifying windows and a partial third. Require three fresh windows for 120 → 60.
- At 60 Hz, 20.001 ms triggered overload at sample 150. Repeat three windows of 25 × 24 ms then 25 × 16.1 ms.

## WebGL build size

**Compiler trial.** Use the [single quad](../webgl-floor/README.md#replay-the-probes), Unity 6000.7.0f1 with WebGL, URP 17.7.0 and WebAssembly 2023. Compare raw gzip data, Wasm and framework before repacking.

```sh
floor="$repo/examples/webgl-floor"
python3 -B "$floor/replay.py" "$run" 67u-lto 67u-lean 67u-nopoststrip --build-only
lean="$run/67u-lean/result/Web/Build"
python3 -B "$scripts/web_content.py" "$lean" --before "$run/67u-lto/result/Web/Build"
python3 -B "$scripts/web_content.py" "$lean" --before "$run/67u-nopoststrip/result/Web/Build"
```

| Input and ID | Three gzip bodies | Decision and rejection check |
| --- | --- | --- |
| Full LTO, `67u-lto` (`-Os`) → `67u-lean` (`-Oz`) · `floor`, `budget` | 4,313,191 → 4,124,813 bytes. Saved 188,378. Inspected signatures matched. | Proceed to behavior tests. The signatures cannot establish byte identity or cross-version savings. |
| `67u-nopoststrip` → `67u-lean` · `strip` | 5,577,011 → 4,124,813 bytes with ten fewer Texture2D objects. | The second comparison must reject automatic adoption. Trace removed content. |

**Version trial · `versions`.** Run the [matched quad probes](../webgl-floor/README.md#match-the-66-and-67-quad) in a fresh tagged directory `versionsRun`. Compare 6000.6.12f1 `lean` with 6000.7.0f1 `lto` to hold DiskSizeLTO and WebAssembly 2023 constant. Compiler and package changes prevent attributing the result to the Editor alone.

```sh
python3 -B "$floor/replay.py" "$versionsRun" 66b-lean 67b-lto 66u-lean 67u-lto --build-only
before="$versionsRun/66b-lean/result/Web/Build"
after="$versionsRun/67b-lto/result/Web/Build"
python3 -B "$scripts/webgl_size.py" "$before" "$after" --strict
python3 -B "$scripts/web_content.py" "$after" --before "$before"
```

Run the two checks independently and repeat with `66u-lean` and `67u-lto`. Strict checking rejects file growth in both pairs. The independent URP `67u-lto` builds measured 4,313,191 bytes in the compiler trial and 4,312,875 here. Compare within each trial.

| Matched pair | Three gzip bodies | Adoption check |
| --- | --- | --- |
| Built-in | 2,859,801 → 2,836,182 bytes. Data −43,628, Wasm +17,472, framework +2,537. | Reject. No supported objects for content verification. HTML plus four Brotli bodies rose from 2,203,393 to 2,236,955 bytes (+33,562) despite saving 23,619 gzip bytes. |
| URP 17.6.0 → 17.7.0 | 4,144,317 → 4,312,875 bytes (+168,558). Wasm alone grew 245,987 bytes. | `changedContent` was empty, but the larger build missed the size objective. HTML plus four Brotli bodies rose from 3,222,067 to 3,382,413 bytes. |

## WebGL first frame

Package the raw `67u-lean` build once and reuse that archive for both WebGL probes. For transport comparisons, repeat the packaging step with the selected key and its own result directory.

```sh
python3 -B -c 'import sys, pathlib
sys.path.insert(0, sys.argv[1])
from package_probe import package
package(pathlib.Path(sys.argv[2]), "67u-lean")' "$floor" "$run/67u-lean/result"
python3 -B "$floor/serve.py" "$run/67u-lean/result/67u-lean.zip"
```

The [stock server](../webgl-floor/serve.py) supplies the no-store control below. Stop it after that check. For first frame, serve fresh loopback paths with uncached HTML and immutable build assets. Delay headers per request and pace 16 KiB chunks against one shared limit. Revisit the same URL. In the in-app browser, time navigation to the animation frame after the first WebGL draw following `window.probe = "ready"`. Check blue edges and green center about 0.87 seconds later.

| Local profile · `network`, `cache`, `cpu` | Cold | Revisit |
| --- | ---: | ---: |
| 20 Mbps, 40 ms | 1,797.2 ms | 171.0 ms |
| 1.2 Mbps, 400 ms | 23,737.1 ms | 584.5 ms |
| 20 Mbps, 40 ms, 4× CPU slowdown | 2,528.8 ms | 495.7 ms |
| 1.2 Mbps, 400 ms, 4× CPU slowdown | 24,554.6 ms | 824.1 ms |
| Unpaced | 137.9 ms | 139.2 ms |

One pair per profile. The unpaced revisit was slower. CSS 1280 × 720 at DPR 2 produced a 2560 × 1440 canvas. Resource Timing `transferSize` for the three binaries including browser overhead fell from 3,280,761 to 0 bytes.

- `cache` · Repeat the 20 Mbps, 40 ms profile three times per policy. Median revisit fell from 1,694.7 ms with `no-store` to 172.2 ms with versioned caching. Verify that changed assets get new URLs.
- `cpu` · On unpaced loopback, set `Emulation.setCPUThrottlingRate` on the test tab only. One revisit sequence at 1×, 4× and restored 1× measured 143.5, 346.7 and 143.4 ms. Restore the original rate even on failure.

All 34 browser samples showed blue edges and a green center with the same canvas hash. These timings measure page startup. Test device FPS and click readiness separately.

## Content delivery

The observed `67u-lean.zip` SHA-256 was `5ee660f90bf9180d4fd1090d413cf62185ca44a507974ea3eda091ffe1119bc0`. Record the rebuild digest before comparing.

| Loopback input and ID | Response bodies | Decision and rejection check |
| --- | --- | --- |
| HTML and four Brotli files · `retry` | Both no-store visits transferred 3,289,097 bytes. ETag revisit returned five 304s and zero body bytes. | Check payload integrity after corruption and resume. Headers are outside these counts. |
| Deferred preview · `first-use` | 1,413,878 → 12,186 bytes initially. First use added 1,401,692. All 300 frames matched. | Defer only within the first-use deadline. Total bytes stayed equal. |
| One PNG, minimal HTML and one compressed ASTC payload · `saver` | High 4×4 used 8,136 bytes. Lite 6×6 used 5,283. Both downloads used 13,278. | Reject double transfer. Lite RGBA8 RMSE was 0.708, maximum error 27. Require a visual check. |
| Same five player responses · `parity` | Gzip level 9 used 4,274,063 bytes, Brotli 3,289,097. Decoded payloads matched. Inventory reported three Texture2D objects and 56 shaders. | Choose the smaller reversible transport. A one-byte BayerMatrix texture change must fail. |

Serve a second loopback origin with encoded SHA-256 ETags. Send `If-None-Match` for all files. Corrupt data and Wasm independently without changing length and require digest rejection. Interrupt halfway. Matching `If-Range` must append the 206 suffix to the correct digest. Stale tags restart with 200.

Use Qin Unity’s `unity-performance-skill/assets/CaseLibrary/samples/blocks/RGBA32.png` and `unity-shader-skill/assets/LightingLab/preview/emission.mp4`. ZIP the MP4 as `emission.mp4` with DEFLATE level 9. Fetch both bodies together, then the PNG alone followed by the ZIP on demand. Compare `ffmpeg -v error -i <clip> -map 0:v:0 -an -f framemd5 -` before and after extraction. Reject the different `base.mp4` control.

For [Data Saver](../../unity-performance-skill/references/webgl-tiers.md#use-the-installed-webgl-planner), classify `RGBA32` as `detail` in a high/lite WebGL plan. Run `webgl_saver.py prepare plan.json inventory.json`. Encode sRGB ASTC with quality 100, gzip each file at level 9 and add the 141-byte notice per visit. Check the observed rows with `webgl_saver.py verify measured.json inventory.json`.

For parity, recompress the decoded player files, compare each decoded digest and run `python3 -B "$scripts/web_content.py" "$brotli" --before "$gzip"` on the two builds. Check the served HTML and loader separately. Repeat with one changed texture byte.
