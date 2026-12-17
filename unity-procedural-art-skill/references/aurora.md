# Aurora fidelity replay

## Replay the aurora

![Unity Aurora comparison with three rejected variations](../assets/aurora-comparison.png)

The upper pair shows the unmodified FlowSky2D Aurora and a generated preset sharing its procedural source. The lower row shows three rejected substitutions. This still illustrates a single instant. Scores use the entire sequence of lossless Unity samples.

The reference is the existing four-second sky loop. Three luminous curtains move above a quieter field of stars. Check the bright lower curves, the order of the green and blue edges at crossings, the vertical rays travelling through each band and the staggered star flicker. The source already uses zero image textures. This replay verifies creation and fidelity. It establishes no reduction in shipped bytes.

1. Use a new disposable Built-in Unity project with graphics and the Unity Test Framework in a tagged run. For the measured case use Unity 6000.7.0f1, Gamma, Metal, a blank scene and the image conversion, IMGUI, physics and JSON modules. Put an empty `.qin-procedural-test` marker at the receiver root. Set `SKILL` to this Skill, `PROJECT` to the disposable project and `RUN` to the tagged directory. Copy the sibling Unity Effects `assets/FlowSky2D` folder to `Assets/FlowSky2D` with metadata.
2. Copy both [replay files](../scripts/replay/ProceduralArtReplay.cs) including the [test assembly](../scripts/replay/Qin.ProceduralArt.Replay.asmdef) under `Assets/Editor/ProceduralReplay`. Use the [preset recipe](../assets/aurora.json) and generate into a fresh location.

~~~sh
python3 -B "$SKILL/scripts/generate_surfaces.py" --recipe "$SKILL/assets/aurora.json" --output "$PROJECT/Assets/Generated" --shared "$PROJECT/Assets/FlowSky2D"
export QIN_PROCEDURAL_CAPTURE="$RUN/captures"
~~~

3. Run the project's background Edit Mode runner with filter `ProceduralArtReplay.CompareAurora`. The test enters Play, instantiates the original and generated Prefabs independently and advances their clocks at 30 fps. Check the passing test result and use the returned folders. Compare the candidate against the original for `dark`, `light` and `transparent`. For `dark` also compare each of `freeze`, `shift` and `tint` as the candidate. Each control must fail.
4. Inspect full-size moving crops at the crossings as well as the complete image. Match the unmodified game on every planned target before adopting a version there. Do not copy tests or review media to a game.

### Measured result

Each take contains 150 samples at 640×360. The loop returns from frame 16 to the same sustained phase at 136, stops at 137 and clears by the end. There were 119 moving steps inside the steady loop. An earlier neutral color wrapper changed one pixel by one level on frame 9 over dark and frame 13 over white. The generator now uses the original shader for neutral presets. Only an authored adjustment needs the extra [tint and mirror shader](../assets/ProceduralSurface.shader).

| Paired capture | Changed frames | Peak changed pixels in one frame | Result |
| --- | ---: | ---: | --- |
| Generated preset against the original, three backdrops | 0 of 450 | 0 | Matched |
| Freeze on frame 45 | 100 of 150 | 146,835 | Keep original |
| Advance by 0.25 seconds on frame 34 | 111 of 150 | 131,621 | Keep original |
| Apply the Dusk tint | 144 of 150 | 127,284 | Keep original |

For standalone generation, repeat setup in a second empty receiver without copying FlowSky2D. Use `--test-set --output "$PROJECT/Assets/Generated"` in place of the recipe and shared-runtime arguments. Use a fresh capture path and `ProceduralArtReplay.CheckGeneratedSet`. This checks each serialized subject, shared player, supported shader, absent texture slots, visible exposure at 1.2 seconds and retirement. Only the aurora has the full paired fidelity sequence here.

## Compare a pair of takes

~~~sh
python3 -B "$SKILL/scripts/compare_motion.py" --original "$QIN_PROCEDURAL_CAPTURE/dark/original" --candidate "$QIN_PROCEDURAL_CAPTURE/dark/candidate"
~~~

For another deterministic Unity effect provide separate original and replacement recordings. Use the [replay's Take fields](../scripts/replay/ProceduralArtReplay.cs) in each `take.json`. Record `schema` as `qin-procedural-capture/1`, subject, camera, backdrop, editor, platform, api, colorSpace, source, revision, width, height, fps, frames, loopStart, loopFrames and stopFrame. Use an actual dependency or content revision for each source. Use zero for both loop fields on a non-looping event. The stop frame is the first sample of retirement. Supply `empty.png` from the disabled draw plus contiguous full-size 8-bit RGBA PNGs starting at `0000.png`. Use one backdrop per pair.

Exit 0 means the sampled pixels match and the effect still needs review in context. Exit 1 retains the original on visual or timeline failure. Exit 2 means the evidence is unusable. The comparison never writes game files. A two-level tolerance applies only to the original's own repeated phase for floating-point clock drift. The source-to-candidate comparison always checks every RGBA channel exactly. Independently inspect the real wrap transition, direction, tail and apparent brightness at normal speed.
