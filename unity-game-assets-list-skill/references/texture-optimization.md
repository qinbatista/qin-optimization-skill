# Optimize the images used by a Unity game

For a feasibility question, large image, duplicate or suspected unused texture, [trace actual use and alternatives](image-use.md#trace-an-image-through-the-game) first. Use the consumer and canvas sections independently of any inventory. The commands below cover a selected reduction or an explicit inventory comparison. Collect the evidence with the game runner. Never ask the user to fill out measurement files.

## Account for the full request

Only start an inventory workflow when the requested comparison or selected change needs one. The default WebGL website can build a Player. Use the source trace and focused probe for ordinary optimization questions.

Qin Unity performs this entire workflow inside the selected game. Use its source files, native probes, scene inventory and game code. A portal link, thumbnail size or source byte count supplies no evidence of actual display size. Distinguish source savings from archive size and runtime texture memory. Keep justified dimensions. Test encoding only for a demonstrated encoding cost or a specific request. Do not crop anchors, sliced borders, masks or animation cells without preserving their coordinate contract.

1. Resolve the game, requested scenes and target. Honor existing permission to replace verified assets. Keep reusable rules in the public Skill. Keep specific routes, peak contracts and builders in the game. Use its ignored, allocated Cache run for task input, staging and test outputs. Keep the original revision accessible through the game's source owner.
2. [Capture the local project](asset-audit.md#open-asset-review-mode) with `--local`. Save the current `audit.json` alongside its `index.html`. Verify the target and scene GUID. A live tab can update while a saved audit stays frozen.
3. Run the [planner](../scripts/optimize_textures.py) on every requested scene and once without a scene for unassigned sources. Include every image, including already reduced files, smaller cards, cropped near-4K images and sheets below the original threshold. Rank by bytes. Finish the whole set and re-sort after changes. Count unique paths per scene. Attribute the remainder to fonts, animation and other inputs. Keep package, disk, native texture and live memory claims separate.

Use absolute paths with the tagged project runner. In the commands below, `TOOLS` is this Skill's scripts directory, `GAME` is the Unity project, `RUN` is a fresh task run in its Cache, and `BEFORE` and `AFTER` are the two saved review directories. Use a project launcher where required.

~~~sh
python3 -B "$TOOLS/optimize_textures.py" plan --audit "$BEFORE/audit.json" --packed
python3 -B "$TOOLS/optimize_textures.py" plan --audit "$BEFORE/audit.json" --scene Main
python3 -B "$TOOLS/optimize_textures.py" plan --audit "$BEFORE/audit.json" --template > "$RUN/bounds.json"
~~~

The `--packed` plan covers Player-included project images with measured dimensions. Shared files count once. Check `withoutScene` for images excluded from the scene picker and inspect each `packedBy` route before judging runtime use. Use the unrestricted plan for authoring sources and other project images. The common tools cannot infer custom zoom limits or gameplay reachability from a dependency graph. Resolve those through the receiving game's controls and state transitions.

## Prove each consumer

Follow GUID and subasset IDs, scene overrides, active prefabs, styles and code-generated UI, Addressables, string and table keys, saved IDs, animation clips, material overrides, particles and camera targets. Use [native observations](asset-audit.md#open-selected-assets-in-unity) with the game's navigation driver. Pass its current `--probe` directly to [the image trace](image-use.md#trace-an-image-through-the-game). Observe first load, return, disabled or selected controls, modal transitions, loading failures, rewards and detail views. Include maximum camera approach, pinch, pulse and overshoot, portrait, landscape, split screens and each relevant platform. Do not submit a purchase for a visual check.

Pair the actual frame with the winning texture, element or renderer, its unclipped geometry, parent visibility, alpha, opacity, mask, clipping, coverage and visible region. A name match, a loaded handle, a dependency or a sampled rectangle alone cannot certify a visible draw. A missed observation never proves retirement. Follow a runtime replacement on every page. A static island hidden behind a camera on the home page can remain visible beside a landscape departure panel.

For a possible removal, [trace dynamic routes](asset-audit.md#resolve-game-ids) and [retire obsolete UI](asset-audit.md#retire-obsolete-ui-art). Follow every fallback, prefab builder, fixture, group, source receipt and authoring owner. When an old composite remains behind an assembled control, migrate all remaining entrances and generators first. Keep a required fallback or rebind it to suitable existing art. Compare selected states, localized text and pointer targets. Use the [guarded leaf operation](asset-audit.md#remove-or-disconnect-one-asset) or the project's owner for verified retirements. Remove obsolete addresses, references, file and matching metadata together. Recheck old GUIDs and paths and verify absence after a new export.

For [duplicate groups](asset-audit.md#review-duplicate-and-oversized-images), distinguish a shared GUID from distinct files. Trace scaled lookalikes and differently padded versions separately. Verify import settings, color, lifetime, atlas membership, borders and dynamic lookup before sharing. Keep development or artist masters outside production dependencies. Count only bytes actually removed in each scope.

## Calculate the full canvas

For a source trace use its `sourceInputsFingerprint`, path, GUID and the selected target in the example below. For an inventory comparison fill the template's applicable rows from the measurements. Retain the exact target, input fingerprint, path and GUID. Other rows can stay incomplete. Use the same state names as the game evidence, unique per consumer and profile. Each state carries its proof. Set `complete` only after resolving all consumers, including other scenes and supported platforms. An unseen state stays `unknown`. Use `hidden` only for a proven inactive or fully covered state. Use `loaded`, `authoring` and `special` for unresolved handles, originals and custom sampling. These block automatic resizing.

- For a `draw` or `fallback`, supply `box` in physical pixels before clipping and `fit` as `stretch`, `cover` or `contain`. Apply the panel-to-frame conversion once. Include parent transforms once. Supply only additional magnification in `zoom`, at least 1. Use 1 for a box already measured at its largest extent. Divide by positive `uv` fractions for a sampled subrectangle within one cell. Never use the clipped fragment as the full painted size.
- For a square effect driven by the short panel side, `fit` can be `effect`. Its `box` is in panel units. Supply the maximum intermediate `maxScale`, `longCap` in pixels, the short-side `fraction` and peak `zoom`. Include the worst supported aspect ratio. A camera, material or emitter with different math needs its own projected pixel bounds.
- The [calculator](../scripts/texture_budget.py) takes both axis maxima over all active states. It fits the original aspect to those maxima, rounds each cell up to `align` pixels and restores the full grid. Check the proposed aspect and any rounding against layout. A smaller import cap alone can still leave a large source file. Never increase a source to satisfy an oversized layout automatically.

A measured flipbook row for a 390-unit panel can look like this. Use real project inputs for every replacement.

~~~json
{
  "path": "Assets/UI/Reward.png",
  "guid": "0123456789abcdef0123456789abcdef",
  "role": "flipbook",
  "grid": [8, 8],
  "independentCells": true,
  "align": 16,
  "complete": true,
  "coverage": "Both hosts cap the short edge at 390 units. The square viewport bounds both orientations.",
  "uses": [
    {
      "state": "reward burst",
      "kind": "draw",
      "fit": "effect",
      "box": [390, 390],
      "maxScale": 2,
      "longCap": 1280,
      "fraction": 0.132,
      "zoom": 1.75,
      "proof": "Panel settings, intermediate render target and graph maximum"
    }
  ]
}
~~~

With a 2048-square input the short side reaches at most 780 rendered pixels. The burst requires 180.18 pixels, rounded to 181. Sixteen-pixel alignment gives a 192-pixel cell and a 1536-square delivery. This removes 43.75% of the source pixels. The package regression checks both this case and the static island counterexample. Recalculate on each game.

## Replace verified art

~~~sh
python3 -B "$TOOLS/optimize_textures.py" plan --audit "$BEFORE/audit.json" --bounds "$RUN/bounds.json"
python3 -B "$TOOLS/optimize_textures.py" apply --project "$GAME" --work "$RUN" --audit "$BEFORE/audit.json" --bounds "$RUN/bounds.json" --path Assets/UI/Reward.png > "$RUN/receipt.json"
~~~

Use `--bounds` on the matching local review to store budgets in the existing CSV and JSON. An incomplete row stays open. Investigate it through the actual owner and continue independent work. The planner cannot grant permission. Use `apply` only for authorized, tested candidates. Repeat `--path` for the eligible files in one batch. The helper checks the original file and metadata against Git, rejects stale inputs and writes only smaller files. It leaves metadata untouched. An unchanged case still needs an explanation. A size limit can come from the encoder, importer or renderer.

Use `role` of `illustration` for a single plain sRGB UI texture, or `flipbook` for an independent regular sheet. Confirm normalized sampling, no pixel-space offsets, no mip or sprite geometry dependence and no source digest contract that would break. Reconcile generator and delivery hashes with the game owner. For authored derivatives, rebuild from the approved original to avoid compounding earlier reductions. Check every pose, empty cell, gutter and effect edge. Try `--lossless` for a same-size RGB or RGBA repack. Resizing changes samples. Only when controlled color loss is authorized, `--rgb-error 1` or `2` bounds each channel against the resampled image and preserves its alpha. Avoid repeated rounding.

Use exact nonzero `image.alphaBounds` to investigate transparent padding. Never crop from a threshold that discards faint shadows. Before removing padding, preserve painted placement, offsets, pivot, borders, UVs and hit targets through the owning layout. Rebuild and verify affected sprites, sliced or tiled art, atlases, skinned geometry, custom data, normal maps and color profiles through the project pipeline. If the automatic encoder rejects a source, continue through its project pipeline and handle the other eligible paths.

## Verify the result

Capture an independent native probe after replacement. Request each changed path. Use the actual supported target. Repeat across targets where their settings differ. Reopen a fresh scene review after all binding and source changes.

~~~sh
python3 -B "$TOOLS/probe_asset_use.py" --project "$GAME" --work "$RUN/after-import" --path Assets/UI/Reward.png --previews 1
python3 -B "$TOOLS/review_project.py" --local --project "$GAME" --probe "$RUN/after-import/probe.json" --initial-scene Main --serve --keep
python3 -B "$TOOLS/optimize_textures.py" verify --audit "$AFTER/audit.json" --receipt "$RUN/receipt.json" --probe "$RUN/after-import/probe.json"
python3 -B "$TOOLS/optimize_textures.py" compare --before "$BEFORE/audit.json" --audit "$AFTER/audit.json" --scene Main
~~~

Run the server in the background. An empty replacement set has no import receipt to verify. Check actual native size per cell, format, platform overrides, clipping, alpha edges and side-by-side frames at maximum zoom. Replay the same controls, animations and fallback states. Restore the exact prior inputs for a failed candidate without overwriting concurrent work. Recheck the restored consumer. Use fresh evidence for `--usage`. Never relabel the old fingerprint.

Compare all paths including package dependencies and count a shared path only once per scene. Check additions and removals as well as same-path changes. Confirm removed paths are gone and the scene filter agrees with the source total in the details. Keep the default platform view and separate WebGL delivery measurements. Report old and new source bytes, actual replacements and retirements, retained examples with use and scale, unresolved paths and the scope of native testing. A successful import alone cannot verify the final picture or a purchase.

## Verify native pixels

For an exact source-to-import comparison, select current PNGs that import as single-mip RGBA32 at their saved dimensions. Repeat `--path` for every selected file. Use the same Editor and target for the audit and probe. Supply the project's Unity launcher if required.

~~~sh
python3 -B "$TOOLS/probe_asset_use.py" --project "$GAME" --work "$RUN/readback" --build-target Android --path Assets/UI/Reward.png --previews 0 --native-hash
python3 -B "$TOOLS/optimize_textures.py" verify-native --audit "$AFTER/audit.json" --probe "$RUN/readback/probe.json"
~~~

The [Unity probe](../scripts/UnityAssetUseProbe.cs) toggles readability only in the disposable copy and restores it after readback. Run separately from Play Mode. The verifier checks the current project, target, GUID, source digest, dimensions and bottom-up RGBA bytes, including transparent RGB. Every selected path must pass. Unsupported formats and mip chains carry a skip reason in the probe and fail an exact comparison. Use `--before "$RUN/baseline/probe.json"` for a second comparison with the same paths captured before a replacement. A current match alone establishes source-to-import equality. It cannot establish unchanged historical pixels, runtime visibility or peak zoom.

On a Unity 6000.7 Android replay, all 24 selected single-mip RGBA32 PNGs matched their fresh imports and the recorded pre-existing native digests. The full Player plan included 884 project images, 318 without a confirmed scene. Keep game paths, digests and reports in their game’s Cache.
