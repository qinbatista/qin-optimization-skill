# WebGL download size

## Measure each change

**Use the receiving project's workflow first.** Read its build instructions, optimization record, accepted trade-offs and rejected experiments before editing. Follow its order, build targets, measurement boundary, CI job, device coverage and release gates. They override the defaults below. Revisit a rejected option only when its constraint or the evidence changes. Keep project-specific settings, access and results with the game.

1. Trace the loader through configuration, first visible frame and first use. List the files it actually waits for. Freeze a baseline revision and record the Editor, profile, scene, player settings, package lock, content build, locale, cache and host. Isolate generated imports and restore only changes made by this run.
2. Change one cause. Rebuild the same target with the same content procedure and all postprocessors. Compare final compressed bytes per file and in total. For a required CI comparison use paired successful runs of the same job and step. Label local pairs separately. A local pair cannot certify a CI result. Follow the project's authorization for publication or deployment.
3. Run the affected path in the built Player. Verify expected output as well as errors, fallback and reentry. Replay from a cold cache through the same final state, including deferred content. Repeat marginal results to establish build noise. Keep a verified improvement, or revert the experiment and record why. Use the last accepted build as the next baseline.
4. Report each file's before, after and signed byte delta. Investigate every increase, even when the sum falls. Trace it to build inputs or a measured trade-off. Flag unexplained growth and untested targets explicitly. A Build Report ranks packed objects, while a compressed file measures delivery. Shared compression prevents assigning exact gzip savings to a single object from its raw size.

For a loader waiting on the standard gzip triple, use [webgl_size.py](../scripts/webgl_size.py) on **two final Build directories** or **two isolated CI step logs** containing plain `ls -l` byte counts. It excludes the loader, config, catalogs and remote bundles. Use the game's own measurement for hashed names, other compression or a different file set.

```sh
python3 -B "$skill/scripts/webgl_size.py" "$before/Build" "$after/Build"
python3 -B "$skill/scripts/webgl_size.py" "$before_log" "$after_log" --name player
```

Set `skill` to the `unity-performance-skill` directory in this checkout. Use `--same-content` for lossless repacking. It requires two directories and compares the decoded SHA-256 of each pair. Logs only establish byte counts. Supply a single run per input. Missing, duplicate and mixed builds fail closed.

Measure time to a visible game with a host signal and a frame check. Distinguish normal configuration from a readiness timeout. Report early-window transfer with explicit endpoints, then total transfer over matched interactions including retries. Count remote content moved past entry separately. A smaller initial download alone establishes neither faster startup nor lower memory use.

For alternative texture payloads, [compare selected quality tiers](webgl-tiers.md#replay-texture-only-variants) at matched browser moments. Keep initial transfer, total hosted variants and decoded texture memory separate.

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
python3 -B "$skill/scripts/webgl_size.py" before.log after.log
```

The measured total should move from 1,500 to 1,440 bytes (−4%). Investigate the 10-byte Wasm increase separately. Repeat the procedure on the receiving build before claiming a saving.
