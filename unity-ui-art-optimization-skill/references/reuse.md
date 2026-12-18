# Reuse UI artwork

Work from the receiving game's control, bound Sprite, importer, atlas, supported sizes and target build. Preserve the renderer, hierarchy, references and input. Extra layers belong in new artwork with suitable slots or an isolated comparison. A one-Image Prefab stays intact. Leave its proposed split in the comparison unless a separate structural change is explicitly requested.

## Design the reusable pieces

For a family of portraits, author the common pieces once. Record the frame, fill, tint, portrait ID, content rectangle and layer order per variant. Ask for a new transparent portrait at the largest painted size, with the same crop and optical center. Keep the border, badge, lettering, baked shadow and background out of that request. Reuse by identity across variants. Rebind the current portrait and reset the tint on pooled rows.

| Content | First candidate | Protect |
| --- | --- | --- |
| One solid color | Existing white graphic and its shader tint | Alpha, gradients, disabled and hover states |
| Single-axis color or alpha gradient | [Extract a full-length row or column](#reduce-a-gradient-to-one-line) | Endpoints, alpha, texture wrap and the original rectangle |
| Flat stretch band with fixed corners | Nine-slice the frame. Preserve each corner and its falloff, then one matching guard pixel per side and one stretch texel in the middle | Minimum size, stroke width, radii, asymmetric cuts and bilinear filtering |
| Repeating material or pattern | One complete tile at design density, including its phase | Opposing seams, partial cells, compression blocks and scale |
| Unique picture, logo or face | One independent foreground with transparent margins trimmed to its registration | Aspect ratio, mask and intended overlap with the rim |
| Highlights, diagonal ornament, text or gradients crossing a cut | Keep the authored artwork or obtain clean layers | A visually similar rectangle cannot prove repeatability |

An uncompressed one-pixel stroke can use a 5×5 sample with two-pixel cuts. For a target build [derive the cuts from the actual blocks](#compare-compressed-frames-in-unity). A rounded corner needs more. Treat each axis separately during design. Stretch only through a constant run. A repeated motif needs tiling to keep its spacing. Body color and a portrait should be independent even when the first version has only one palette.

## Extract exact candidates

Use Python 3.10+ and Pillow 9.1+ in the project's tagged scratch run. Pass absolute paths to [compact_ui.py](../scripts/compact_ui.py) and new local output directories. The tool accepts static 8-bit RGB or RGBA PNGs and never edits sources or import settings. Use ordinary sRGB artwork and check color profiles separately.

```sh
python3 -B "$skill/scripts/compact_ui.py" slice "$art/short.png" "$art/tall.png" --output "$UNITY_TASK_RUN/frames"
python3 -B "$skill/scripts/compact_ui.py" tile "$art/pattern.png" --output "$UNITY_TASK_RUN/tiles"
python3 -B "$skill/scripts/compact_ui.py" icon --side 94 "$art/first.png" "$art/second.png" --output "$UNITY_TASK_RUN/icons"
```

- `slice` requires full identical rows and columns crossing the center, with room for guards on both axes. Its output is provisional until [Unity checks the compressed frame](#compare-compressed-frames-in-unity). It records borders in Unity order, left, bottom, right, top. Full-size reconstruction must match every decoded RGBA byte. For a single stretch axis [check the existing caps](#keep-an-existing-pair-of-caps). Review decorative dividers and off-center strips separately.
- `tile` finds the smallest exact whole period in each direction, retaining the other dimension when only one repeats. Keep that dimension fixed. A cropped final cell belongs in the rendered test. An incomplete input pattern, a seam hidden by a mask or a lossy approximation cannot establish a seamless tile.
- `icon` accepts a centered, fully opaque square patch inside a uniform-color silhouette. Include a pixel of the matte around the subject and align the crop with target compression blocks when possible. The output is a white alpha mask, its tint and the center patch. **This patch retains its original matte.** Swap it only on the same color. For independent recoloring use a clean transparent foreground. Reject gradient plates, mismatched alpha and artwork crossing the guard. A baked bitmap cannot reliably reveal pixels hidden beneath its subject.
- Check every rejection in `plan.json`. The totals include accepted distinct sources and unique output textures once. Equal samples with different cuts stay separate. Recheck the source hash before replay. Keep paths, copied metadata and reports local. A valid reconstruction may still cost more in the build.

[Measure the tradeoff](#measure-the-tradeoff) with the real importer before accepting any candidate.

## Reduce a gradient to one line

Look for a tab highlight, pressed state, panel fade, glow or mask that changes in just one direction. A screenshot can suggest a candidate. Read the original pixels, including alpha. A checkerboard in a preview is often the editor background. Check every row and column of each state independently. A border, rounded end, off-axis light, diagonal shadow or one localized mark can invalidate a line.

| Source | Candidate | Wrap U | Wrap V |
| --- | --- | --- | --- |
| Color or opacity changes top to bottom. Each row repeats across the width. | 1 × H column | Repeat | Clamp |
| Color or opacity changes left to right. Each column repeats across the height. | W × 1 row | Clamp | Repeat |

Use the full length of the changing axis first. Retain the original UV range on it. Repeating that axis blends opposite ends at bilinear seams. A shader that intentionally scrolls or tiles the changing axis needs its original addressing and a separate phase test. Verify channel masks and texel-size calculations in the actual material. For a flat fill test an existing white graphic and tint instead.

1. In a tagged scratch run, use `python3 -B "$skill/scripts/compact_ui.py" gradient "$art/highlight.png" --output "$UNITY_TASK_RUN/lines"` with Pillow and NumPy. Default extraction requires byte-identical RGBA along the collapsed axis. Inspect `plan.json` for dimensions, `wrapU`, `wrapV`, `exactRGBA`, rejection reasons and `maxCompositeError`. Files stay outside the receiving project assets.
2. If only slight export noise prevents an exact match, try a fresh output directory with `--max-error 3`. This computes an alpha-weighted color and mean alpha per line sample. It bounds alpha and source-space composites against black and white at every pixel in 8-bit levels. A changed hidden color or a low error is **not proof of visual equivalence**. Do not average lookup data, shader channels used independently of alpha or premultiplied artwork. The automatic audit labels these candidates diagnostic. Retain the full source if the direction is ambiguous, detail is removed or banding appears.
3. On an unpacked, borderless uGUI Sprite keep the existing Simple Image and its rectangle. Set Full Rect, no mipmaps, no NPOT resizing, bilinear filtering and the per-axis wrap above. The rectangle stretches one quad. Repeat controls out-of-range samples along the one-texel axis. A Tiled Image can add geometry or repeat the ramp. Check native-size calls, aspect preservation, layout groups, hit areas, material, PPU and clipping. Preserve GUID and Sprite identity. Reject atlas neighbors, packing rotation or a rescale that breaks sampling. For Toolkit or RawImage verify the same relationship on the original host.
4. [Run the replay](#replay-the-unity-example) with `prepare --plan "$UNITY_TASK_RUN/lines/plan.json"`, `UiArtProbe.Run` and `verify`. Use a separate matched fixture for rescaled, packed or nonstandard controls. Inspect both endpoints and compare the mounted control on light and dark, small and peak sizes, fractional scales, orientations and every hover, pressed, selected and disabled state. Require a new review for any changed pixel. Confirm vertices, batches and actual player or bundle cost. Compare the exact line in RGBA32 with target compression. Block padding can outweigh the benefit or cause banding.

### Replay the gradient example

Use the same tagged setup as [the UI replay](#replay-the-unity-example) with `prepare --gradient-example`, then run `UiArtProbe.Run` and `verify`. [The independent source](../assets/gradient.png) and [its extracted column](../assets/column.png) use 192 × 128 and 1 × 128 pixels. Unity 6000.3.6f1 WebGL Gamma imported both as RGBA32. Level-zero bytes fell from 98,304 to 512. The isolated LZ4 bundle fell from 5,313 to 4,607 bytes. Both meshes had four vertices. All eight comparisons matched at 50%, 75%, 100% and 125% on dark and light backgrounds.

| Original uGUI render | One-column uGUI render |
| --- | --- |
| ![Full gradient](../assets/captures/gradient-before.png) | ![Repeated column](../assets/captures/gradient-after.png) |

## Keep an existing pair of caps

An existing Sliced Sprite may only have left and right borders or top and bottom borders. Check the entire band between those cuts even when two-axis extraction fails. The game-wide scan reports `slicedBand` for eligible saved single Sprites. Confirm the consumer uses Sliced and the same PPU, border and sampling. Keep the corners, alpha falloff and untouched axis. Drop only complete blocks from a byte-identical middle, preserve block placement on the far cap and retain a guard on each side. A multi-sprite sheet, layout driven by native size or different UV contract needs its own test.

~~~sh
python3 -B "$skill/scripts/compact_ui.py" caps "$art/Status.png" --border 20 0 20 0 --output "$UNITY_TASK_RUN/caps"
python3 -B "$skill/scripts/replay.py" prepare --plan "$UNITY_TASK_RUN/caps/plan.json"
~~~

Use the original border in Unity order. Follow [Inspect, align, Run and verify](#compare-compressed-frames-in-unity) under the actual build profile. Check the minimum width where the middle disappears, intermediate fractional widths, the largest control and the mounted states. Check the resulting bundle before replacing anything.

To replay the public case in a fresh tagged run, use `replay.py prepare --frame-example rounded-caps` and the same steps in WebGL. The [160 × 88 source](../assets/rounded.png) has 16-pixel left and right caps in this fixture. ASTC 4×4 retained a 4-pixel center in the [36 × 88 sample](../assets/rounded-caps.png). Level zero changed from 14,080 to 3,168 bytes. The separate art bundle changed from 4,513 to 4,431 bytes on Unity 6000.3.6f1. All eight comparisons matched and both surfaces used 12 vertices.

| Native original | Native compact |
| --- | --- |
| ![Original](../assets/captures/rounded-caps-before.png) | ![Compact](../assets/captures/rounded-caps-after.png) |

## Compare compressed frames in Unity

**Keep the original until the native comparison passes.** A smaller PNG or a lossless source reconstruction alone cannot establish that the imported control still looks the same. Preserve the receiving hierarchy. The probe writes candidates and captures only in a fresh tagged scratch project. It never replaces a game file.

### Derive the cuts

1. Compare complete RGBA columns and rows through the central flat band. A column protects both the upper and lower corners on that side. A row protects both the left and right corners. Retain the four independent extents, including antialiasing and transparent RGB. Unity stores them as left, bottom, right, top.
2. Inspect the original Sprite with its own importer on the intended build target. Use the resolved graphics format's block width horizontally and height vertically. Automatic import settings require this check. Uncompressed formats use one texel per axis.
3. Round each fixed extent up to its block boundary, then keep one flat guard texel on that side. For each axis, add the two guarded borders and at least one stretch texel, then round the total up to a complete block. Fill the remaining middle from the verified flat run. Never impose equal corners, a fixed output size or a one-pixel stroke on unrelated artwork.
4. Reject candidates that cannot fit, save no area or fail byte-exact source reconstruction. Share a candidate only across matching cuts, pixels, format and sampling settings. Keep the original if importing changes dimensions, borders, filtering or format.

### Run the comparison

Use the [tagged Unity setup](#replay-the-unity-example) and [driver](../scripts/replay.py). Match the receiving platform, color space and import configuration. The standalone frame probe accepts WebGL, Android, iOS and Standalone target families. These reference runs use WebGL and Gamma. For each target and input group, use a fresh tagged run, with graphics enabled.

1. Run [offline extraction](#extract-exact-candidates) in `slice` mode. Check the rejected inputs separately. Run `python3 -B "$skill/scripts/replay.py" prepare --plan "$UNITY_TASK_RUN/frames/plan.json"`. This stages the original PNGs and their adjacent .meta files. Each needs one full unrotated Sprite, native dimensions, 100 PPU and no mips. Other layouts require a matched project fixture.
2. Through the project's Unity CLI, open `$UNITY_TASK_RUN/Project` with the chosen build target and `-executeMethod UiArtProbe.Inspect`. The [probe](../scripts/UiArtProbe.cs) records the effective block footprint and import settings. A raw plan cannot skip inspection.
3. Run `python3 -B "$skill/scripts/replay.py" align`. Read the candidate filenames, dimensions and cuts in the log and staged `probe.json`. Use these candidates for testing. Leave the preliminary offline samples out of the build.
4. Run the same Unity project and target with `-executeMethod UiArtProbe.Run`. This draws the original imported Sprite, the sliced candidate and the decoded PNG at 50%, 75%, 100% and 125% on both light and dark backgrounds. It checks the expected grid from the active borders and builds matched art bundles.
5. Run `python3 -B "$skill/scripts/replay.py" verify`. Require a successful exit and `matched` in `results/art/comparison.json`. Every captured RGBA pixel must match the original **imported** render. Even one changed pixel blocks the group. The report gives affected bounds, differing pixels and peak channel error. Differences from the decoded source are separate diagnostics for pre-existing import losses.
6. Failures, missing evidence, stale inputs, an unsupported profile or a visible seam, halo, distorted corner or tint shift mean **keep the original**. Isolate failed assets before retesting. Never reuse an old pass. A match permits review on the mounted control only. Recheck atlas neighbors, project shaders, responsive sizes, input, all shipping targets and [the actual cost](#measure-the-tradeoff) before any authorized replacement.

### Reproduce the two frame cases

Substitute `prepare --frame-example rounded` or `prepare --frame-example asymmetric` for step 1. Keep the remaining steps identical. Both fixtures were captured in Unity 6000.3.6f1. The second case deliberately documents a rejected comparison. Pixel rounding can differ by GPU.

| Input and format | Guarded sample | Native original | Native sliced |
| --- | --- | --- | --- |
| ![160 by 88 rounded frame](../assets/rounded.png) DXT5, 4×4 blocks | ![Compact teal frame](../assets/rounded-slice.png) 20×20, borders 9/9/9/9 | ![Rounded original](../assets/captures/rounded-before.png) | ![Rounded sliced](../assets/captures/rounded-after.png) |
| ![216 by 120 asymmetric frame](../assets/asymmetric.png) ASTC, 6×6 blocks | ![Compact orange frame](../assets/asymmetric-slice.png) 30×36, borders 7/13/19/19 | ![Asymmetric original](../assets/captures/asymmetric-before.png) | ![Asymmetric sliced](../assets/captures/asymmetric-after.png) |

The rounded frame kept all eight views identical. Its level-zero data fell from 14,080 to 400 bytes and its isolated bundle from 4,550 to 4,445 bytes. Geometry rose from four to 36 vertices. The captures show 100% on dark. The asymmetric frame passed six views. At 75% the maximum difference was 1/255 on 284 dark-background pixels and 134 light-background pixels. The captures show the light case. The verifier returned `keep-original` despite the smaller texture.

## Bind to the existing renderer

- On an existing uGUI Image use Sliced with a Full Rect Sprite, Clamp and the recorded borders. Match Sprite PPU, Canvas reference PPU and the Image multiplier. For a hollow frame check whether its center can be omitted. Test at the minimum width and height, expected peak and a fractional scale. A layout driven by native Sprite size can move when a source shrinks.
- For a repeating fill, use Tiled on the existing Image. The example uses an unpacked borderless Full Rect tile with Repeat on both axes. Wrapping a shared atlas page can sample neighbors. Check generated geometry when packed or bordered, and inspect padding, rotation, bleed, phase and draw order. Avoid tiled quads for a flat fill.
- For Toolkit use the existing element's slice properties or background size, position and repeat. Match the project's scale and clipping. Verify that element in its panel. The Canvas replay below covers uGUI only.
- For a white or neutral layer use the existing UI shader's vertex tint. In uGUI set `Image.color` on that layer only. Keep a shared material and leave the portrait's color unchanged. If the project needs a custom masked shader, test alpha, linear versus gamma color, clipping, stencil, batching and shader inclusion. A single multiplier cannot recolor independent saturated channels or invert a gradient.

[Measure the tradeoff](#measure-the-tradeoff) after changing a binding. Keep captions, controls, navigation, input and states on their original owners.

## Measure the tradeoff

1. Count distinct sources and actual dependencies, including any old copies still used elsewhere. Check the same target, importer overrides, mips, block padding and atlas pages. Report PNG bytes, format-derived texture payload and matched compressed build bytes separately. Atlas space or an unused source can yield zero shipped savings.
2. Compare the same rendered state at the game's logical and peak sizes. Check edges on contrasting backdrops, color states, partial repeats, animation, clipping and reopening. Compare against the current imported result as well as the raw source. The saved PNG may differ from the game's existing compressed output.
3. Check vertices, batches, texture switches, overdraw, memory lifetime and input on a representative screen. Test the busiest scrolling list with reused rows. A smaller texture can add geometry or submissions. Retain the original if appearance changes, more work outweighs the benefit or the existing hierarchy cannot support the change.
4. Use [the frame comparison](#compare-compressed-frames-in-unity) for sliced assets and [the portrait replay](#replay-the-unity-example) for layered artwork. Confirm actual package savings with the receiving game's matched builds. Keep a whole-game percentage out of an isolated bundle result.

## Replay the Unity example

For a sliced frame plan, follow [the compressed frame procedure](#compare-compressed-frames-in-unity) including inspection and alignment. The portrait fixture bakes two portraits × three tints × three square sizes. It independently renders the same variants from four parts using the shared UI/Default shader. A 110-pixel square clips the last 16-pixel repeat. The center portrait stays 64×64.

| 96×96 frame | 96×96 background | First portrait | Second portrait | Shared 5×5 rim | Shared 16×16 tile |
| --- | --- | --- | --- | --- | --- |
| ![Frame](../assets/frame.png) | ![Background](../assets/back.png) | ![Fox](../assets/fox.png) | ![Owl](../assets/owl.png) | ![Rim](../assets/rim.png) | ![Tile](../assets/tile.png) |

| Native uGUI output | 80 px | 96 px | 110 px |
| --- | --- | --- | --- |
| Fox | ![Teal fox](../assets/captures/0-after.png) | ![Indigo fox](../assets/captures/8-after.png) | ![Rose fox](../assets/captures/16-after.png) |
| Owl | ![Teal owl](../assets/captures/1-after.png) | ![Indigo owl](../assets/captures/9-after.png) | ![Rose owl](../assets/captures/17-after.png) |

Compare the [baked owl capture](../assets/captures/17-before.png) with the [three-layer capture](../assets/captures/17-after.png). All 18 pairs matched exactly on the reference run.

| Measurement | Baked | Shared |
| --- | ---: | ---: |
| Distinct textures | 18 | 4 |
| PNG bytes | 19,508 | 1,204 |
| Level-zero format bytes | 498,888 | 33,636 |
| WebGL LZ4 art bundle bytes | 21,971 | 5,480 |
| Images and generated vertices per icon | 1 / 4 | 3 / 44 |

The Editor used Gamma, bilinear filtering, no mips, RGB24 opaque textures and RGBA32 alpha textures. Bundle bytes include the selected art only and can vary with serialization. Vertex counts do not establish draw calls, frame time or device memory.

1. Use a new empty project at `$UNITY_TASK_RUN/Project` in a tagged run. The verified version is Unity 6000.3.6f1 with WebGL support, Gamma, uGUI 2.0.0 and the built-in image conversion, asset bundle and physics modules. Keep script and scratch files under the task launcher. Set `skill` to the absolute UI art folder in this checkout.
2. Run `python3 -B "$skill/scripts/replay.py" prepare`. The [driver](../scripts/replay.py) stages the [Editor probe](../scripts/UiArtProbe.cs) and generated inputs under the tagged Assets folder. To test selected game copies instead, add `--plan "$UNITY_TASK_RUN/icons/plan.json" --half --astc`. Use trusted local plans only. The optional half-size pass is for even-sized icons. The optional ASTC 4×4 setting applies to proposed parts only. Originals need adjacent .meta files, one full unrotated Sprite per PNG, simple layout and no mips.
3. With the project's permitted Unity CLI run the scratch project in batch mode with `-buildTarget WebGL -executeMethod UiArtProbe.Run` and graphics enabled. Keep logs in the run. The probe compares world-space Canvas renders at 100 reference PPU on a dark backdrop. It builds separate `art` bundles and logs format, dimensions, calculated level-zero bytes and mesh vertices under `UI_ART`.
4. Run `python3 -B "$skill/scripts/replay.py" verify`. Inspect `results/art` before cleanup. The check fails on missing output, blank captures or any difference from the imported comparison. A local plan also reports differences from the uncompressed PNG. Investigate the original importer before interpreting that second comparison. Recheck the mounted control and [measure the tradeoff](#measure-the-tradeoff).
