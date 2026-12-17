---
name: qin-optimization-skill
description: Review Unity runtime costs, game artwork and package size. Open the Unity optimization examples or a private game review. Route texture, UI reuse, effects, frame animation, mobile, CPU, GPU, WebGL, asset lifetime and Data Saver work to verified procedures.
---

# Qin Optimization

Follow the receiving game's rules, launch policy and test workflow. Use this checkout as the root of the four domains below. In each guide, `<skill>` means its own folder here. For a grouped installation this repository is always `~/.agents/skills/qin-unity-skills/Cache/remote-qin-optimization-skill/`. Run and maintain the code there. Use shared Unity authoring guides from the installed Qin Unity pack.

## Choose an operation

| Request | Start here |
| --- | --- |
| Optimization website, 优化网站, 看优化案例, 优化前后对比 | Open [the public comparison](https://qinbatista.github.io/qin-optimization-skill/) or the local [index.html](index.html). The site uses public examples only. |
| This game's images, specific assets, peak sizes, duplicates, scene IDs, player packages or a private asset website | [Game Assets List](unity-game-assets-list-skill/GUIDE.md#choose-an-operation). For the interactive game site use [review mode](unity-game-assets-list-skill/GUIDE.md#open-asset-review-mode). |
| Optimize the whole game's art, including small images | [Per-image decisions](unity-procedural-art-skill/references/image-review.md#work-through-the-whole-game). Trace each draw and review every numbered sheet before changing anything. |
| One-axis gradients, alpha fades, hover or pressed tabs, 单线渐变, 一根线, 渐变图, Repeat 拉伸 | [Test a single column or row](unity-ui-art-optimization-skill/references/reuse.md#reduce-a-gradient-to-one-line) on the current control, including dithered inputs. |
| Similar controls, repeated frames, slicing, tiling, colors and icons | [UI art](unity-ui-art-optimization-skill/GUIDE.md#choose-an-operation). Keep Canvas and Toolkit owners intact. |
| Moving light, shaders, procedural replacements, Spine, flipbooks and native comparisons | [Procedural art](unity-procedural-art-skill/GUIDE.md#choose-an-operation). |
| CPU, allocations, memory, loading, physics, rendering, mobile pacing, asset delivery, Data Saver and WebGL | [Performance](unity-performance-skill/GUIDE.md#choose-an-operation) and [casebook](unity-performance-skill/references/performance-cases.md). |

Start questions with a read-only assessment. Keep each game's outputs under its own ignored `Cache/temp-*/review/` or declared owner. Never upload a game, report, receipt, capture or path to the public comparison site. Compare the same workload on the same target. For visual changes use real Unity captures, state and motion checks as well as the intended cost. Finish with the [runtime review](unity-performance-skill/GUIDE.md#review-every-unity-task).
