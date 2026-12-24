"""Compare matched player samples. Only an explicit review can approve visual and input parity."""
import argparse
import json
import math
import re
from pathlib import Path
from statistics import median

from PIL import Image, ImageChops, ImageStat


def positive(number):
    if type(number) not in (int, float) or not math.isfinite(number) or number <= 0:
        raise ValueError("Missing or invalid player measurement")
    return number


def summarize(paths):
    if len({path.resolve() for path in paths}) != len(paths):
        raise ValueError("Duplicate round")
    records = [json.loads((folder / "sample.json").read_text()) for folder in paths]
    if len(records) < 3:
        raise ValueError("Missing alternating rounds")
    identity = {(r["sha256"], positive(r["download"]), positive(r["unpacked"])) for r in records}
    if len(identity) != 1:
        raise ValueError("Mixed builds")
    digest, download, unpacked = identity.pop()
    if not re.fullmatch("[a-f0-9]{64}", digest):
        raise ValueError("Invalid digest")
    states = {}
    for i, sample in enumerate(records):
        rows = {row["key"]: row for row in sample["results"]}
        if not rows or len(rows) != len(sample["results"]) or (i and rows.keys() != states.keys()):
            raise ValueError("Missing or duplicate screen")
        for key, row in rows.items():
            if not key.isidentifier() or row["unknown"]:
                raise ValueError("Unresolved screen or texture format")
            if "histogram" in row:
                counts = {int(k): positive(v) for k, v in row["histogram"].items()}
                if sum(counts.values()) < 5 or row["draws"] not in counts or min(counts) < 1:
                    raise ValueError("Invalid draw window")
            size = (positive(row["width"]), positive(row["height"]))
            with Image.open(paths[i] / (key + ".png")) as frame:
                frame.load()
                if frame.size != size:
                    raise ValueError("Invalid capture")
            item = states.setdefault(key, {"size": size, "draws": [], "textures": [], "textureBytes": [], "heap": [], "fps": []})
            if size != item["size"]:
                raise ValueError("Changed layout")
            for metric in ("draws", "textures", "textureBytes", "heap"):
                item[metric].append(positive(row[metric]))
            if "fps" in row:
                fps = positive(row["fps"])
                if positive(row["samples"]) < 5 or not math.isclose(positive(row["frameMs"]), 1000 / fps, rel_tol=.001):
                    raise ValueError("Invalid timing window")
                item["fps"].append(fps)
    if not any(state["fps"] for state in states.values()):
        raise ValueError("Missing timed state")
    for state in states.values():
        state["peakTextureBytes"] = max(state["textureBytes"])
        for metric in ("draws", "textures", "textureBytes", "heap"):
            value = median(state[metric])
            state[metric] = int(value) if value == int(value) else value
        fps = state.pop("fps")
        if fps:
            if len(fps) != len(records) or min(fps) <= 1:
                raise ValueError("Incomplete or throttled FPS sample")
            state.update(fps=median(fps), frameMs=median(1000 / x for x in fps), spread=max(fps)-min(fps))
    return dict(sha256=digest, download=download, unpacked=unpacked, states=states)


def compare(current, candidate, *, visual=False, clicks=False, layouts=False):
    if len(current) != len(candidate):
        raise ValueError("Unmatched rounds")
    left, right = summarize(current), summarize(candidate)
    if left["sha256"] == right["sha256"]:
        raise ValueError("Same player in both roles")
    if left["states"].keys() != right["states"].keys():
        raise ValueError("Unmatched screens")
    regressions = []
    if right["download"] > left["download"]:
        regressions.append("download")
    reduced = False
    differences = {}
    for key, a in left["states"].items():
        b = right["states"][key]
        if a["size"] != b["size"] or ("fps" in a) != ("fps" in b):
            raise ValueError("Unmatched resolution or timing")
        reduced |= b["draws"] < a["draws"]
        for metric in ("draws", "textureBytes", "peakTextureBytes"):
            if b[metric] > a[metric]:
                regressions.append(f"{key}.{metric}")
        if "fps" in a:
            gap = abs(a["fps"] - b["fps"])
            b["timing"] = "看不出差别" if gap <= max(a["spread"], b["spread"]) else "inspect alternating samples"
        errors = []
        for u, v in zip(current, candidate):
            with Image.open(u / (key + ".png")) as before, Image.open(v / (key + ".png")) as after:
                diff = ImageChops.difference(before.convert("RGB"), after.convert("RGB"))
                errors.append(sum(ImageStat.Stat(diff).mean) / 3)
        differences[key] = {"medianRGB": median(errors), "worstMeanRGB": max(errors)}
    if not reduced:
        regressions.append("no draw reduction")
    pending = [k for k, ok in (("visual", visual), ("clicks", clicks), ("layouts", layouts)) if ok is not True]
    verdict = "revert" if regressions else "review" if pending else "keep"
    return dict(current=left, candidate=right, differences=differences,
                regressions=regressions, pending=pending, verdict=verdict)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for role in ("current", "candidate"):
        parser.add_argument("--" + role, type=Path, nargs="+", required=True)
    for review in ("visual", "clicks", "layouts"):
        parser.add_argument("--" + review, action="store_true", help=f"Confirm {review} passed in all matched states")
    result = compare(**vars(parser.parse_args()))
    print(json.dumps(result, indent=2, ensure_ascii=False))
    raise SystemExit(0 if result["verdict"] == "keep" else 1)
