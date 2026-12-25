# WebGL download size

## Measure a WebGL player floor

Use the [Unity 6.3 and 6.7 replay](../../examples/webgl-floor/README.md) for a requested lower bound. Start with an empty camera, then require a visible quad using the [single-pass shader](../../examples/webgl-floor/Flat.shader). For Canvas games include an actual uGUI Image. The [6.6 and 6.7 comparison](../../examples/webgl-floor/README.md#match-the-66-and-67-quad) covers the quad only. Compare like scenes, browser features, compiler settings, exception policy and response roles. Record any differences. Check the resolved package graph before attributing a reduction to the editor. Match a production game's UI, masking, effects and dynamic loads before considering a migration.

- In URP check both the active Quality override and Graphics pipeline, all renderer assets and the live global stripping settings. A camera with post-processing disabled can still pull Film Grain textures. With no runtime use, compare `stripUnusedPostProcessingVariants` on and off, keep 2D stripping fixed and recount the packed textures. Never remove package assets in place.
- Verify the actual Bee compile and link actions. On 6000.7.0f1 `DiskSizeLTO` selected `-Os`, while `DiskSizeMaxLTO` selected `-Oz`. On 6000.3.6f1 the ordinary LTO compile and link flags differed. Keep WebAssembly 2023 and exception support explicit. Reject any smaller player that only clears the camera, throws after startup or loses a required pass.
- Only the isolated probes can assume empty shader lists, no reflection, stripped optional variants and no dynamic content. The [game comparison](#preserve-game-content) still requires the same functionality, motion, first use and error paths.

## Preserve game content

For maximum compression, keep the approved game's content and quality fixed. Reuse the same import settings, resolution, texture blocks, mip chain, color space, audio, languages, animation, effects, frame policy and controls. Treat an explicit quality change as a separate comparison. Do not silently select a lower tier, disable an effect, replace skeletal motion with stills or defer mandatory assets to meet a target.

1. Freeze the working artifact and its settings. Match game, version inputs, server profile, lighting, locale, scene, device and test data. Preserve every selectable path. When no same-content baseline exists, report an inventory only. Work on an isolated copy.
2. Separate code, data and compression. Compare the final Wasm, data and JS framework individually. Inspect uncompressed Wasm and IL2CPP metadata too. A broad serializer, reflection root, generic instantiation or preserve rule can retain both executable code and type metadata. Check the linker output and registrations before attributing a change. For a narrow wire reader preserve exact IDs, decimal precision, null and failure behavior, duplicate handling and depth constraints. Test actual protocol fixtures and malformed input. Never remove a library by name alone.
3. Prove non-use before stripping. Inspect scene and graphics bindings, all quality settings, always-included shaders, keyword combinations, runtime loads, Resources, material preload lists and external bundles. Use the reviewed [canvas adapter](web-player.md) only on a matching solid-clear receiver. Trace skybox, baked lighting, reflections, shadow, depth and motion passes separately from custom effects. Keep real users and uncertain dependencies. Only omit a normal bake or lighting shader for a fixed profile with no reachable consumer, including transitions, recovery and optional modes.
4. For each host-supported transport compare Gzip and Brotli on identical input. Keep the smaller verified representation per role after decoding and comparing every byte. Preserve a gzip-only host constraint. Test MIME, Content-Encoding, cold boot, first use, cache re-entry and interrupted transfers. A smaller ZIP, a smaller three-file download and a faster first frame are separate results.
5. Audit the shipped files, then replay the game. In the installed Performance Skill use the following command on a single Unity 6 Build directory or its ZIP. The independent checkout needs the requirements environment and Node. Omit `--before` for a first inventory.

~~~sh
python3 -B "$skill/scripts/web_content.py" "$candidate" --before "$current"
~~~

Read `currentThenNew` left to right. The three-file total counts each actual encoded response once. Count HTML, loader, profiles, streaming bundles and deferred bytes separately, including all requests through first use. Shader objects and serialized cubemap and metadata sizes are diagnostics inside the decoded data. Never add them to the compressed download or infer individual savings from them. Isolate one setting at a time when claiming causality.

The reader targets one complete UnityWebData1.0 player with embedded data.unity3d and IL2CPP metadata. It rejects duplicate or missing core files and exits unsuccessfully when compared embedded textures, clips, audio, text assets or font content differs. It resolves clip script references by class identity. Dependency names are investigation leads. For external content, multiple tiers or a different layout, use the project's own manifest and check each reachable payload. An unreadable object or missing coverage leaves that content unverified.

For the [Unity 6000.7.0f1 WebGL probe](../../examples/performance-cases/README.md#webgl-build-size), the reader presents aligned UnityFS v9 blocks to UnityPy 1.25.4 in memory. It accepts the verified leading directory layout and raw or LZ4 blocks. It checks block offsets, padding and file extents before reading objects. Report unsupported layouts separately and preserve the original encoded files for size and digest checks.

Reconcile removed shaders against actual use. Check meshes, rig and control bindings, fonts and glyphs, sound, particle fallback, lighting, visible motion over time, error paths, representative interactions and game results. Compare deterministic full frames at matched times and sample moving regions during live play. Keep the previous artifact if validation fails. A matching inventory alone cannot certify behavior. Accept an improvement only for a smaller measured target with the same complete experience.

### Reproduce the checks

Run `python3 -B -m unittest discover -s "$root/tests" -p test_web_content.py` with `root` set to the optimization checkout. The synthetic 900 to 800 byte comparison retains the same content signatures. The smaller 700 byte alternative changes both a 128-pixel texture and a clip key and fails the content check. The mixed-codec fixture decodes a real Brotli program and rejects a second copy of its data file. These fixtures test decisions. Use the receiving game's build for size or performance claims.

## Measure each change

**Use the receiving project's workflow first.** Read its build instructions, optimization record, accepted trade-offs and rejected experiments before editing. Follow its order, build targets, measurement boundary, CI job, device coverage and release gates. They override the defaults below. Revisit a rejected option only when its constraint or the evidence changes. Keep project-specific settings, access and results with the game.

Run the [build checks](#check-the-build-inputs) before using a new runner or comparing a new baseline.

1. Trace the loader through configuration, first visible frame and first use. List the files it actually waits for. Freeze a baseline revision and record the Editor, profile, scene, player settings, package lock, content build, locale, cache and host. Isolate generated imports and restore only changes made by this run.
2. Change one cause. Rebuild the same target with the same content procedure and all postprocessors. Compare final compressed bytes per file and in total. For a required CI comparison use paired successful runs of the same job and step. Label local pairs separately. A local pair cannot certify a CI result. Follow the project's authorization for publication or deployment.
3. Run the affected path in the built Player. Verify expected output as well as errors, fallback and reentry. Replay from a cold cache through the same final state, including deferred content. Repeat marginal results to establish build noise. Keep a verified improvement, or revert the experiment and record why. Use the last accepted build as the next baseline.
4. Report each file's before, after and signed byte delta. Investigate every increase, even when the sum falls. Trace it to build inputs or a measured trade-off. Flag unexplained growth and untested targets explicitly. A Build Report ranks packed objects, while a compressed file measures delivery. Shared compression prevents assigning exact gzip savings to a single object from its raw size.

For a loader waiting on the standard gzip triple, use [webgl_size.py](../scripts/webgl_size.py) on **two final Build directories** or **two isolated CI step logs** containing plain `ls -l` byte counts. It excludes the loader, config, catalogs and remote bundles. Use the game's own measurement for hashed names, other compression or a different file set.

```sh
python3 -B "$skill/scripts/webgl_size.py" "$before/Build" "$after/Build" --strict
python3 -B "$skill/scripts/webgl_size.py" "$before_log" "$after_log" --name player --strict
```

Set `skill` to the `unity-performance-skill` directory in this checkout. Use `--same-content` for lossless repacking. It requires two directories and compares the decoded SHA-256 of each pair. Logs only establish byte counts. Supply a single run per input. Missing, duplicate and mixed builds fail closed.

Use `--strict` by default for verification. It rejects the same input twice, any unexplained increase in a single file and any excess over a supplied `--budget-bytes` value. Investigate a failure against the build inputs and decoded output. Preserve the original comparison. For a verified, accepted trade-off, add one `--explain 'wasm.gz:10=reason backed by the paired builds'` per affected file with the actual positive delta in bytes. Verify the reason in review. A stale, duplicate or empty explanation fails. Explanations cannot override a budget. Leave the option off for exploratory reports.

Keep optimization commits separate from feature delivery. Compare the complete branch against its declared base, and each experiment against the last accepted result. Record both revisions, profile differences and job links. Report the sum of the three final files first. List configuration, bytes through readiness, remote bundles, the complete deployment and transfer across the same user actions separately. Avoid adding overlapping rows. A deferred request is still part of the download whenever it runs.

Measure time to a visible game with a host signal and a frame check. Distinguish normal configuration from a readiness timeout. Report early-window transfer with explicit endpoints, then total transfer over matched interactions including retries. Count remote content moved past entry separately. A smaller initial download alone establishes neither faster startup nor lower memory use.

For alternative texture payloads, [compare selected quality tiers](webgl-tiers.md#replay-texture-only-variants) at matched browser moments. Keep initial transfer, total hosted variants and decoded texture memory separate.

## Check the build inputs

- Use a comparison job without deployment, version bumps or publishing. Record the actual checkout revisions. Resolve the chosen profile in both projects and review the individual settings that differ. A matching profile name alone is insufficient.
- Check private package access on the actual runner before launching expensive builds. Resolve the manifest and lock together. Use only authorized dependency sources. If a project permits an offline copy, verify its locked commit and exact content in both temporary projects. Preserve the game's tracked manifest and lock. Keep private sources in the approved location.
- Check both Unity's build result and error count. A player can be emitted with logged errors. Reject any candidate with errors. If the project permits a historical build with known diagnostics as a size reference, identify its exact revision, full messages, counts and steps. Report it separately. Verify that a changed message, a different revision or the same report submitted as a candidate fails. Never reuse a failed or incomplete build.
- Trace an Addressables entry by its GUID and resolve the imported source path before writing an assertion. A legacy address can have a different extension. Check the runtime key separately. Test a wrong key, missing reference and a valid lookup in the same target.
- For a small byte delta, check the decoded digest first. Gzip timestamps can change while the payload stays identical. If the data payload changed, compare its member sizes and hashes, follow changed serialized objects and inspect imported media. Verify differences in generated build IDs or resource references before attributing growth to art or code. Keep the original counts.

## Verify first use

Trace each affected control and event from its owner through serialized references, generated catalogs and the packed player. Turn the receiving project's decisions into tests before accepting a smaller build.

- Preserve existing Canvas, uGUI and TextMeshPro controls in both orientations. Check history, details, settings, popups, loading feedback and language switching. Verify the dependency lock, native modules, font source and fallback chain. Inspect bundle dependencies for duplicate base fonts even when the asset has no explicit group entry. Exercise offline and maintenance messages with the supported scripts.
- Keep critical win effects available before the first result. Direct local dependencies need no remote preload. For remote content, verify the target platform actually caches background downloads, retains no unnecessary live objects and reuses the download on first open. Exercise the first win on a slow connection. A timeout that silently drops an effect fails this check.
- Keep settings and language selection responsive. Verify local availability or successful background caching, visible feedback for pending actions, recovery and reentry. Opening a selector should not block on every language pack.
- Inspect effective group settings and the **built** request path. Test a temporary error, persistent failure and stalled reads in fresh browser sessions against a local host. Check actual attempts, timeout behavior, readiness, absence of duplicate loads and recovery. A passing configuration assertion alone does not demonstrate browser retries.
- Run a negative case in a disposable copy by restoring the defective setting. Require a failure for the intended reason, restore the fix and rerun the same check. Preserve the regression in the receiving project's suite. Keep private build results and project-specific thresholds there.

## Trace the program and framework

For a three-file gzip target, first subtract the final compressed data file from the requested byte budget. That difference is the allowance for Wasm and framework JS together if data stays fixed. A negative allowance means the data alone exceeds the target. Report remaining bytes against the complete download. Keep deferred transfers visible.

Before the next build overwrites Bee output, save each run's `ManagedStripped` inventory, `UnityLinkerToEditorData.json` and `il2cppOutput/UnityClassRegistration.cpp` beside its final Build directory in disposable storage. Locate them from that build's log. Pass separate C++ snapshots to `--registrations`. This optional check compares registration calls and rejects missing, repeated or shared input. Confirm any difference against the linked output. DLL sizes and module names alone cannot predict compressed savings.

1. Follow the largest remaining dependency through scene and Resources objects, generated Addressables preservation rules, reflection, package defines and the native registration list. Check forced backends even when the managed assembly must stay for compilation.
2. For a forced 3D physics backend in a 2D game, inspect enabled scenes, inactive children, prefabs, remote content, spawned components, raycasts, UI blocking, collisions, particle triggers, animation helpers and tests. Keep the API packages required by plugins. If the Editor offers **GameObject SDK → None** and there are no consumers, try it in a fresh copy and restart the Editor. Verify the selected SDK and the missing backend registration. The setting applies project-wide. Check every affected target and preserve 2D dependencies such as masks. Never copy another project's serialized backend ID.
3. Trace unused debug panels and image exporters back to their callers. Keep Editor, development and test capabilities. Confirm active release-only guards from actual stripped methods and native modules. Respect generated protocol files and serialized component identities.
4. Rebuild one candidate at a time. Compare the final gzip triple, full catalog and decoded artwork. Recheck the original test inventory and cold browser boot with local fixtures. Verify normal readiness before timeout, input in both orientations, actual outgoing mode and returned state, rare effects and recovery. Discard changes that only shrink intermediates or alter a required path.

## Select an experiment

| Evidence | Candidate and required proof |
| --- | --- |
| Wasm or IL2CPP metadata grew | Check the active release profile and actual code-generation flags. Compare size-focused optimization, stripping and exception settings independently. Follow editor tools through **transitive** package dependencies, version defines, managed linker output and final Wasm. Keep editor capabilities available. Check reflection, native layouts, serializers, runtime-generated types and protocol round trips before narrowing preservation. |
| An engine module looks unused | Profile the game's own devices, scenes, rare effects, masks, texture fallback formats, audio and input. Keep a recovery path. Confirm the build actually applied the stripping settings on a clean import. Audit managed assemblies and native submodules independently. A checkbox or another game's profile is insufficient evidence. |
| Textures, shaders or fonts dominate the data file | Trace scene references, Resources, preload lists and fallback chains. Check actual packed duplicates by GUID and decoded payload. Compare wrap, sampler, material and peak display size before merging. Measure atlas padding against separate textures. For pipeline or shader changes audit serialized material references, runtime keywords and matched captures for missing or pink renders. |
| Font fallbacks pull every language into startup | Keep the initial language complete. Measure static base glyphs, per-locale downloads and source-font retention for live shaping. Include dynamic strings and currency symbols. Test cold selector, fallback, concurrent loads and unsupported text. For baked shaping use ordinal keys, compare glyph IDs, offsets and advances, and test unknown runs without a warm cache. |
| A feature is loaded before use | Group by actual usage boundaries. Verify the shipped catalog and dependency graph, request counts, cold first use, repeat opens, slow or failed loads, cancellation and release. Keep the first visible screen intact. |
| A postprocessor rewrites compressed output | Run after the last writer, preserve loader markers and verify the decoded bytes before replacement. Check hashes, filenames, manifest, headers, browser decoding and build time. A changed response header or cache policy alone leaves file size unchanged. |

## Replay a comparison

Here is a synthetic CI listing with a one-file increase hidden by an overall reduction. Run in the project's disposable workspace. The numbers exercise accounting only.

```sh
printf '%s\n' '-rw-r--r-- 1 ci ci 500 Jan 1 12:00 player.data.gz' \
  '-rw-r--r-- 1 ci ci 900 Jan 1 12:00 player.wasm.gz' \
  '-rw-r--r-- 1 ci ci 100 Jan 1 12:00 player.framework.js.gz' > before.log
sed -e 's/500 Jan/430 Jan/' -e 's/900 Jan/910 Jan/' before.log > after.log
printf 'RegisterModule_Core();\nRegisterModule_PhysicsBackendPhysX();\n' > before.cpp
printf 'RegisterModule_Core();\n' > after.cpp
python3 -B "$skill/scripts/webgl_size.py" before.log after.log --budget-bytes 1200 --registrations before.cpp after.cpp
```

Add `--strict` to the example. The command fails on the hidden Wasm increase and the missed budget. Repeat with `--budget-bytes 1440 --strict --explain 'wasm.gz:10=synthetic fixture changes 900 to 910'` in place of `--budget-bytes 1200` to replay the passing boundary. The original 1,200-byte budget still fails even with an explanation.

The synthetic total falls from 1,500 to 1,440 bytes (−4%) while Wasm grows by 10. The code subtotal is 1,010 against a 770-byte allowance, leaving the download 240 bytes over budget. The absent PhysX registration illustrates why a module change needs a separate byte measurement. Repeat on the receiving build before claiming a saving.
