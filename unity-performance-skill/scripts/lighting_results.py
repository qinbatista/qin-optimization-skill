"""Check a saved Unity lighting comparison against the live assets and raw capture windows."""
import argparse
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import re
import statistics
import zipfile


def digest(data):
    return hashlib.sha256(data).hexdigest()


def compare_inputs(root, inputs, scripts):
    if not inputs or not scripts:
        raise ValueError("The capture has no input inventory")
    changes = []
    for location, files in ((root / "Assets", inputs), (root / "LightingBench", scripts)):
        base = location.resolve()
        if not base.is_relative_to(root.resolve()):
            raise ValueError(f"Unexpected input root {location.name}")
        for rel, expected in files.items():
            path = (base / rel).resolve()
            if not path.is_relative_to(base):
                raise ValueError("Input outside the receiving project")
            if not path.is_file() or digest(path.read_bytes()) != expected:
                changes.append(f"{location.name}/{rel}")
    return changes


def rows(archive, key, name):
    with archive.open(key+"/"+name+".csv") as raw:
        return list(csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8")))


def verify_rounds(measurements, windows, frames, gpu, count, rounds):
    if len(windows) != rounds or len(frames) != count*rounds or rounds < 1 or count < 1:
        raise ValueError("Incomplete sampling")
    times, usable, loads, rss, seen = [], [], [], [], set()
    for r, w in enumerate(windows):
        part = frames[r*count:(r+1)*count]
        if int(w["round"]) != r or int(w["frames"]) != count:
            raise ValueError("Window mismatch")
        for i, sample in enumerate(part):
            if int(sample["round"]) != r or int(sample["index"]) != i or not float(sample["wallMs"]) > 0:
                raise ValueError("Frame order or timing mismatch")
            times.append(float(sample["wallMs"]))
            stamp = int(sample["frameStamp"])
            if stamp and stamp not in seen and float(sample["gpuMs"]) > 0:
                usable.append(float(sample["gpuMs"]))
            seen.add(stamp)
            if float(sample["rssMiB"]) > 0:
                rss.append(float(sample["rssMiB"]))
        if not math.isclose(sum(times[-count:]),float(w["elapsedMs"]),abs_tol=.05):
            raise ValueError("Wall time mismatch")
        loads.extend(float(s["devicePct"]) for s in gpu if s["devicePct"] and
                     int(w["startUnixMs"]) <= int(s["unixMs"]) < int(w["endUnixMs"]))
    duration = sum(float(w["elapsedMs"]) for w in windows)
    cpu = [float(w["processCpuMs"]) for w in windows]
    def average(items):
        return statistics.fmean(items) if items else None
    expected = dict(frames=len(times), fps=1000*len(times)/duration,
                    p95=sorted(times)[math.ceil(.95*len(times))-1],
                    cpuPct=100*sum(cpu)/duration if min(cpu)>0 else None,
                    gpuPct=average(loads), gpuMs=average(usable), rss=average(rss),
                    gpuSamples=len(loads), gpuFrames=len(usable))
    for label, value in expected.items():
        actual = measurements[label]
        if actual is None and value is None:
            continue
        if actual is None or value is None or not math.isclose(actual,value,abs_tol=.00051):
            raise ValueError(f"Recomputed {label} does not match the report")
    return dict(gpuTotal=math.fsum(usable), loadTotal=math.fsum(loads),
                rssTotal=math.fsum(rss), rssSamples=len(rss))


def audit(project, report):
    data = json.loads((report/"data.json").read_text(encoding="utf-8"))
    seen, missing, changed = set(), [], []
    with zipfile.ZipFile(report/"evidence.zip") as archive:
        inputs = json.loads(archive.read("inputs.json"))
        if len(inputs) != data["inputs"] or digest(json.dumps(inputs,sort_keys=True).encode()) != data["inputHash"]:
            raise ValueError("Input manifest mismatch")
        changed = compare_inputs(project, inputs, data["sources"])
        hardware = None
        for case in data["records"]:
            key = case["id"]
            if not re.fullmatch("[A-Za-z][A-Za-z0-9_-]*",key) or key in seen or (case["ref"] and case["ref"] not in seen):
                raise ValueError(f"Invalid pair {key}")
            state = json.loads(archive.read(f"{key}/state.json"))
            crossing = [json.loads(archive.read(f"{key}/{name}.json"))["ssr"] for name in ("inside","outside")]
            if crossing != case["crossing"]:
                raise ValueError(f"{key} Volume crossing mismatch")
            if state != case["state"]:
                raise ValueError(f"{key} observed state mismatch")
            machine = tuple(state[name] for name in ("engine","api","device","screen","cores","msaa"))
            if hardware and machine != hardware:
                raise ValueError(f"{key} target changed")
            hardware = machine
            for ext in ("mp4","jpg"):
                source = report/"media"/(key+"."+ext)
                if source.stat().st_size < 1 or digest(source.read_bytes()) != data["media"][source.name]:
                    raise ValueError(f"{key} capture mismatch")
            try:
                verify_rounds(case["metrics"], *(rows(archive,key,n) for n in ("windows","frames","gpu")),
                              data["frames"],data["rounds"])
            except ValueError as exc:
                raise ValueError(f"{key} {exc}") from exc
            for metric in ("cpuPct","gpuPct","gpuMs","rss"):
                if case["metrics"][metric] is None:
                    missing.append(key+"."+metric)
            seen.add(key)
    if len(seen) < 2:
        raise ValueError("Expected a comparison")
    return dict(status="stale" if changed else "incomplete" if missing else "matched",
                cases=len(seen), samples=len(seen)*data["frames"]*data["rounds"],
                changed=changed, missing=missing, inputs=data["inputHash"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project",type=Path)
    parser.add_argument("report",type=Path)
    args = parser.parse_args()
    try:
        result = audit(args.project,args.report)
    except (OSError, KeyError, ValueError, TypeError, zipfile.BadZipFile) as exc:
        parser.error(str(exc))
    print(json.dumps(result,indent=2))
    return 0 if result["status"] == "matched" else 1


if __name__ == "__main__":
    raise SystemExit(main())
