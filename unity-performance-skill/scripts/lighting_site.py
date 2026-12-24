"""Rebuild the public teaching data from the pinned UnityCar evidence."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

from lighting_results import rows, verify_rounds

REVISION = "e059a0dbd1cbde1c7187f5e2e9b761a9d377fbd0"
REPORT_SHA256 = "04566642e18b85e5153758c5275efb934bff1e07d04c81a4710d37276015aa95"
ROOT = Path(__file__).resolve().parents[2]
DESTINATION = ROOT / "site/lighting/data.js"
STATE = ("scale", "lights", "key", "path", "maps", "probes", "maskMaps", "probe", "slicing",
         "ao", "ssr", "global", "post", "shadowAtlas", "boxProjection", "surface")
METRICS = ("fps", "meanMs", "gpuMs", "p95", "cpuPct", "gpuPct", "rss", "gpuSamples", "gpuFrames")


def extract(report):
    raw = (report / "data.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != REPORT_SHA256:
        raise ValueError("Use the public LightingBench results at " + REVISION)
    data = json.loads(raw)
    if (data["frames"], data["rounds"], data["clip"], len(data["records"])) != (480, 3, 48, 46):
        raise ValueError("Recheck measurement, lesson and playback assumptions")
    samples = {}
    with zipfile.ZipFile(report / "evidence.zip") as archive:
        for record in data["records"]:
            key, ref = record["id"], record["ref"]
            if key in samples or not key.isalnum() or (samples and ref not in samples):
                raise ValueError(f"Unexpected pair for {key}")
            state = json.loads(archive.read(f"{key}/state.json"))
            target = state["screen"], state["engine"], state["device"], state["api"]
            if state != record["state"] or target != ("1280x720", "6000.7.0f1", "Apple M4", "Metal"):
                raise ValueError(f"Recheck capture settings for {key}")
            if key in ("current", "native"):
                file = ROOT / "examples/car-lighting" / f"{key}.jpg"
                if hashlib.sha256(file.read_bytes()).hexdigest() != data["media"][file.name]:
                    raise ValueError(f"Baseline capture differs for {key}")
            windows, frames, gpu = (rows(archive, key, name) for name in ("windows", "frames", "gpu"))
            metrics = record["metrics"]
            totals = verify_rounds(metrics, windows, frames, gpu, data["frames"], data["rounds"])
            elapsed = [float(w["elapsedMs"]) for w in windows]
            if round(sum(elapsed) / len(frames), 3) != metrics["meanMs"]:
                raise ValueError(f"Mean interval differs for {key}")
            samples[key] = {
                "ref": ref, "title": record["title"], "input": record["why"],
                "state": {k: state[k] for k in STATE},
                "ms": elapsed, "cpu": [float(w["processCpuMs"]) for w in windows],
                **totals, **{k: metrics[k] for k in METRICS}
            }
    return samples


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path, help="UnityCar LightingBench/Results directory")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    samples = extract(args.results)
    records = [f'  "{key}": ' + json.dumps(r, ensure_ascii=False) for key, r in samples.items()]
    result = f'const recordingRevision = "{REVISION}";\nconst recordings = {{\n' + ",\n".join(records) + "\n};\n"
    if args.check:
        if DESTINATION.read_text(encoding="utf-8") != result:
            parser.error("The public lighting data differs from the replay")
    else:
        DESTINATION.write_text(result, encoding="utf-8")
    print(f"Checked {len(samples)} cases and {len(samples) * 1440:,} timed frames")


if __name__ == "__main__":
    main()
