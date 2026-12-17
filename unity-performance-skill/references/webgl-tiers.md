# WebGL texture quality tiers

Follow [default game delivery](game-saver.md#default-to-data-saver) on every player platform. Use this adapter for the WebGL tier selector and cold browser check.

## Use the installed WebGL planner

Pass a JSON inventory mapping independent build IDs to surface classes, for example `{"coin":"detail","rim":"frame","sky":"background"}`. A plan has `target` set to `WebGL` and unique `tiers` with `id` fields including `lite`. Feed the resolved `defaultTier`, `quality` and lite `imports` list of name/block pairs into the receiving importer and launcher. Retain any project-specific opt-in variants.

```sh
python3 -B "$skill/scripts/webgl_saver.py" prepare plan.json inventory.json > resolved.json
python3 -B "$skill/scripts/webgl_saver.py" verify measured.json inventory.json
```

For this single-data-file adapter, supply the measured `defaultTier` and `versions`, reference first. Each version has `id`, `cold` (encoded response bodies including page and loader) and `images` keyed by inventory ID. Read `width`, `height`, `format` and `bytes` from the built textures. Include lite `urls` keyed by file role and a browser `network` record with `url`, `selected`, `noticeBeforeLoad`, `html` bytes and `assets` rows of file name, encoded and decoded bytes. Verify actual files and hashes against the browser trace before calling the checker. Adapt the response list for split delivery.

The packaged test in `test_webgl_saver.py` replays three synthetic surfaces. Its measured fixture selects 900 bytes (50 HTML, 750 data, 100 code) over a 1,200-byte reference. It rejects loading both variants, forced quality, missing notices, uncovered images, unexpected formats or dimensions and a smaller alternative. These are test inputs for the selection logic. Measure actual savings on the receiving game.

## From resource review to a measured change

Use this procedure for an authorized optimization or a selectable quality request. A website-only or feasibility request remains read-only. The game owns the profile, allowed devices, acceptance thresholds and delivery route. Keep private builds, game-specific constants, images and receipts with the game.

1. Start from [Game Assets List](../../unity-game-assets-list-skill/SKILL.md#open-asset-review-mode). Open the matching inventory, inspect both delivery columns, the largest Resources entries, and any Addressables. Compare the fingerprints of the image, frame and procedural scans. Rank by packed cost and trace all new images and major contributors to actual draws, UVs, fallbacks, maximum zoom, language variants and reward states. A source PNG total is useful for authoring storage. Report packed textures, compressed files, first load, full delivery and runtime allocations separately.
2. Read the release entry in the project's build scripts. Compare active Build Profile overrides, global settings, per-platform texture overrides, SpriteAtlas settings and final postprocessors. Verify actual compiler flags and output. A development profile or a default global export can give a misleading comparison. Test size-oriented code generation, stripping and lossless repacking separately from changes to art. Retain required reflection, serialization, local providers, decoder fallbacks, shaders and audio. Confirm real input and settlement in the built browser player. A loader resolving successfully can still leave the game blank.
3. Before reducing detail, check sharing and tinting, tiling and slicing, reusable masks, shader parameters, animation and procedural particles. Check layered lighting, transparency, particle peak, overdraw and render targets. Preserve masters, GUIDs, hit targets and material bindings. Only trim verified empty borders on a private import. Retain a filtering guard and test alpha edges. Undo the offset in the visible pivot and preserve normal-map sample spacing and centre. A lit-only regression can reveal a displaced normal grid even when unlit pixels align. See [UI reuse](../../unity-ui-art-optimization-skill/SKILL.md#choose-an-operation).
4. Freeze a playable release as reference. Keep resolution, layout, service, graphics API and compression transport fixed for the texture trial. Try finer blocks on small text, reflective trim and high-value icons, coarser blocks on soft scenery. An example trial might use ASTC 4×4 for jewellery, 6×6 for a frame and 8×8 for a distant backdrop. Inspect texture formats in the built data, including alpha, sRGB and mip levels. Test hardware support and fallback behavior in the actual browsers. Compressed downloads alone do not establish GPU memory or startup speed.
5. Make a pre-load choice for alternate texture downloads. Fetch one data variant and its matched code. Reuse identical files by digest, cache with content-specific names and confirm a cold network trace per selection. A runtime quality switch cannot undo bytes already downloaded. Preserve state or explain any restart before switching. Include the selector, loader, catalogs, local and remote payloads separately. For gzip recompression keep Unity's original header markers and require equal decoded hashes and a smaller final file. Verify response headers, loader and cold startup.
6. Replay matched frames, moving highlights, largest UI states, effects and user actions. Inspect cells and controls at native resolution. Compare the full-request and per-file costs using [the size procedure](webgl-size.md#measure-each-change). Reject broken rendering, unwanted softness, missing effects, incompatible decoding, changed results or inadequate savings. Try a safer candidate, preserve rejected examples and restore only owned settings on failure. Rebuild the selected revision, refresh its resource report and repeat playback. Report the adopted settings and trade-offs. An open website alone does not establish an optimization.

## Replay texture-only variants

The [tier comparison](../scripts/webgl_tiers.py) accepts a JSON file relative to its own directory. Each tier lists the three actual gzip paths even when their hashes differ. Include lossless browser screenshots of an opaque canvas at identical resolution, deterministic clock and game state. The first tier is the reference. Install Pillow and NumPy in the test environment. Use distinct capture paths for distinct runs.

```json
{
  "regions": {"board": [0, 0, 640, 360], "button": [430, 290, 160, 48]},
  "tiers": [
    {"id":"reference", "files":{"data.gz":"a.data.gz","wasm.gz":"core.wasm.gz","framework.js.gz":"core.framework.js.gz"}, "frames":{"idle":"a.png"}},
    {"id":"trial", "files":{"data.gz":"b.data.gz","wasm.gz":"core.wasm.gz","framework.js.gz":"core.framework.js.gz"}, "frames":{"idle":"b.png"}}
  ]
}
```

Run `python3 -B "$skill/scripts/webgl_tiers.py" plan.json` in the tagged workspace. Regions use top-left pixel origin and width and height. A different decoded Wasm or framework, missing phase, mismatched frame size or invalid crop stops the comparison. It reports compressed bytes and signed deltas, mean absolute RGB error in 8-bit units, PSNR and the candidate/reference ratio of squared horizontal and vertical gradients with a unit floor. Exact equality yields null PSNR and an explicit identity flag. Flat regions and noise can mislead edge metrics. Set limits with the project and include visual and behavioral evidence before promotion.
