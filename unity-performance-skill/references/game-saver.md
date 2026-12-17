# Small game packages across platforms

## Default to Data Saver

For each authorized game delivery, announce Data Saver to the requester **before starting the build** in their language. Explain the scope, possible loss of fine detail and available opt-in choices. A normal build needs no confirmation. Honor explicit quality requests. Keep the default on future ordinary builds. Leave read-only reviews, authoring files and reference builds unchanged.

1. Use the receiving game's registered release entry. Inventory all shipped game assets, including scenes, Resources, sprites, atlases, streaming files, local and remote Addressables and every language. Trace generated atlases back to their inputs. Account for fonts, audio, video, code and dependencies separately. Use compatible size-oriented encoders for each type. Preserve readable text, alpha, sampling, normal and mask channels, required mip levels, shaders and effects. Respect platform support, fallback paths and project constraints. Record exceptions, their bytes and the reason. A missing import is a failed check.
2. Use the [cross-platform planner](../scripts/game_saver.py) and [Unity Editor adapter](../assets/Editor/QinGameSaver.cs) in the isolated receiver. For selectable WebGL use the [browser adapter](webgl-tiers.md#use-the-installed-webgl-planner). Start with 6×6 for detailed surfaces, 8×8 for decorative borders and 10×10 for soft backgrounds at encoder quality 100. Keep the reference import dimensions and assign every output texture by stable ID. Use the project's supported equivalent on other targets and measure again. Never apply ASTC settings blindly to other platforms or data textures.
3. Set the build manifest, default single-variant archive, launcher and initial selection to the smallest verified compatible tier. Keep opt-in variants in a separate selectable distribution when requested. Before the first player download, paint a visible localized notice with the current quality, estimated bytes and any choice. Keep the selection visible after startup. Detect explicit alternatives accurately. Check the single archive contains only the chosen data and dependencies.
4. For browser players, run the [playback and inventory checks](webgl-tiers.md#from-resource-review-to-a-measured-change). Check first use of deferred groups separately. Require a cold navigation without a quality override, a pre-download notice, matched imports and a single chosen payload. If the smallest candidate is visually unacceptable, retry or document the exception and announce the actual choice. Report the smallest verified option within tested candidates and devices. Retain rejected evidence with the receiving game.

## Build the player

Start every game, platform, build flavor and CI route in Data Saver mode. This applies to the player, content updates, local bundles and remote groups. Record the default in the receiving entry, single package and pre-download notice. State it on the download page or installation instructions of a native package and before in-game asset downloads. A platform with no variant selector still uses the minimum verified production package. Deliver optional variants separately.

Use `python3 -B "$skill/scripts/game_saver.py" StandaloneOSX inventory.json > data-saver.json` in the tagged workspace. Pass the exact active Unity BuildTarget name. The inventory maps paths to roles, for example:

```json
{
  "Assets/UI/Token.png":{"surface":"detail"},
  "Assets/UI/Rim.png":{"surface":"frame"},
  "Assets/Sky.png":{"surface":"background","alpha":false},
  "Assets/Lookup.png":{"surface":"data","preserve":"Shader requires exact samples"}
}
```

Copy `QinGameSaver.cs` to an Editor folder in the build copy and call `Qin.UnityPerformance.QinGameSaver.Apply("data-saver.json")` before packing content and calling BuildPipeline. Mark a texture opaque only after validating all uses. Preserve data maps, cutout thresholds, color space and exact samples where required. Inspect atlas output settings separately. On an uncompressed fallback, fix the input in the build copy, verify alignment and remeasure. Do not silently pass through raw color.

| Target | Initial candidate | Validate on delivery |
| --- | --- | --- |
| Android | ETC2 RGBA or opaque ETC with Crunch. Use `--astc` for an ASTC device group. | Compare AAB per-device splits or the requested APK, install and exercise first use. |
| iOS, tvOS, visionOS | ASTC for supported hardware. Use `--no-astc` to trial platform compression on a different device set. | Measure the target export, thinned package when available, and runtime fallback. |
| macOS, Windows and Linux | DXT5 or opaque DXT1 with Crunch | Check non-block-aligned images, alpha and actual serialized payloads. Verify the signed player and distributable archive. |
| WebGL | Use `--astc` on compatible hardware or the platform encoder. | Compare the [browser requests](webgl-tiers.md#use-the-installed-webgl-planner), device support, fallback and deferred downloads. |
| Other Unity targets | Request the active platform encoder, or supply its documented platform key and validated format. | Inspect both the actual importer and built content before accepting any target-specific default. |

Use Release, size-oriented code generation and safe stripping supported by that project. Measure engine and metadata separately. Exclude unused release dependencies, reference art, debug files, diagnostics and alternate tiers after proving they are unnecessary. Compare packaging compression, required architectures, fonts, audio codecs, shared bundles and repeated content. Preserve required device coverage, localization, gameplay and runtime quality. A build intended for diagnostics keeps its required instrumentation.

## Test the minimum before selecting it

For a size-first release, compare the role-based settings with a stronger encoding of the same inputs. Use the `compact` class for an isolated trial of 12×12 ASTC on compatible devices or Crunch quality 25 on a supported desktop or Android route. Keep special-purpose exceptions intact. Inspect the actual package, text, alpha, moving specular highlights, high-value symbols and reward states. Compare matching code and repeat gameplay. Promote the smallest passing result into the build profile, archive and initial selection. Keep the original preset available for comparison. State fine-detail loss before download. Do not carry one game's device approval to a different game.

## Choose the smallest complete result

For each platform compare the same content and device scope. Feed `game_saver.smallest(candidates, required)` the independent inventory IDs and final candidate records with `target`, `assets`, `packageBytes`, `remoteBytes` and `passed`. Require a real package, inspected formats, matched rendering, input, effects and settlement checks before passing a candidate. Separate install size, cold transfer, total downloaded content and memory. Include remote bytes once and compare full delivery for the same journey. Preserve the previous working release if verification fails. With one candidate report only its measured size.

Run `test_game_saver.py` against the installed mirror. Its controlled example selects a complete 1,100-byte package over a 500-byte package with 700 remote bytes, an incomplete package and a failed smaller candidate. Target selection tests exercise only the planner. Build and replay a real release for device claims.
