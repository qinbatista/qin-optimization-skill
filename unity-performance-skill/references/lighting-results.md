# Validate recorded lighting measurements

## Verify a lighting run

Use [the measured comparison](../../examples/car-lighting/README.md#replay-the-car) to test the verifier. Keep every game’s full evidence in the receiving checkout. For other games, supply an adapter for their own manifest and capture owners. An ordinary Profiler recording cannot stand in for the files below.

```sh
python3 -B "<checkout>/unity-performance-skill/scripts/lighting_results.py" "<game>" "<game>/LightingBench/Results"
```

The [verifier](../scripts/lighting_results.py) reads data.json and evidence.zip without executing receiver code. It checks the hashes of the listed files relative to Assets and LightingBench, media hashes, case order, references, observed states, device and output. It recomputes throughput, P95, process CPU, average RSS, whole-device utilization and GPU timings. Input paths cannot escape their owner. A new unlisted asset, platform setting or pipeline default still requires a fresh dependency audit. The hash checks detect changes, they do not authenticate a source.

- `matched` means the recorded inputs and the checked counters agree. Inspect both movies before accepting any recommendation.
- `stale` lists changed or missing files. Keep the previous run as history. Resolve dependencies, repeat the bakes and record all affected pairs.
- `incomplete` identifies absent counters. A missing GPU counter is unknown. A measured zero is valid utilization.
- Invalid archives, missing or duplicated frames, mismatched window times, unsupported schemas or changed captures stop verification. Use a fresh complete run.

Check elapsed time with a monotonic clock. Align device samples to half-open wall time windows. Count each positive FrameTiming timestamp once. Process CPU uses one logical core as 100%. RSS includes shared resident pages and can change under system compression. Preserve Unity allocations separately. For close calls repeat in alternate order on a quiet device at the intended frame cap, check temperature, and include first activation or refresh spikes separately.
