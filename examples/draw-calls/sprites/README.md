# UI atlases in a WebGL player

A screen has 120 uGUI Buttons in eight rows. Each uses one of 15 original enamel badges. A click at (108, 108) turns and scales the first button without moving its neighbors. The player has one fixed 1280 × 720 layout. [BuildBoard.cs](BuildBoard.cs) generates the sources, scene and exclusion fixtures. [BadgeBoard.cs](BadgeBoard.cs) owns the click. See the [240-pixel input](Badge00.png), [inventory](plan.json) and the [acceptance procedure](../../../unity-performance-skill/references/draw-calls.md#optimize-sprite-atlases).

## Results

| Apple M4 · WebGL 2 | Current · loose | Ordinary · 4×4 | Tuned · 6×6 |
| --- | ---: | ---: | ---: |
| Draws per frame before and after click | 16 | 2 | 2 |
| Live 2D textures | 32 | 18 | 18 |
| 2D texture bytes | 11,238,873 | 11,261,945 | 11,190,041 |
| Total WebAssembly heap, bytes | 33,554,432 | 33,554,432 | 33,554,432 |
| Compressed Build, bytes | 4,921,513 | 4,939,765 | 4,919,645 |
| Unpacked Build, bytes | 16,983,441 | 17,002,247 | 16,979,249 |
| Uncapped FPS, median | 753.0 | 691.4 | 812.3 |
| FPS by round | 734.5, 831.8, 771.4, 566.1, 552.4, 1051.8 | 797.3, 654.2, 728.6, 546.8, 541.5, 1134.6 | 744.3, 704.1, 775.5, 849.1, 1105.9, 1090.0 |
| Whole frame, ms | 1.329 | 1.450 | 1.234 |
| Mean absolute RGB difference vs current, /255 | 0.000 | 0.194 | 1.084 |
| After click, /255 | 0.000 | 0.193 | 1.080 |

Unity 6000.3.6f1, Built-in, Gamma, SRP Batcher off. Measured in offscreen WebKit on a busy 10-core host. One-minute load ranged from 9.6 to 271.7. Six rotating rounds used one player at a time. Within-build variation exceeded the median gap. **No discernible FPS change.** Use the draw and size results for this board only. Phones were not tested. Total memory here is WebAssembly heap capacity, excluding the browser process and GPU allocations. Click differences stayed inside the first control in every round.

| Current | Ordinary | Tuned |
| --- | --- | --- |
| ![Loose](current.png) | ![Packed](ordinary.png) | ![Tuned](tuned.png) |
| ![Loose click](current-selected.png) | ![Packed click](ordinary-selected.png) | ![Tuned click](tuned-selected.png) |

### Why keep a larger page?

- [Ordinary](ordinary-page.png) grouped the 15 full-size inputs. Packing removed texture switches but increased live texture storage by 23,072 bytes and download by 18,252 bytes. Reject this trial.
- The orange source is 240 × 240 for a 60 × 60 control. A 64-pixel override and [256 × 256 page](sized-page.png) reached 83.15% fill. The 4×4 build grew by 9,149 bytes. Switching that page to 5×5 saved 71 bytes against the original. Reject both. The orange outline softened. Its 60 × 60 region differed by 9.17/255 at 5×5. A low whole-screen average can hide a visible change.
- On the original full-resolution page, changing only ASTC to 5×5 and then 6×6 left download 7,961 and 270 bytes above the loose player. Try a 128-pixel cap. At this size 5×5 still cost 3,627 extra bytes. The [6×6 trial](tuned-page.png) reduced both download and texture storage. The orange region differed by 3.45/255. Inspect fine contours at native size and zoom. Compression still changes individual pixels.
- The tuned 512 × 256 page reaches 50.95% occupancy. The unpadded inputs alone require 128² + 14 × 60² = 66,784 pixels. A 256 × 256 page has only 65,536. The independent archive cannot fill the gap without coupling loading times. Keep the sharper image and the smallest **usable** page for this workload.

**Page limit check.** On a separate copy of the ordinary atlas, run `audit split -atlasApply limit -atlasPath "$page" -atlasMax 256`. The same 15 sprites moved to two 256 × 256 pages. [Page one](split-1.png) has one 240-pixel sprite and [page two](split-2.png) has 14 small ones. Their combined 131,072 bytes match the single ordinary page. The cap adds a page without saving space. This check uses Unity’s native packed previews. Player performance for the split was not measured.

The [views](views.json) include separate Editor controls. The plan rejects the one-pixel strip, repeated tile, flat fill and material input. The later screen gets a separate singleton group. Repeating create for the board must fail without changing the existing atlas or its meta file. Repeat an audit in build-only packing mode too. A sprite can point to its loose source in the Editor even when the player ships a packed page.

## Replay the board

Use a fresh tagged run, macOS, Unity 6000.3.6f1 with WebGL and graphics, Python 3.11+ with Pillow, and the macOS SDK with WebKit. Run these Bash commands through the receiving project's batch launcher. Set `RUN` to that run, `EDITOR` to the executable, `CASE` to this folder and `PERFORMANCE` to the companion's unity-performance-skill directory. Use absolute paths. No window, phone, remote assets or network services are needed for playback.

~~~bash
set -euo pipefail
test -f "$RUN/unity-task.json"
COPY="$RUN/board"
mkdir "$COPY"
mkdir -p "$COPY/Assets/Editor" "$COPY/Packages" "$COPY/ProjectSettings" "$RUN/controls"
echo 'm_EditorVersion: 6000.3.6f1' > "$COPY/ProjectSettings/ProjectVersion.txt"
echo '{"dependencies":{"com.unity.2d.sprite":"1.0.0","com.unity.ugui":"2.0.0","com.unity.modules.imageconversion":"1.0.0","com.unity.modules.ui":"1.0.0"}}' > "$COPY/Packages/manifest.json"
cp "$CASE/BadgeBoard.cs" "$COPY/Assets/"
cp "$CASE/BuildBoard.cs" "$PERFORMANCE/assets/Editor/SpriteAtlasBatch.cs" "$COPY/Assets/Editor/"
editor() {
  local step=$1
  shift
  "$EDITOR" -batchmode -quit -projectPath "$COPY" -buildTarget WebGL -logFile "$RUN/$step.log" -executeMethod "$@"
}
audit() {
  local step=$1
  shift
  editor "$step" Qin.Optimization.SpriteAtlasBatch.Run -atlasInput "$CASE/views.json" -atlasOut "$RUN/$step" "$@"
}
player() {
  local cache="$COPY/Library/PlayerDataCache/WebGL4"
  if test -d "$cache"; then mv "$cache" "$RUN/controls/cache-$1"; fi
  export BOARD_OUT="$RUN/$1/Player"
  editor "build-$1" BuildBoard.Build
}
page=Assets/BadgePage.spriteatlasv2
editor setup BuildBoard.Generate
audit plan
player current
audit normal -atlasApply create -atlasScreen board -atlasLifetime round -atlasPath "$page" -atlasFormat ASTC_4x4
player ordinary
cp "$COPY/Assets/Badge00.png.meta" "$RUN/controls/"
mv "$COPY/$page" "$COPY/$page.meta" "$RUN/controls/"
audit cap -atlasApply resize -atlasPath Assets/Badge00.png -atlasMax 128
cp "$RUN/controls/"BadgePage.spriteatlasv2* "$COPY/Assets/"
audit sized
player sized
audit fifth -atlasApply format -atlasPath "$page" -atlasFormat ASTC_5x5
player fifth
audit sixth -atlasApply format -atlasPath "$page" -atlasFormat ASTC_6x6
player tuned
~~~

To reproduce the smaller-page rejection, branch from the loose control, omit `-atlasMax` and regenerate the group at the new size. To isolate the full-resolution codec trials branch from ordinary with no importer change. Compare [the format and actual packed page](../../../unity-performance-skill/assets/Editor/SpriteAtlasBatch.cs) after each step. Unity can reuse stale player data across incremental builds. With the Editor closed, move **only the disposable copy's** player data cache before each build. Reject logs reporting skipped player data, unchanged payloads or mismatched GL deltas. Keep the same compiler and code for all players.

~~~bash
clang -fobjc-arc -framework Cocoa -framework WebKit -fmodules-cache-path="$RUN/modules" "$CASE/Offscreen.m" -o "$RUN/web"
uptime
python3 -B "$CASE/replay.py" "$RUN/web" "$RUN/review" "$RUN/current/Player" "$RUN/ordinary/Player" "$RUN/tuned/Player" --rounds 6
# Confirm visuals, layout and clicks from actual matched captures before passing flags.
python3 -B "$PERFORMANCE/scripts/atlas_check.py" --current "$RUN/review"/{0..5}-0 --candidate "$RUN/review"/{0..5}-2 --visual --clicks --layouts
~~~

Repeat with candidate suffix `-1` to see the ordinary rejection. [The runner](replay.py) serves [one page](board.html) at a time over loopback. [The offscreen host](Offscreen.m) closes before the next version. [The probe](probe.js) counts actual WebGL 2 draw commands, live TEXTURE_2D allocations and mip storage with block rounding, excluding driver overhead. It samples the module heap separately. After 5.2 s of warm-up, it records a 750 ms draw window, warms up uncapped for 500 ms, then times 2.2 s of completed frames with one pixel readback per frame. This includes synchronization cost. The click has a second draw window. No timed result comes from a hidden, throttled animation callback.

Check the four files under Build including the loader. Unpacked size expands the three gzip streams. [Evidence](evidence.json) includes the measured rounds, host loads, hashes and rejected trials. Random asset GUIDs and Unity versions can change serialized bytes. Recompute the deltas for a new build. Never copy these numbers into a receiving project's report.

## Check clamped image borders

Bilinear sampling on a magnified loose image clamps to the first and last texel. The same rectangle in an atlas can sample the padding. This separate WebGL test isolates that effect with uncompressed RGBA32, identical artwork, a fixed camera and an 8× zoom. From left to right the three panels are **current loose**, **ordinary atlas**, and **atlas with edge clamping**.

![Loose, ordinary atlas and clamped atlas in one player](edges.png)

The three 320 × 160 rectangles have identical bounds. Mean absolute RGB difference against loose was 2.619/255 for ordinary packing and zero with the guard. Compare the outer gold border. This is one player with three controls. No FPS or draw reduction is attributed to this component.

[AtlasBorder.cs](../../../unity-performance-skill/assets/uGUI/AtlasBorder.cs) splits one axis-aligned quad into nine regions. It holds UVs at the center of the outer texels in the outer half-texel bands. That costs 16 vertices and 18 triangles in place of 4 and 2. Use it only after reproducing edge bleeding on a magnified Simple Image with uniform color, a rectangular unrotated Sprite, no other mesh effects, bilinear filtering and no mips. Test every state and recheck the player. The component leaves the RectTransform and raycast settings alone.

In a fresh disposable copy of the ordinary fixture, reuse the shell functions above. [BuildEdges](BuildEdges.cs) replaces the example scene in that copy. [The observations](edges.json) isolate two co-resident panels. The short strip below the comparison is the second panel. Their 40 × 20 dimensions plus padding require a 64 × 64 page despite 39% fill.

~~~bash
cp "$PERFORMANCE/assets/uGUI/AtlasBorder.cs" "$COPY/Assets/"
cp "$CASE/BuildEdges.cs" "$COPY/Assets/Editor/"
editor edge-setup BuildEdges.Generate
editor edge-page Qin.Optimization.SpriteAtlasBatch.Run -atlasInput "$CASE/edges.json" \
  -atlasOut "$RUN/edge-page" -atlasApply create -atlasPath Assets/Edge.spriteatlasv2 \
  -atlasScreen edge -atlasLifetime sample -atlasFormat RGBA32
player edges
PYTHONPATH="$CASE" python3 -B - "$RUN" <<'PYTHON'
from pathlib import Path
import sys
from replay import HERE, run
root = Path(sys.argv[1])
run(root / "web", root / "edges/Player", (HERE / "board.html").read_bytes(), root / "review/edges")
PYTHON
~~~

Read `review/edges/board.png`. The [regression test](../../../tests/test_sprite_atlas.py) checks the rectangles and exact edge restoration against [the evidence](evidence.json).
