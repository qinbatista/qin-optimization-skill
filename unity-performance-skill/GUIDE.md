# Unity Performance

**Project rules come first.** Follow the project's rules and registered workflows. Use the [standalone CLI gate](https://github.com/qinbatista/qin-unity-skills/blob/master/unity-code-skill/references/unity-cli.md#standalone-cli) when permitted and no project or registered shared owner governs Unity CLI.

Use [Unity Tech Explain](https://github.com/qinbatista/qin-unity-skills/blob/master/unity-tech-explain-skill/SKILL.md) when explaining how a Unity Skill, feature or code path works.

Use the [completion review](#review-every-unity-task) for every Unity request. For a linked game, use the registered `game-code-logic` and applicable `game-effect` or `unity-game-testing` workflow. Select a method that fits the receiving game and [share reusable improvements](https://github.com/qinbatista/qin-unity-skills/blob/master/unity-code-skill/references/contributing.md#submit-a-skill-change).

Choose a reproducible scene and a cost that would change if the diagnosis were correct. Compare the same workload on the same target, keeping warm-up, frame limits and capture settings comparable.

For a saved Unity lighting comparison, [verify the measurements](references/lighting-results.md#verify-a-lighting-run) against the current dependencies. Follow the [car example](../examples/car-lighting/README.md).

## Select a platform

Choose [the target's package and acceptance procedure](references/platform-delivery.md) first. For WebGL package size, weak or strong networks, CPU throttling, browser cache, short responses and retry, run the [matched release checks](references/webgl-validation.md).

For small Unity WebGL releases, boot recovery, transfer selection, stripping and actual payload checks, use the [isolated player adapter](references/web-player.md). The receiving game owns events, content and release authorization.

For an empty WebGL build or a Built-in versus URP comparison, [measure the player floor](references/webgl-size.md#measure-a-webgl-player-floor) before estimating savings for a real receiver.

For extreme WebGL compression with the same game, [preserve the shipped content](references/webgl-size.md#preserve-game-content). Replay both the transfer and game behavior before replacing a build.

## Integrate mobile frame pacing

Use the [mobile project installer](references/mobile-frame-pacing.md#integrate-into-the-selected-game) with `--create` as the default Qin entry for a new iOS or Android game. For an existing mobile game runtime integration, run it against the selected project. It adds the embedded detector, policy and four FPS tiers when the game lacks a pacing owner. Bind the detector, game policy and single setter to the game's real mode changes. Choose the initial tier and whether persistent pressure steps down one tier at a time.

## Default game delivery

Before building a game, tell the requester that Data Saver is the default, what detail may change and how to opt into another quality. Route every shipped asset through the [Data Saver release checks](references/game-saver.md#default-to-data-saver). Use the cross-platform planner for every target and verify the smallest complete delivery, including deferred content. Keep the source art and project-specific platform requirements intact.

## Review every Unity task

For a single new icon, changed 2D/UI art or a build containing it, run [the automatic atlas step](references/draw-calls.md#optimize-sprite-atlases) before delivery.

For game art optimization and continuations, [open every sheet before reviewing individual images](../unity-procedural-art-skill/references/image-review.md#work-through-the-whole-game). Automatically repeat this on texture or importer additions and edits with `--asset` or `--changed`. Verify all eight methods and check the final review with `--check`. Keep the current framework and respect explicit read-only scope.

For a player build, start with [default game delivery](#default-game-delivery) before changing imports or launching the builder.

For a game-wide art reduction, [review every image and test the artwork](../unity-procedural-art-skill/references/image-review.md#work-through-the-whole-game) before tuning encoding. Recheck rendering and download size after encoding.

For large or repeated images, [trace game usage and reuse first](../unity-game-assets-list-skill/GUIDE.md#review-and-optimize-textures). [Check peak zoom and verify replacements](references/mobile-content-review.md#replace-verified-duplicates-and-oversized-sources).

For each asset addition or replacement, [establish its production or authoring use](https://github.com/qinbatista/qin-unity-skills/blob/master/unity-assets-skill/SKILL.md#establish-who-uses-each-asset). For a full mobile game audit, use the [mobile content review](references/mobile-content-review.md). It covers packed contents, highest-use pixel sizing, independent scene and page loading, Addressables lifetimes, repeatable art, atlases and low-memory playback.

For every new or replaced image that also appears in a catalog, save or shared group, follow the [persisted and shared artwork review](references/mobile-content-review.md#trace-persisted-and-shared-artwork). Verify the feature that requests the image, the appearance drawn by a restored save and the exact signed package membership.

1. Trace the change from its entry through the helpers, callbacks, data, presentation and teardown it activates. Check runtime cost even when the request mentions only a feature, bug or visual change. For a documentation or Editor-only task, establish whether it changes the running game. If the runtime path is untouched, record that and finish.
2. Consider each cost that can arise on that path: per-frame or fixed-step work, peak population, allocations and object churn, load and release, shared simulation data, contacts, presentation and GPU work. Include costs introduced by the proposed fix, such as retained pool memory or a Job completion wait. Select each applicable family in the [casebook](references/performance-cases.md#select-cases-from-the-change). Trace additional project-specific costs in the same way.
3. Give each applicable cost a case: input and load, existing behavior, proposed change, an observable cost, and a failure or lifecycle boundary. Reuse a maintained case when it proves that contract. For an uncovered path, create a case through the receiving project's actual entry. Exercise normal play, a representative peak, and applicable cancellation, reentry or exhaustion. Run each case, inspect its actual output, and repair failures within the requested edit scope.
4. Fix evidenced waste with the smallest change that preserves gameplay authority, timing, ordering and appearance. A small bounded loop or an occasional spawn may already fit. For a read-only review, report the finding and use permitted simulations. If the real target is unavailable, report which simulations passed and exactly which target behavior or cost still needs proof.
5. Record each case with its workload, decision, result and evidence. Use a [matched comparison](references/measure-and-verify.md#compare-the-same-workload) for a speed or memory claim. The [installed replay](references/performance-cases.md#run-the-installed-casebook) exercises portable examples. Apply the same method to the receiving game's implementation before claiming its behavior or performance. Before publishing an optimization, run a representative example and ship the inputs, measured result and a way to replay it. For a visual change, show the source art and native output together, as in the [woodland examples](https://github.com/qinbatista/qin-optimization-skill/tree/main/examples/image-optimization). Follow [Unity CLI and recording output locations](https://github.com/qinbatista/qin-unity-skills/blob/master/unity-code-skill/references/unity-cli.md#unity-cli-and-recording-output-locations): write all profiler traces, replay folders, screenshots, and videos into `<project>/Cache/temp-<task>/` unless another destination is explicitly declared—never into `Delivery/` or `Deliver/`—and clean them up immediately on delivery.

## Compare draw calls

Start with the [frame inspection](references/draw-calls.md#compare-draw-calls). Check the workload against the [native replay requirements](references/draw-calls.md#run-the-urp-replay). Report the matched current and candidate angles with every exclusion and any outstanding device measurements.

## Choose an operation

Trace every draw request through [assets, meshes, UI, particles and passes](references/draw-calls.md#audit-the-whole-frame). [Compare a Canvas](references/draw-calls.md#compare-a-canvas) separately if it was absent from the captured view.

Whenever a task adds, edits or packages 2D/UI images, automatically [optimize sprite atlases](references/draw-calls.md#optimize-sprite-atlases). Check inputs on a plain WebGL build. Skip code-only work. Keep read-only work advisory.

For Draw Call, DrawCall, SetPass, 合批 or shadow costs, [compare draw calls](references/draw-calls.md#compare-draw-calls) and [run the URP replay](references/draw-calls.md#run-the-urp-replay). Preserve the original and turned views. Report extra mesh memory and pixel mismatches alongside command counts.

For platform packaging, WebGL download, network or CPU verification, [select a platform](#select-a-platform) first.

For game art optimization and continuations, [open every sheet before reviewing individual images](../unity-procedural-art-skill/references/image-review.md#work-through-the-whole-game). Automatically repeat this on texture or importer additions and edits with `--asset` or `--changed`. Verify all eight methods and check the final review with `--check`. Keep the current framework and respect explicit read-only scope.

For the optimization website or optimization examples, open [the interactive comparisons](https://qinbatista.github.io/qin-optimization-skill/). For game-specific websites, keep using the [local game review](../unity-game-assets-list-skill/GUIDE.md#open-asset-review-mode).

| When reviewing | Read |
| --- | --- |
| Evaluate a procedural replacement for a baked image or flipbook | [Unity Procedural Art](../unity-procedural-art-skill/GUIDE.md#choose-an-operation) for matched appearance and a comparison of texture and runtime costs. |
| WebGL texture compression, quality selection or an asset website with optimization requested | [Test quality tiers](references/webgl-tiers.md#from-resource-review-to-a-measured-change) and compare the real browser frames and selected payloads. |
| WebGL first download, compressed Player size or a CI size regression | [Measure each change](references/webgl-size.md#measure-each-change). Use strict checks on the final files, report the three gzip byte counts separately from deferred downloads and [verify first use](references/webgl-size.md#verify-first-use). Follow the project's own exclusions and budgets. |
| A WebGL program or framework exceeds its budget | [Trace native modules](references/webgl-size.md#trace-the-program-and-framework). Compare the compressed code subtotal, data floor and actual module registrations. |
| Existing Canvas controls, repeated uGUI updates or extra raycast hits | [Unity uGUI](https://github.com/qinbatista/qin-unity-skills/blob/master/unity-ugui-skill/SKILL.md#choose-an-operation) for small verified changes within the existing structure. |
| Large mobile package, memory termination, menu art in gameplay or a full content audit | [Mobile content review](references/mobile-content-review.md) |
| A group seems too large for the visible choices, or the user asks whether every shipped asset is used | [Reconcile shipped bytes and prove use](references/mobile-content-review.md#reconcile-shipped-bytes-and-prove-use) |
| SO startup, file stalls, cloud receipt queues or bursts of replicated fields | [Storage costs and measured workloads for all six modes](https://github.com/qinbatista/qin-unity-skills/blob/master/unity-code-skill/references/so-data-controller.md#audit-storage-cost-by-mode). |
| Add or configure adaptive FPS for an iOS or Android game | [Mobile frame pacing](references/mobile-frame-pacing.md) |
| An `Update` loop scans every actor, or managed allocations recur | [Frame work and managed allocations](references/runtime-code.md#frame-work-and-managed-allocations) |
| Frequent spawns, destruction, or a pool that keeps growing | [Spawn and retire](references/runtime-code.md#spawn-and-retire) |
| Loading stalls, Addressables instantiation, or memory left after scene exit | [Load and release content](references/runtime-code.md#load-and-release-content) |
| Many similar objects, followers or characters | [Choose the simulation owner](references/simulation-and-effects.md#choose-the-simulation-owner) |
| Objects affect each other, hit a player or need pickup behavior | [Choose a collision model](references/simulation-and-effects.md#choose-a-collision-model) or [simplify a ground pickup](references/simulation-and-effects.md#simplify-a-ground-pickup) |
| Concurrent explosions, expensive shaders or particle overdraw | [Reuse an impact effect](references/simulation-and-effects.md#reuse-an-impact-effect) or [reduce shader and VFX cost](references/simulation-and-effects.md#reduce-shader-and-vfx-cost) |
| Optimize all game artwork, including the remaining small images | [Run the per-image review](../unity-procedural-art-skill/references/image-review.md#work-through-the-whole-game) and verify net delivery, visual quality and runtime cost. |
| Decide whether game art can be optimized | [Trace actual use and alternatives](../unity-game-assets-list-skill/GUIDE.md#review-and-optimize-textures) before format tuning. |
| Audit the game for similar buttons or compare shared frames, icons and Repeat tiles | [Unity UI Art Optimization](../unity-ui-art-optimization-skill/GUIDE.md#choose-an-operation) for reusable artwork and a measured comparison. |
| Repeated world art, resizable UI or a large sprite import | [Replay the image optimization examples](references/performance-cases.md#replay-the-image-optimization-examples). |
| Compare game builds, request latency or retries | [Run a matched comparison](references/measure-and-verify.md#compare-game-builds-and-api-changes) |
| A frame spike has no known cause, or a proposed improvement needs proof | [Compare the same workload](references/measure-and-verify.md#compare-the-same-workload) |
