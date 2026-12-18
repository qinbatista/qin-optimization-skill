# Reduce frame animation assets

## Trace frame players

Start with the visible event. A game-wide art review includes this inventory, the image-use scan and [the effect trace](procedural-art.md#trace-the-actual-draw) on the same revision. A feasibility review is read-only. For one asset, follow its game consumers to the player and select those files. For a whole project run the following from a tagged workspace with Python 3.11+ and Pillow. Set `SKILL` to this Skill and `GAME` to the saved Unity project.

~~~sh
python3 -B "$SKILL/scripts/sweep_effects.py" --project "$GAME" > "$UNITY_TASK_RUN/effects.json"
~~~

[The sweep](../scripts/sweep_effects.py) runs all three scans and rejects a revision change. Pass `--audit "$REVIEW/audit.json"` for a matching WebGL release. Read `delivery.fileBytes` for local and remote download totals. The image rows sort by Unity packed bytes, with unknown sizes last. Never total image rows as HTTP transfers. Inspect each shared image once across all its hosts. Verify possible Spine pages in `spinePageHints` against the actual skin and material. Host links establish candidates, not the exact texture used by an individual emitter. Check the independent frame and effect inventories even for hosts with no mapped image.

For game-wide optimization, [inspect every image and check coverage](image-review.md#work-through-the-whole-game). Use the same pass for static artwork and effects. [Check packed boundaries](image-review.md#verify-each-trial) and every shared consumer before accepting a reconstruction.

For a frame-only inventory run `python3 -B "$SKILL/scripts/review_frames.py" --project "$GAME" --all-frames`. Replace `--all-frames` with repeated `--path` arguments for exact files under Assets. [The scanner](../scripts/review_frames.py) reports saved hints. Match `sourceInputsFingerprint` with the other scans. Resolve active scenes, Prefab variants, timing scripts and dynamic loads before choosing a candidate.

| Saved signal | Resolve in the actual player |
| --- | --- |
| Sprite curve | Follow the clip binding, Sprite GUID and local ID, override controller, transitions, events, state swaps and null keys. Check scripts that advance an array directly. |
| Spine clip | Combine setup and timed slot attachments across **all** clips in that skeleton. Keep the original key times, hides and holds. Resolve logical names to atlas paths, skin, page, rotation, trim, pivot and mesh. The same name in a second skeleton has an independent lifetime. |
| Enabled Particle System sheet | Use the component file ID to check its renderer. Distinguish grid from Sprite list. Check row selection, FPS, lifetime or speed curve, cycles, start frame, seeds, end clamps and material UVs. A cell count cannot establish the order. |
| VisualEffect component or graph | Resolve overrides and the active Output. Follow frame indices, blend, motion vectors, texture arrays, masks and shader inputs. The presence of a graph in Assets cannot establish use. |
| Missing or manual | Inspect native curves, scripts, imported or binary clips, runtime skins, sequence/linked meshes, timelines, generated materials, project tables and packages. Check Shader Graph and custom HLSL even when there is no frame player in the report. |

`unobservedRegions` means no matching setup or slot key in the supported single-default-skin Spine 4 JSON subset. Keep these as leads. An alias, shared page, mesh deformation, runtime attachment, downloadable skin, code-generated name or external lookup can still select the region. Protect unresolved uses. The scanner never edits files.

## Choose a replacement

For each sequence, record the action, camera, draw size, rate, trigger, frame holds, loop points, event markers, interruption, stop and last visible frame. Separate unique artwork, repeated views, lighting and independently moving elements. During authorized optimization, prototype the best compatible alternative in a copy and record why the others fit or fail. Retain the original when the evidence is incomplete.

1. **Particle System.** For sparks, spray, trails or debris in Built-in or WebGL, start with the existing emitter. Match its seed, simulation space, sub-emitters, start delay, bursts, velocity, size and color curves, renderer, bounds, sorting and pooling. Let particles move while a small shared mask or a radial shader shapes each sprite. Preserve the original time source, pause and reset. Verify the live renderer and draw cost before removing a sheet.
2. **VFX Graph.** For graph-based systems and supported targets, check [Unity VFX](https://github.com/qinbatista/qin-unity-skills/blob/master/unity-vfx-skill/SKILL.md#choose-an-operation). Verify the installed packages, active render pipeline and quality overrides, color space, target API, compute and buffer support on the intended device. `graphInputs` gives saved hints only. Check the [versioned requirements](https://docs.unity3d.com/Packages/com.unity.visualeffectgraph@17.3/manual/System-Requirements.html) against the installed version. Keep Built-in and WebGL projects on compatible rendering paths. Do not migrate the pipeline or add dependencies just to shrink a sheet. Record incompatibility and try the next applicable option. In a supported receiver fit spawn, velocity, size, color, lifetime, collisions and bounds to measured motion. Use a shared small mask when possible. Verify a saved `.vfx`, a live `VisualEffect`, its Output, the moving driver, seed changes, tail and reuse. Testing a legacy Particle System alone cannot establish VFX Graph support or parity.
3. **Shader math.** For a radial wave, dissolve, scrolling highlight or UV distortion, measure shape, time and opacity from the reference. Feed [the existing material pass](https://github.com/qinbatista/qin-unity-skills/blob/master/unity-shader-skill/SKILL.md#choose-an-operation) the original local clock or frame index. Preserve discrete holds and pauses. Reuse a silhouette or noise mask when a pure formula loses detail. A smooth circle can miss a broken halo even at the correct radius. Inspect additive blending, premultiplied alpha, masks, atlas padding and neighboring pixels.
4. **Fewer Blender views.** Use an authorized model or reconstruct the geometry for a recurring 3D pose. Lock pivot, projection, perspective, materials, lighting, crop, transparency, color transform and motion blur. Bake the reference sequence, then render only distinct views or key poses including reversals, impact, silhouette changes and extremes. Map every original tick to a proven view or to a tested transform of the actual geometry. Include motion on both sides of each join. Reverse reuse requires identical geometry, lighting, trails and blur in both directions. Retain intermediate views where parallax, speculars, occlusion or deformation diverge. Never drop every other frame by default or cross-fade unrelated silhouettes.
5. **Reuse or retain.** Preserve authored text, faces, distinctive breaks and non-repeating hand animation. Reuse exact poses at their original timestamps. Split static, animated and generated layers only where the existing receiver supports it. Preserve Canvas hierarchy, masks, inputs, sorting, bindings, pivot and renderer. Keep mixed UI hosts with their original owners.

For repeated additive frames, try reconstructing color from a compact key map and a time curve. When packing repeated blocks, verify every decoded address, keep data textures linear and point sampled, then interpolate decoded colors inside each tile. Measure the combined download including the new lookup, extra texture reads and the worst overlapping effects. A smaller uncompressed texture can compress worse in the release. Keep unique motion, fine branches and faces when the approximation loses detail.

### Accept a change

- Watch independent Unity captures at gameplay speed, scrub every distinct pose and sample both sides of events. Compare holds, acceleration, overlaps, two cycles, wrap, cancellation, pooled reuse and retirement. Match camera, seed, color space, backdrop and actual sizes. Check dark, bright and transparent composites, fractional scale and the mounted control. Include a known bad control.
- Use [matched takes](aurora.md#compare-a-pair-of-takes) for deterministic motion. A changed RGBA sample blocks an exact match. For varying simulations compare [timed cues across seeds](https://github.com/qinbatista/qin-unity-skills/blob/master/unity-effects-skill/references/rendering-and-verification.md#compare-the-native-effect-with-the-original). Reject visible seams, altered color, lost silhouettes, drift, freezes or a different tail. Preserve the source for any unresolved state.
- Recheck every atlas consumer, aliases, extrusion, filtering, mip levels and compression blocks after repacking. A cleared area can improve download compression while leaving allocated texture memory unchanged. Confirm removed references, equivalent fallback and restore paths.
- For a delivery decision measure matched builds separately with the current game, dependencies installed but unused, the first live graph, and the final candidate after old inputs are actually retired. Skip unsupported cases. Repeat the baseline to check drift. Keep target, profile, stripping, compression, scenes and grouping fixed. Track core download, remote groups, shared dependencies, code, variants and retained textures. Compare final released bytes with the starting game. Include first use, frame time, GPU memory, overdraw and overlapping instances in [the cost review](procedural-art.md#verify-appearance-and-motion). Never use Package Cache size as download cost.

## Test Spine reimport

Before sharing pages, inspect the installed Spine importer's filename and sibling rules. In some integrations, importing `effect.png` causes ingestion of `effect.atlas.txt` and overwrites a manually shared Atlas asset or material. A warm Editor session can hide this. Reproduce the actual import in a disposable receiving project.

1. Record atlas text, normal and blend material GUIDs, textures, blend page names, offsets, dependent SkeletonData and player membership. Save representative poses, including intervals where only additive light is visible.
2. If this importer would overwrite an intentional shared binding, isolate only verified offline regeneration inputs. For example, for an unreferenced `.atlas.txt` with no lookup by path, preserve the original descriptor and its metadata as `.atlas-source.txt` and update the owning generator. Keep live descriptors, GUIDs and the project's export convention intact. Check the actual integration before using this name. The sweep marks these archived region records `authoringOnly`. A serialized reference or dynamic path takes precedence.
3. Force reimport of all contributing PNGs, descriptors and skeleton sources in one batch. Save, rebuild twice, reopen and re-read dependencies. Require the same page references and blend keys, no revived old page in the release, unchanged geometry and matched poses. Revert on failure. Keep this check in the receiving project's build verification.

## Replay the frame cases

These original fixtures separate three questions. Can a formula replace all views, can fewer views preserve timing, and what does a live VFX Graph add on a supported target? Each needs its own evidence.

### Shader and Blender

| Example | Reference | Candidate | Control |
| --- | --- | --- | --- |
| [Ripple sheet](../assets/flipbook/Ripple.png) | ![Sheet at tick 22](../assets/flipbook/sheet.png) | ![Formula at tick 22](../assets/flipbook/math.png) | ![Skipped pose at tick 22](../assets/flipbook/sparse.png) |
| [Full rotation sequence](../assets/flipbook/Full.png) | ![Full at tick 22](../assets/flipbook/full-capture.png) | ![Reused view at tick 22](../assets/flipbook/keys-capture.png) | [Eight Blender views](../assets/flipbook/Keys.png) |

Use a fresh tagged workspace per example. Create a disposable Built-in project at `$UNITY_TASK_RUN/Project` with Unity 6000.3.6f1, Gamma, graphics enabled, WebGL build support, image conversion and asset bundle modules. Under `Assets/$UNITY_TEST_ASSET_TAG` place [the sheet shader](../scripts/replay/flipbook/RippleSheet.shader), [the formula](../scripts/replay/flipbook/RippleMath.shader) and [the view selector](../scripts/replay/flipbook/Crystal.shader). Put [FlipbookReplay.cs](../scripts/replay/flipbook/FlipbookReplay.cs) in its Editor subfolder. Run through the project launcher with `-buildTarget WebGL` and the selected `-executeMethod`.

- `FlipbookReplay.RunRipple` generates the 16-frame CPU reference. The shader computes coverage from squared radius, age and edge distance. The wrong control holds even-numbered poses across the next odd tick pair.
- For `FlipbookReplay.RunCrystal`, first run [the Blender bake](../scripts/replay/flipbook/bake_crystal.py) under the same workspace with a background Blender Python process. The measured session used Python 3.11, `bpy` 4.5.18 and NumPy 1.26.4. Run `python3 -B "$SKILL/scripts/replay/flipbook/bake_crystal.py"` in that environment. Cycles renders 16 reference frames and independently renders eight poses. The selector uses `min(i, 15 - i)` for these eight views only. It preserves both endpoint holds in the authored rocking motion.

Compare the full pair with [compare_motion.py](../scripts/compare_motion.py). Repeat for `light`. Substitute `crystals/full` and `crystals/keys` for the Blender pair. For the failure control use `ripples/sparse` against `ripples/sheet`.

~~~sh
python3 -B "$SKILL/scripts/compare_motion.py" --original "$UNITY_TASK_RUN/ripples/sheet/dark" --candidate "$UNITY_TASK_RUN/ripples/math/dark"
~~~

Both examples used 128×128 views, RGBA32, point sampling, no mipmaps, Metal Editor blits and two 32-tick loops at 30 fps followed by a clear. Each pose lasts two ticks. The captures above show tick 22. These tests cover opaque backdrop composites in the fixture. Validate transparency, real imports and device cost separately in a receiving game.

| Test | Changed frames on two backdrops | Matched LZ4 material bundles in bytes |
| --- | ---: | ---: |
| 512×512 ripple sheet to texture-free math | 0 / 130 | 68,223 to 18,631 |
| Hold every other ripple frame | 64 / 130 | Rejected before sizing |
| 512×512 crystal sheet to 512×256 with reversal | 0 / 130 | 156,024 to 87,563 |

Check `bundles/art` in each variant. Fresh project IDs and compression can change the exact byte totals. These are isolated bundles, with no estimate of savings in another game's full release.

### VFX Graph

![Native Embers graph on Metal at tick 120](../assets/flipbook/embers.png)

Use [the native graph trial](https://github.com/qinbatista/qin-unity-skills/blob/master/unity-effects-skill/references/particle-graph-replay.md#create-and-compare-the-five-effects) with trial 2. In this replay use a fresh `NativeVFX/Project` under the tagged run. The measured receiver used Unity 6000.7.0f1, Linear, URP, Shader Graph and VFX Graph 17.7.0, Test Framework 1.9.0 and Metal. For that version use the installed matching packages in place of the older launcher's pins. Copy the trial author and replay folders into separate Editor subfolders. Add the empty `.qin-graph-trials` project marker, set `QIN_VFX_TRIAL=2` and set `QIN_VFX_OUTPUT` to a fresh `NativeVFX/out`. Run `GraphTrialReplay.Configure`, then `QinParticleGraphAuthor.CreateAll`, then the graphics-enabled Edit Mode filter `GraphTrialReplay.ShowTrials` through the same project launcher.

All five graphs rendered, stopped and replayed. Embers peaked at 40 observed live elements with capacity 96. Its saved dependencies included one small mask. For a macOS measurement, place [GraphDelivery.cs](../scripts/replay/graph/GraphDelivery.cs) in `Assets/$UNITY_TEST_ASSET_TAG/Editor` and execute `GraphDelivery.Run` once with Mac Standalone support. Compare regular file bytes under each `Players/<count>/Sample.app` and check `packed.tsv` for the intended graph and mask dependencies.

| Scene with VFX Graph installed | App bytes | Added bytes |
| --- | ---: | ---: |
| Camera only | 82,594,425 | 0 |
| Embers | 82,681,669 | 87,244 |
| Embers, fountain, motes, leaves and rain | 83,068,805 | 474,380 |

This measures graph use in an already configured macOS receiver. It does not measure installing the package, WebGL delivery, removal of old art or fidelity to another animation.
