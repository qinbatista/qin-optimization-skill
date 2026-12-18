# WebGL release and network checks

Use this route for WebGL package size, first download, weak or strong connections, CPU classes, browser stalls and caching. Use the [platform table](platform-delivery.md) for native targets. Qin Optimization owns the reusable profile, browser probes, archive audit, failure cases and thresholds. Unity Testing selects the target and evidence. The game supplies a local test host, real actions, receipt assertions and product budgets.

## Configure one release

1. Start from the game's isolated WebGL target. Keep the source profile, scene dependencies and import settings intact. Bind one requested quality tier. The [single-tier profile](../scripts/webgl/profiles.json) targets the Data Saver lite release. Check the [build adapter](web-player.md) for the isolated marker, actual format, asset-use policy, cache setting and compiled stripping evidence. Check unsupported graphics, WebAssembly, render fallback and retry before the first gameplay test.
2. The [WebGL builder](../assets/web-player/WebRelease.cs) uses Gzip, engine stripping, High managed stripping, IL2CPP OptimizeSize, browser data caching and a detailed report. Keep decompression fallback disabled on the header-aware host. Verify code and shader reachability, serialization and dynamic assets. Select a smaller lossless transport per file only with matching decoded bytes and actual server headers. Keep a supported Gzip transport when Brotli cannot be served. Recheck application/wasm, JavaScript, content encoding, hash-based URLs and cache revalidation on the delivered host.
3. Pack only the target's group, [catalog and settings](web-player.md#local-addressables). Verify the final ZIP against its SHA-256, manifest, payload roles, decoded identities, Wasm signature, loader, optional content and [content baseline](webgl-size.md#preserve-game-content). Keep art, sound, animation, locale, feature path and service mode fixed. A failed or missing comparison gives no savings claim.
4. Count the compressed data, Wasm and framework as the initial three-file payload. Report HTML and loader separately. Initial response bodies include all five. Show the final ZIP, first-use optional traffic, cumulative response bodies, return-visit network bytes and browser timing individually. Local groups ship in the ZIP and the browser may still request them. Never add ZIP size to network transfer.

On re-entry compare the measured startup hint and selected renderer again. Cached startup can make a formerly slow visitor eligible for the small ambient profile. Report its newly transferred body bytes separately from the browser's transfer size including overhead. A cached file can retain its encoded size while transferring zero bytes. Do not infer a zero-byte visit from cached player binaries. Check the document, loader, optional transfers and later event requests independently.

## Match network and CPU independently

Use the [same profile source](../scripts/webgl/profiles.json) for each supported local test. Run cases sequentially. Start each in a fresh browser context, with the same headless browser, reported core count, viewport, input and ZIP. Re-enter in that context for the warm result. The reference CPU is the unthrottled host. Slowing its main thread by a factor of four is a simulation. Test a separate two-core capability hint and a sixfold slowdown. Neither setting proves performance on a phone or a physical low-end CPU.

| Network | Host at 1× | CPU slowed 4× |
|---|---|---|
| 20 Mbps, 40 ms configured latency | `wifi` | `wifiSlowCpu` |
| 1.2 Mbps, 400 ms configured latency | `threeGNative` | `threeG` |

Record the actual WebGL draw calls. Keep Unity readiness, first visible draw after readiness, first accepted action, settlement, idle and action FPS, p95 frame intervals, stalls over 100 ms, optional requests and warm transfers. Record the selected effects path and why. Report simulation settings and observed browser hints independently. One observation is a smoke check. Repeat and show spread under fixed load to claim a performance change.

- `archive` checks all four combinations plus 4 Mbps, 150 ms, two reported cores and CPU at 4× slowdown. Verify the extracted default ZIP and unmodified boot before instrumented play. Require one accepted action, matching result, real frames and no repeated action on revisit.
- `matrix` runs just the four combinations. `quick` samples load, CPU, severe stalls and two faults. `cuts` forces real short HTTP responses for data and Wasm. `rounds` runs the receiving game's deterministic sequence at 1.2 Mbps, 400 ms, 4× slowdown and a two-core hint.
- `full` includes the matrix, normal and 4G cases, 400 kbps, long latency, two-core and sixfold slowdown, irregular and sustained frame delays, data saving, offline play, loader and file failures, recovery, shared traffic, link handoff, disconnect, mouse and touch, partial responses and the product sequence. Use after changes to packaging, loading, caching, browser controls or fallback logic.
- Require the correct archive, browser and profile for each result. Reject missing draws, incomplete coverage, corrupt or extra assets, unapproved transfer, pre-action event bundles, duplicate loads, a missed fallback or a repeated debit. The reference warm threshold applies to compressed runtime transfers. Report product time and size budgets independently. Keep a weak link, slow CPU, frame-delay simulation and device hint distinguishable.

## Run the shared checks

Use the installed `unity-performance-skill/scripts/webgl_checks.py` launcher with Python 3.11+ and Node.js. A command without a ZIP prints the profile and ordered test groups. Inspection alone never produces a browser pass. Use a new empty evidence destination for the registered receiver.

~~~sh
python3 -B "$CHECKS" --suite full
python3 -B "$CHECKS" "$ZIP" --sha256 "$EXPECTED"
python3 -B "$CHECKS" "$ZIP" --suite full --stress "$EVIDENCE/stress" --sha256 "$EXPECTED"
~~~

The last command reconciles the stress group only. Check each remaining group and the game's result receipt separately. For an existing verified archive, keep its hash and unpack it into disposable storage. Test an isolated loopback Mockup. Never direct fault injection or gameplay automation at a live service. Keep one release decision per profile and identify missing evidence explicitly.

For a new receiver call `inventory`, take the groups from `SUITES` and connect the [browser probe](../scripts/webgl/probe.cjs) through the project's registered headless runner. Provide `launch`, the release manifest, test URL and exact ZIP SHA in `info`, selected case names, mode and output. Supply actual viewport, action and tap coordinates, console predicates and settlement comparison in `game`. The reference probes expect the [Qin browser host](web-player.md) with its readiness, loading and effects attributes. Adapt different hosts at that boundary. Use `rounds` before navigation for the long scenario, `partial` with the receiver's HTTP handler and `summarize` for the stress receipts. Preserve actual controls and results. The shared runner never injects rewards or alters game time.

Run [the regression fixtures](../../tests/test_webgl_checks.py) and replay the exact receiver artifact. The tests reject a different profile, duplicate roles, altered decoded content, mismatched core counts and missing cases. The [measured example](../../examples/webgl-delivery/README.md) separates real response bodies from synthetic test data.
