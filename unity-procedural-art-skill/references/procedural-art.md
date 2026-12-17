# Procedural artwork in Unity

## Trace the actual draw

Identify the effect by its visible action and location. Inspect the actual scene, Prefab, selected state, camera, render pipeline and material slot. Capture the original at its real scale. Identify the trigger, loop or impact, transition and stop. Check overrides, sorting, masks and animation. A still establishes one pose. Obtain the original playback before judging motion.

For a saved Unity owner use Python 3.11+ with Pillow. Set `SKILL` to this directory's parent, `GAME` to the Unity project and `RUN` to its tagged workspace. Repeat `--path` to trace more owners.

~~~sh
python3 -B "$SKILL/scripts/trace_effect.py" --project "$GAME" --path Assets/Environment/Night.prefab
~~~

For a whole game, replace the path arguments with `--all-effects`. It checks materials, VFX assets and serialized particle hosts under Assets, including test and Editor content. Follow `incoming` to distinguish an active effect from a demo or an unbound material. Use matching clock hints to locate moving surfaces. Include the [frame player review](frame-animation.md#trace-frame-players) for game-wide audits and baked motion. Search the game code separately for runtime-created draws.

The read-only trace follows serialized references and local shader includes. It lists materials, shader code, particle owners, images and clock hints. Check each relevant draw in isolation and on its backdrop. Inspect scripts, binary imports, driven shader properties, VFX overrides and external includes separately. An empty image list cannot prove zero texture use. An effect texture may only store a mask or noise. For an image, go through the game-use trace to its renderer before deciding which pixels can go. Keep procedural, image and mixed contributors separate in a whole-game audit.

## Separate the visible layers

Choose the simplest mechanism that reproduces the reference in the receiving renderer.

| Observed behavior | Try first | Preserve or check |
| --- | --- | --- |
| Continuous aurora, gleam, radial halo or color ramp | Shared material with a smooth envelope, color stops and a phase clock | Silhouette, band order, filament detail, speed, alpha falloff, dark and bright composites |
| Sparks, drifting leaves, falling particles or contact bursts | Verify the [VFX Graph target](frame-animation.md#choose-a-replacement) and trace any existing emitter | Local versus world simulation, trajectory, seed, spawn budget, depth, collision and tail |
| Ribbon attached to moving anchors | A strip mesh or trail with distance-based UVs | Width in the chosen space, bends, occlusion, moving endpoints and release |
| A highlight over a portrait, logo or painted silhouette | Preserve the unique base or a small mask. Generate just the light in the existing pass | Text, facial detail, branding, authored edges, mask and color space |
| Flat reusable UI or a repeated patterned strip | Prefer a shared fill, tint, tile or sliced Sprite when sufficient | Four corners, minimum size, seams and geometry cost |
| Actor-specific animation, fluid contact or parallax | Reuse the owning animation, depth layers or simulation | Preserve real state and interactions. A timed surface cannot solve contact physics. |

For a new subject, identify its characteristic features before choosing a donor. Use the [effect case procedure](https://github.com/qinbatista/qin-unity-skills/blob/master/unity-effects-skill/references/effect-cases.md#select-a-case-for-each-job). Separate steady shapes from transport and variation. Anchor in object, screen or world space deliberately. Sample a bounded phase with continuous derivatives at the wrap. Keep layer speeds physically consistent with the camera. Test individual layers before blending. Use the receiving pipeline's supported passes and the game's own event clock. Test early interruption, disabled owners, pooled replay and overlapping instances.

For a curved aurora, follow the lower edge along the horizon and measure its bends. Vary height above each curve. Move individual vertical filaments through the curtain, vary hue with height, and decouple distant star motion. Match colors after blending. Changing only the brightness of a fixed silhouette will miss the moving folds. Use physical particles only when the reference needs independent trajectories.

## Generate a surface family

Use the [generator](../scripts/generate_surfaces.py) for phase-driven, flat XY effects. It reuses the [24 named subjects and existing player](https://github.com/qinbatista/qin-unity-skills/blob/master/unity-effects-skill/references/flow-sky-2d.md#pick-a-subject). It does not infer a shader from a screenshot. For an unmatched subject, author its own layers with the procedure above. Keep existing 3D, UI and particle hosts in their original space.

~~~sh
python3 -B "$SKILL/scripts/generate_surfaces.py" --recipe "$SKILL/assets/aurora.json" --output "$RUN/Sky"
~~~

Start from [the two presets](../assets/aurora.json). The sample includes a deliberately different color control. Keep only requested presets for a game. Set a stable `family` and unique `name` with letters, digits and underscores, starting with a letter. Use the serialized enum spelling for `subject`. Set `seconds` per cycle or cast. Defaults are four and 2.4 respectively. Optional `tint` is RGBA from zero to one, `exposure` is in stops from −4 to 4, and `mirror` is a boolean. Leave all neutral for a reference match. Reusing a family and name preserves GUIDs across regenerations. Never install two copies of that identity.

Generate to a fresh path. The standalone output supplies the common player, assembly and shader code once. With an installed runtime, pass `--shared` pointing to its verified directory. For an existing original `FlowSky2D` runtime, generate sibling folders in the staged copy. The first custom family supplies the adjustment shader to subsequent families. Keep that shader, its metadata and this relative layout on import. Check for GUID and assembly collisions in the receiving project. A material and prefab pair is generated per named preset. Share a single instance or material across identical uses where suitable.

Use the Built-in pipeline mesh at its authored 16:9 aspect. Set the sorting and camera for its real location. A game controls playback with `Play`, `Stop` and optional explicit `Advance`. Use the generated Prefab directly for its configured subject. Keep the runtime free of test code, captured sequences and videos. Verify compatibility separately for URP, mobile and WebGL.

## Verify appearance and motion

1. Freeze the accepted source and its provenance. Capture both versions in Unity with the same lens, viewport, backdrop, color space, position, clock, trigger and seed. Include dark, light and transparent passes, the real composite and an empty view. Cover all states, the entire cycle including its join, transition and tail. Repeat at the largest and smallest intended sizes. Check fractional scaling, occlusion and overlapping draws.
2. For deterministic captures run [the exact comparison](aurora.md#compare-a-pair-of-takes) on each pair. A single changed RGBA sample blocks a match. For stochastic effects, [compare the moving cues](https://github.com/qinbatista/qin-unity-skills/blob/master/unity-effects-skill/references/rendering-and-verification.md#compare-the-native-effect-with-the-original) across controlled seeds and typical gameplay. Do not lower thresholds to excuse a visible failure.
3. Watch both at normal speed and compare corresponding stills and close-ups. Check contour, brightness ordering, small saturated lines, alpha, rhythm, direction, local motion and seams. A perfect repeat of the wrong reference is still wrong. Freeze a local driver, shift its time or change its tint as negative controls. If a deliberately wrong version passes, repair the comparison first.
4. Count the distinct textures, masks, geometry, shader variants and material dependencies that remain. Measure draws, GPU time, overdraw, memory and simultaneous effects under the same load. A fullscreen procedural shader can cost more than a small texture. Claim a package saving only with matched delivery evidence. Preserve unresolved or higher-cost art.
5. For an approved change only, verify all existing callers, fallbacks, state transitions and the mounted game before switching. Retire old inputs only after the game-use checks clear every reference. Restore the original if any essential cue fails. Report what matched, what failed, the tested runtime and unresolved targets.
