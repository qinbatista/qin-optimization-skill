---
name: unity-ui-art-optimization-skill
description: Audit a whole Unity game for similar buttons, repeated artwork, size or color variants, tiled backgrounds and shared frames. Use for material reuse, Repeat, shader tint, swappable icons, block-aligned 9-slice and Unity seam, color and bundle checks in uGUI and UI Toolkit.
---

# Unity UI Art Optimization

**Project rules come first.** Follow the project's rules and registered workflows. Use the [standalone CLI gate](https://github.com/qinbatista/qin-unity-skills/blob/master/unity-code-skill/references/unity-cli.md#standalone-cli) when permitted and no project or registered shared owner governs Unity CLI.

Trace the actual image, control, sizes, states and atlas. Check build inclusion when delivery evidence is needed. Keep the current renderer and owners. Existing Canvas controls follow [Unity uGUI](https://github.com/qinbatista/qin-unity-skills/blob/master/unity-ugui-skill/SKILL.md#choose-an-operation). Never migrate them to UI Toolkit or change their hierarchy, Prefabs, bindings or hit targets. Demonstrate additional layers in a disposable example when the existing control lacks those slots.

Use [Unity Tech Explain](https://github.com/qinbatista/qin-unity-skills/blob/master/unity-tech-explain-skill/SKILL.md) for explanations. [Review runtime costs](../unity-performance-skill/SKILL.md#review-every-unity-task) and [share reusable improvements](https://github.com/qinbatista/qin-unity-skills/blob/master/unity-code-skill/references/contributing.md#submit-a-skill-change).

## Choose an operation

| Request | Procedure |
| --- | --- |
| Split a UI screenshot or work with a reference art style | [Open Qin Artstation via Unity Assets](https://github.com/qinbatista/qin-unity-skills/blob/master/unity-assets-skill/SKILL.md#admit-artwork-and-textures) for "UI拆分" or "画风". |
| Optimize a whole game without a list | [Inspect every image and test each candidate](../unity-procedural-art-skill/SKILL.md#choose-an-operation). Include controls and motion beyond the examples. |
| Optimize animated buttons, flipbooks or a moving layer without an image | [Unity Procedural Art](../unity-procedural-art-skill/SKILL.md#choose-an-operation) to test VFX Graph, shader math or fewer Blender views in the existing host. Preserve static detail and all control structure. |
| Review a game, find similar buttons or compare size and color variants without a file list | Start with [Game Assets List](../unity-game-assets-list-skill/SKILL.md#review-and-optimize-textures) and [discover reuse](references/game-audit.md#audit-a-whole-game) without a build. | |
| Decide if repeated art can ship or test a retained original | [Run native comparisons](references/game-audit.md#run-native-comparisons) on a copy. [Evaluate each family](references/game-audit.md#evaluate-each-family) and [replay the public audit](references/game-audit.md#replay-the-public-audit). |
| Generate icons in several colors, ranks, sizes or portraits | [Design the reusable pieces](references/reuse.md#design-the-reusable-pieces). |
| Optimize an existing frame, background or baked icon family | [Extract exact candidates](references/reuse.md#extract-exact-candidates) with the [offline tool](scripts/compact_ui.py). |
| Optimize a compressed border or check its four corners | [Compare compressed frames in Unity](references/reuse.md#compare-compressed-frames-in-unity). Retain the original on any mismatch or incomplete comparison. |
| Choose between stretching, Repeat and shader tint | [Bind to the existing renderer](references/reuse.md#bind-to-the-existing-renderer). |
| Show real savings or reject a change | [Measure the tradeoff](references/reuse.md#measure-the-tradeoff) and [replay the Unity example](references/reuse.md#replay-the-unity-example). |

For sliced frames require a fresh native comparison before any replacement. For every candidate, [measure the tradeoff](references/reuse.md#measure-the-tradeoff) and [check asset admission](https://github.com/qinbatista/qin-unity-skills/blob/master/unity-assets-skill/SKILL.md#admit-artwork-and-textures) before changing game assets.
