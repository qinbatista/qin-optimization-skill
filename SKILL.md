---
name: qin-optimization-skill
description: Automatically check sprite atlases when adding icons or packaging 2D/UI images. Optimize Unity art by default for 极限优化, 素材优化, 再优化 and single-image imports or edits. Review Draw Call, DrawCall, SetPass, 合批, runtime costs and package size. Browse the case library, trace website references and project directories, or fetch independent 3D UnityCar and 2D Normal, Mask and HDR lighting demos. Open the Unity optimization examples or a private game review. Route texture, UI reuse, effects, frame animation, mobile, CPU, GPU, WebGL, asset lifetime and Data Saver work to verified procedures.
---

# Qin Optimization

On first use in a Git installation, run `python3 -IB "scripts/companion_update.py" qin-optimization-skill` relative to this Skill folder. Skip offline, read-only or no-update tasks. Reopen this file on `updated`. Continue locally if unavailable.

Follow the receiving game's rules, launch policy and test workflow. Use this checkout as the root of the four domains below. In each guide, `<skill>` means its own folder here. For a grouped installation this repository is always `~/.agents/skills/qin-unity-skills/Cache/remote-qin-optimization-skill/`. Run and maintain the code there. Use shared Unity authoring guides from the installed Qin Unity pack.

Choose [the target's package and acceptance procedure](unity-performance-skill/references/platform-delivery.md) first. For WebGL package size, weak or strong networks, CPU throttling, browser cache, short responses and retry, run the [matched release checks](unity-performance-skill/references/webgl-validation.md).

For small Unity WebGL releases, boot recovery, transfer selection, stripping and actual payload checks, use the [isolated player adapter](unity-performance-skill/references/web-player.md). The receiving game owns events, content and release authorization.

For the smallest content-preserving WebGL player, use [the lossless delivery checks](unity-performance-skill/references/webgl-size.md#preserve-game-content) before changing artwork or tier settings.

## Choose an operation

For an optimization or deployment demo, open the installed Qin Unity library at **unity-performance-skill/assets/CaseLibrary/index.html**. Use the local numbered picker, Previous, Next or Resume. No download, server, game or external service is required to view a packaged case. For source lookups use the [directory map](references/index.html#paths), [references](references/index.html#sites) or **python3 -B scripts/reference_index.py --query TERM**.

From the installed pack root, run **python3 -B unity-code-skill/scripts/optimization_link.py site** with a number or case ID. Use **site --list** to list them. Download an upstream original only on request using the [registry guide](references/README.md). Keep case repositories independent and Pages disabled.

For 2D lighting open case 02 and select Normal, Mask or HDR. Isolate a layer, adjust the light and expand the calculation. The controls select recorded Unity results.

For a lighting demo, start in case 01. Open the [3D lighting lab](examples/car-lighting/index.html) from a grouped installation and compare [equal-scale lighting](examples/car-lighting/index.html#case=grade). Expand one calculation to inspect its inputs and measurement limits.

Whenever a task adds, edits or packages 2D/UI images, automatically [optimize sprite atlases](unity-performance-skill/references/draw-calls.md#optimize-sprite-atlases). Check inputs on a plain WebGL build. Skip code-only work. Keep read-only work advisory.

For recorded 3D lighting results, [check the capture windows](unity-performance-skill/references/lighting-results.md#verify-a-lighting-run) and [replay the car](examples/car-lighting/README.md#replay-the-car). Keep each game’s actual lighting choices in its own project.

Trace every draw request through [assets, meshes, UI, particles and passes](unity-performance-skill/references/draw-calls.md#audit-the-whole-frame). [Compare a Canvas](unity-performance-skill/references/draw-calls.md#compare-a-canvas) separately if it was absent from the captured view.

For Draw Call, DrawCall, SetPass or 合批, [trace the frame and compare two views](unity-performance-skill/references/draw-calls.md#compare-draw-calls). Use the [static URP replay](unity-performance-skill/references/draw-calls.md#run-the-urp-replay) for a suitable scene. Verify frame time separately in the receiving player.

For art optimization and follow-ups, [review all sheets, then every image](unity-procedural-art-skill/references/image-review.md#work-through-the-whole-game). After adding or changing even one texture or importer, automatically run the same overview and a focused `--asset` or `--changed` recheck. Complete every method and repeat safe trials through verification before handoff. Respect an explicit smaller scope and preserve the code framework.

| Request | Start here |
| --- | --- |
| Optimization website, 优化网站, 看优化案例, 优化前后对比 | Open the installed Qin Unity offline library or the [local comparisons](index.html). Keep private game data separate. |
| This game's images, specific assets, peak sizes, duplicates, scene IDs, player packages or a private asset website | [Game Assets List](unity-game-assets-list-skill/GUIDE.md#choose-an-operation). For the interactive game site use [review mode](unity-game-assets-list-skill/GUIDE.md#open-asset-review-mode). |
| Optimize the whole game's art, including small images | [Per-image decisions](unity-procedural-art-skill/references/image-review.md#work-through-the-whole-game). Trace each draw and review every numbered sheet before changing anything. |
| One-axis gradients, alpha fades, hover or pressed tabs, 单线渐变, 一根线, 渐变图, Repeat 拉伸 | [Test a single column or row](unity-ui-art-optimization-skill/references/reuse.md#reduce-a-gradient-to-one-line) on the current control, including dithered inputs. |
| UI 共用, UI 复用, where a control image is shared, all artwork reviews | Show [visual clusters and advice](unity-game-assets-list-skill/references/visual-review.md) at `#clusters`. For existing placements use the [saved binding trace](unity-game-assets-list-skill/references/image-use.md#report-ui-sharing). Browsing never authorizes changes. |
| Similar controls, repeated frames, slicing, tiling, colors and icons | [UI art](unity-ui-art-optimization-skill/GUIDE.md#choose-an-operation). Keep Canvas and Toolkit owners intact. |
| Moving light, shaders, procedural replacements, Spine, flipbooks and native comparisons | [Procedural art](unity-procedural-art-skill/GUIDE.md#choose-an-operation). |
| CPU, allocations, memory, loading, physics, rendering, mobile pacing, asset delivery, Data Saver and WebGL | [Performance](unity-performance-skill/GUIDE.md#choose-an-operation) and [casebook](unity-performance-skill/references/performance-cases.md). |

Keep pure technical questions and explicit analysis-only requests read-only. Keep each game's outputs under its own ignored `Cache/temp-*/review/` or declared owner. Never add a private game, report, receipt, capture or path to the example library. Compare the same workload on the same target. For visual changes use real Unity captures, state and motion checks as well as the intended cost. Finish with the [runtime review](unity-performance-skill/GUIDE.md#review-every-unity-task).
