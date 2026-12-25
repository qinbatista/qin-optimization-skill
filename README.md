# Qin Optimization for Unity

[Version 1.14.0](VERSION)

Start with the installed Qin Unity pack. Open **unity-performance-skill/assets/CaseLibrary/index.html** locally, or run **python3 -B unity-code-skill/scripts/optimization_link.py site** from the pack root. Use the numbered picker, Previous, Next and Resume. These demos have no hosted site.

[Project map](references/README.md) · [Local reference index](references/index.html#sites) · [Project directories](references/index.html#paths)

The car viewer reads locally packaged previews. The original 1280×720 run supplies the measured values. For a separate source checkout, [fetch the complete recording directory](references/README.md#preview-a-case).

[Automatic sprite atlas trials](unity-performance-skill/references/draw-calls.md#optimize-sprite-atlases) cover even a single icon or a plain player build. Replay the [WebGL badge board](examples/draw-calls/sprites/README.md) with its generated inputs.

[Compare 3D lighting](examples/car-lighting/README.md) on an actual URP car. Start with render scale, then inspect direct light, mixed baking, reflections, paths and Volumes. [Check a saved comparison](unity-performance-skill/references/lighting-results.md#verify-a-lighting-run) before reusing it.

[Trace scene and UI costs](unity-performance-skill/references/draw-calls.md#audit-the-whole-frame) across source files, loaded components and submitted passes. Check both orientations in the [Canvas replay](examples/draw-calls/README.md#reproduce-the-canvas).

[Compare Draw Calls](unity-performance-skill/references/draw-calls.md#compare-draw-calls) with the [two-angle URP grid](examples/draw-calls/README.md). Inspect current and candidate command counts, mesh memory and native RGB captures. Keep private game measurements with the receiving project.

The private Unity asset library has two tabs on one page. Both tabs use only the selected release. Assets opens the local and remote delivery grids. Switch to [Suggestions](unity-game-assets-list-skill/references/visual-review.md) for side-by-side UI groups, consolidation, Shader and VFX options. Priority highlights material leads. Review whole duplicates, matching regions and shared UI parts. Compare source and packed sizes with import and display dimensions. Small effects stay under Reference. Open a group to see what to keep. Check loose files separately in a project audit. Read sizes from left to right, from source files to the platform build. Browsing is read-only.

Git installations [check for updates](scripts/companion_update.py) on first Skill use each local day. Qin Unity and direct Skill use share one check. A new commit on the official `main` advances a clean checkout by fast-forward only. Unchanged or offline installations keep working locally. Set `QIN_SKILLS_OFFLINE=1` to skip checks.

[Interactive comparisons](index.html) · [Skill menu](SKILL.md) · [Qin Unity](https://github.com/qinbatista/qin-unity-skills) · [Verification](skills/ai-index/verification.md)

One repository owns Unity optimization procedures, executable tools, the private review galleries, public measurements and their regression tests.

[Compare empty, single-pass and Canvas WebGL players](examples/webgl-floor/README.md) across Unity 6.3 and 6.7, Built-in and URP. The example measures cold responses and replays the actual ZIP.

| Area | Examples |
| --- | --- |
| [Performance](unity-performance-skill/GUIDE.md) | CPU, GC, object lifetimes, physics, rendering, mobile pacing, WebGL delivery and Data Saver |
| [Game assets](unity-game-assets-list-skill/GUIDE.md) | Trace consumers, inspect local and remote content, calculate texture budgets and inspect a build or live WebGL gallery |
| [UI art](unity-ui-art-optimization-skill/GUIDE.md) | Compare frames, color variants, icon layers, [one-line gradients](unity-ui-art-optimization-skill/references/reuse.md#reduce-a-gradient-to-one-line), tiled backgrounds and compressed nine-slices in Unity |
| [Procedural art](unity-procedural-art-skill/GUIDE.md) | Review every image, trace effects, evaluate shader or animation substitutions and check motion |

[Artwork optimization](unity-procedural-art-skill/references/image-review.md#work-through-the-whole-game) starts with all numbered sheets, then checks each image for repeat, compression, nine-slice, reuse, splitting, shaders, motion and delivery. During asset intake the same scan compares a changed image against the whole library and rechecks its consumers. The coverage check reports omitted methods, stale evidence and unfinished trials.

## Use through Qin Unity

Install [Qin Unity](https://github.com/qinbatista/qin-unity-skills#install-the-global-skill-pack) and ask for the same operation as before. The first request for companion tools uses Git to clone the public repository into **`~/.agents/skills/qin-unity-skills/Cache/remote-qin-optimization-skill/`**. Use this checkout for edits and execution on every platform. A normal request reuses it, including local changes. No separate Skill installation is needed.

Use the installed `unity-code-skill/scripts/optimization_link.py` with Python 3.11 or newer. The `setup` command resolves the repository, `site` opens the offline library before any checkout lookup, `path` checks the checkout without downloading, and `update` advances a clean main branch by fast-forward only. Legacy Python entries use the same checkout. Use `python -m pip install -r requirements.txt` inside an isolated interpreter for direct domain commands and tests. Use a project's own launcher for Unity work.

## Review evidence

Use the [case replay notes](examples/performance-cases/README.md) to match a symptom to a tool, reproduce the measured input and check when to keep or revert a change. The [native runner](unity-performance-skill/references/performance-cases.md#run-the-installed-casebook) supports Unity 6000.6.7f1 and 6000.7.0f1 with separate package pins.

Drag the divider in [the local viewer](index.html) or open `index.html` offline. Check the [woodland captures and editable prefab](examples/image-optimization/README.md), [UI reuse and rejected candidates](unity-ui-art-optimization-skill/references/reuse.md), [frame comparisons](unity-procedural-art-skill/references/frame-animation.md) and [performance cases](examples/performance-cases/Verification.json). Each number describes that workload and metric. Remeasure any change in the receiving game.

For a game's own review, follow [the private review workflow](unity-game-assets-list-skill/GUIDE.md#open-asset-review-mode). Reports stay in the selected game's ignored Cache. The local viewer displays checked-in examples. It has no upload or remote build service.
