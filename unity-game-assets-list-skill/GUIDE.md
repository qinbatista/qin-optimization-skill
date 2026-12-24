# Game Assets List

**Project rules come first.** Follow the game's registered build workflow. Use the [standalone CLI gate](https://github.com/qinbatista/qin-unity-skills/blob/master/unity-code-skill/references/unity-cli.md#standalone-cli) when permitted and no project or registered shared owner governs Unity CLI.

**Qin Optimization runs the review through Qin Unity.** This Skill reads the selected game, renders the platform website, checks asset use and peak display sizes, and applies authorized optimizations. No YoFaAssets checkout, registration, network service or website command is required. A separate portal may link to the saved page or copy a request for Codex when it is missing. It never produces a review.

Use the directory containing this `GUIDE.md` as `<skill>`. Keep generated inventories and galleries with their authorized owner. Run Unity and test commands from a [tagged workspace](https://github.com/qinbatista/qin-unity-skills/blob/master/unity-code-skill/references/unity-cli.md#unity-cli-and-recording-output-locations).

For an existing image or an optimization question, [review game use first](#review-and-optimize-textures). For a size discrepancy, identify whether the question concerns source files, potential build inputs or bytes in one shipped archive. Preserve that distinction when an asset appears in more than one scene or bundle.

Open the selected game's native private review once. Assets (素材预览) opens the local and remote grids directly. Both tabs use only assets recorded in the final package. A separate project audit can check loose files. Use the [saved binding trace](references/image-use.md#report-ui-sharing) for explicit placement questions. Switch to [Suggestions](references/visual-review.md) (优化建议) for image comparisons, UI 集群, consolidation, Shader and VFX options. Keep detailed advice inside each group. Never edit or merge artwork from a review request.

## Choose the size evidence

| Question | Evidence |
| --- | --- |
| Does each file need these pixels or this much disk space? | [Trace the image through the game](references/image-use.md#trace-an-image-through-the-game) and compare with the largest supported gameplay or UI state. |
| Which saved Unity source files are inputs to the next build? | Use the Player input inventory for the active target. Count each source path once across all inclusion routes. Scene filters narrow the review. |
| What can Unity code report during a build? | Read the build's `BuildReport.packedAssets` and each `PackedAssetInfo.packedSize` for Unity's packed data. Use the final mobile archive for delivery bytes. |
| How large is the actual game package? | Measure the complete WebGL output and its three core files separately, or the selected IPA, AAB or APK. Build only when the user needs a new artifact. Reconcile the file size with compressed ZIP members and archive structure. |
| How much does each shipped asset occupy? | Use asset records resolved from that exact package. Measure Unity object and stream ranges for the payload view. Assign compressed bytes to an asset when its ZIP members are independently attributable. |

See [the measurement contract](references/evidence.md#measure-asset-sizes) for shared bundles, multiple physical copies, store delivery and unitemized bytes.

## Choose an operation

For game art optimization and continuations, [open every sheet before reviewing individual images](../unity-procedural-art-skill/references/image-review.md#work-through-the-whole-game). Automatically repeat this on texture or importer additions and edits with `--asset` or `--changed`. Verify all eight methods and check the final review with `--check`. Keep the current framework and respect explicit read-only scope.

- For a visual with no named image, an animated layer or a whole-game optimization audit, include [Unity Procedural Art](../unity-procedural-art-skill/GUIDE.md#choose-an-operation). Include materials, frame players, VFX Graph and existing emitters alongside image files.
- **Can this artwork be optimized?** [Review and optimize textures](#review-and-optimize-textures) using the [read-only image trace](references/image-use.md#trace-an-image-through-the-game). Start here even when a smaller game is the goal.
- For a whole-game optimization review or similar buttons, colors, sizes and repeating fills, run [Unity UI Art Optimization](../unity-ui-art-optimization-skill/GUIDE.md#choose-an-operation) alongside the source and consumer check.
- For a requested website, [open asset review mode for a local Unity project](references/asset-audit.md#open-asset-review-mode). Start with the complete WebGL output and capture all input routes and keep the review in that game’s Cache.
- For an approved resize or requested inventory comparison, [measure and optimize textures](references/texture-optimization.md) across scenes, including zoom, cover crops, UVs, render targets, fallbacks, obsolete UI and flipbooks.
- [Audit each asset and explain its disk size](references/asset-audit.md#check-sizes-without-launching-unity) for an entire project, a scene or selected files. Start read-only.
- [Open selected assets in Unity](references/asset-audit.md#open-selected-assets-in-unity) to inspect imported previews, UI, Sprite and material bindings and a camera frame without a Player build.
- [Resolve dynamic game IDs](references/asset-audit.md#resolve-game-ids) before [removing obsolete assets or excluding test content](references/asset-audit.md#remove-or-disconnect-one-asset). Preserve possible runtime and authoring use, including skills and shared shaders.
- [Open the standalone asset website](#open-the-standalone-asset-website) to browse any local project, saved Unity inventory or mobile package.
- [Inventory the current Unity build inputs](#inventory-the-current-unity-build-inputs) for the website or a source asset size review.
- [Find a scene and its assets by ID](#find-a-scene-and-its-assets-by-id) when the user supplies an ID from Unity or standalone scene browsing.
- [Build and review a fresh package](#build-and-review-a-fresh-package) when the task requires final compressed bytes from a new archive.
- [Run the local audit](#run-the-local-package-audit) or [open the gallery](#inspect-a-package) for an explicitly selected existing package.
- [Refresh an existing gallery](#refresh-a-gallery) with its saved inventory.
- [Read the size and optimization evidence](references/evidence.md) or [replay the Gold Panner case](references/gold-panner.md).
- Use [Unity Tech Explain](https://github.com/qinbatista/qin-unity-skills/blob/master/unity-tech-explain-skill/SKILL.md) for technical explanations, [review affected runtime costs](../unity-performance-skill/GUIDE.md#review-every-unity-task) before completion and [share verified improvements](https://github.com/qinbatista/qin-unity-skills/blob/master/unity-code-skill/references/contributing.md#submit-a-skill-change) through the package owner.

## Review and optimize textures

For game art optimization and continuations, [open every sheet before reviewing individual images](../unity-procedural-art-skill/references/image-review.md#work-through-the-whole-game). Automatically repeat this on texture or importer additions and edits with `--asset` or `--changed`. Verify all eight methods and check the final review with `--check`. Keep the current framework and respect explicit read-only scope.

For a game-wide optimization, [inspect every image](../unity-procedural-art-skill/GUIDE.md#choose-an-operation). Treat screenshots as examples unless explicitly scoped. Perform the review, trials and verification yourself, including unassigned inputs, titles, locale variants and shared data textures.

Identify what produces the visible result first. For moving light, procedural backgrounds, particles, baked motion or a game-wide art audit, use [Unity Procedural Art](../unity-procedural-art-skill/GUIDE.md#choose-an-operation). Trace the actual renderer even without an image. Include the saved frame inventory for game-wide reviews. Check VFX Graph, shader math and Blender key views before thinning a sequence. Require matched Unity motion and appearance before substitution.

Start with [the image and its game consumers](references/image-use.md#trace-an-image-through-the-game). Run [review_usage.py](scripts/review_usage.py) with the selected `--path` or explicit `--all-images`. Inspect the picture, trace the live control or renderer and its fallback, and compare the imported format and dimensions with peak sampling. Use the [targeted Unity probe](references/asset-audit.md#open-selected-assets-in-unity) as needed. For a purely informational request, keep this read-only and skip websites, package searches, builds, packing plans and compression trials. For an active optimization continue to trials and verification.

[Choose what must remain](references/image-use.md#choose-the-smallest-set-that-still-works). Check retirement, replacement, sharing and splitting before reducing the surviving images. For UI families and game-wide reviews, include [UI reuse discovery](../unity-ui-art-optimization-skill/GUIDE.md#choose-an-operation) for size and color variants, state graphics, Repeat and sliced borders. Keep existing renderers and hierarchy.

[Report or verify the net effect](references/image-use.md#verify-the-net-effect) across all consumers. For authorized changes, preserve identities, compare rendered results in Unity and retain originals on seams, color shifts or other regressions. Use [the texture workflow](references/texture-optimization.md) for a measured reduction or explicit inventory comparison. Use a package only for requested delivery evidence or necessary final verification of a concrete change.

For builds intended for players, [announce Data Saver and verify the default delivery](../unity-performance-skill/GUIDE.md#review-every-unity-task). Reconcile the entire input inventory with the built textures, including local and remote groups. Surface any missing or unsupported content and measure the selected download separately from all hosted alternatives.

For authorized WebGL optimization, continue from the inventory to the WebGL texture compression and quality selection operation in [Unity Performance](../unity-performance-skill/GUIDE.md#review-every-unity-task). Measure the final compressed files, compare native browser frames, exercise the real game path, and recheck the chosen build. Preserve the read-only boundary for feasibility and website-only requests.

## Open asset review mode

Use this for an explicit website or platform inventory request. For an image optimization question, [trace usage](#review-and-optimize-textures) instead.

For a library request, open the two-column preview first. For advice, open the same page at `#plan` or `#clusters` for groups only. Verify the [visual comparisons](references/visual-review.md) and both delivery columns. [Rank by cost and evidence](references/visual-review.md#prioritize-the-review). Check actual in-game peaks for resolution trials. Run a separate project scan for removal questions. Keep small effects and unverified matches in Reference. Leave source files, bindings and imports unchanged.

Resolve the game directory and run the [local project command](references/asset-audit.md#open-asset-review-mode) with `python3 -B "<skill>/scripts/review_project.py" --project "<game>" --live`. Default to the complete WebGL build. Follow project release preparation and profile selection in the isolated copy. Keep the platform page `index.html`, `audit.json` and `assets.csv` together in the selected game's ignored `Cache/temp-*/review/`. Check `target`, `playerStatus`, `deliveryBytes` and `coreBytes`. Use the final output for download sizes. Report missing measurements explicitly. When the user wants to see the result, open the returned URL in the built-in browser and verify both columns, one Resources input and one Addressables input against the inventory. Rebuild after changing inputs.

Keep the measured platform and both totals visible at phone and desktop widths. Show a folder with distinct Unity input bytes, a right arrow, then a green package with the local and remote release total. The button opens the exact measurements. Use separate local and remote columns with one measured total each. Show source bytes → direct packed bytes on each card. In each column, show image assets first and other files below them. Sort each group from largest to smallest by its green packed byte count, with unmeasured cards last. Break ties by larger source size, then path. Open images at native source pixels with a single bottom row for source size, target, packed size on the selected side and pixel dimensions. Keep scene, Resources, Addressables and atlas details behind the information control. Keep the main grid free of additional filters, section titles, counts and legends. Keep recorded package members even without a scene reference.

## Open the standalone asset website

For a named game or the current Unity project, [open asset review mode](references/asset-audit.md#open-asset-review-mode) by default. For build inclusion or scene attribution, use [the Player website commands](references/player-build-inputs.md#open-the-standalone-asset-website). Verify a large file, a scene and an unassigned or shared input when present. Report source totals separately from package bytes. For nested objects in a specific build, [inspect its archive](#inspect-a-package).

## Inventory the current Unity build inputs

[Choose the export command](references/player-build-inputs.md#choose-the-export-command) for the saved target and profile. Use an isolated scan for new or changed Addressables inputs. Check the returned issues and [reconcile scene totals](references/player-build-inputs.md#reconcile-project-and-scene-sizes) using distinct source paths.

## Find a scene and its assets by ID

[Resolve the supplied GUID](references/player-build-inputs.md#scene-id-lookup) with [scene_assets.py](scripts/scene_assets.py) using the game's saved `--review` folder or an explicit `--inventory`. Verify the scene path, asset rows and source bytes.

## Build and review a fresh package

Use [review_package.py](scripts/review_package.py) when the user requests the final bytes for a new artifact. Install the pack and reader dependencies using the [first-run guide](references/build-and-review.md). Pass the requested package format and a new work directory. The standalone Android route uses the project's saved inputs and a selected Build Profile when provided. Registered projects and IPA exports use the project's existing build command.

Review the exact archive bytes and SHA-256 printed at the end. Read `report/index.html` for the gallery and `report/game-assets.json` for the grouped list in code. The build must succeed and produce the requested file before inspection begins. Keep the audit of an existing package for a request that names that artifact.

## Run the local package audit

[Audit the selected archive](references/package-inspection.md#run-the-local-package-audit) for ranked game assets, CSV export, duplicate textures or lossless candidates. Check [what each finding proves](references/evidence.md#read-the-audit-findings) before changing import settings.

### Verify a YoFaPublisher package

[Match the artifact to its receipt](references/package-inspection.md#verify-a-yofapublisher-package) by target, bytes and SHA-256 before using the frozen source revision.

## Inspect a package

[Build an offline gallery](references/package-inspection.md#inspect-a-package) from the selected archive. Verify coverage, grouped asset ownership and shared compressed entries. Report incomplete extraction explicitly.

## Refresh a gallery

[Render the saved inventory](references/package-inspection.md#refresh-a-gallery) and verify the menu, asset groups and size modes. Rescan the original artifact if evidence is missing.

## Embed the verified viewer

[Integrate the viewer](references/package-inspection.md#embed-the-verified-viewer) with the host page and verify its dependencies and archive identity.
