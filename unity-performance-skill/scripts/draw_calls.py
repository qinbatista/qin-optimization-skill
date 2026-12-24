"""Check one disposable Unity URP replay. Keep the results in the same private review."""
import argparse
import hashlib
import json
from pathlib import Path
import re
from statistics import median

import numpy as np
from PIL import Image

COUNTERS = ("draws", "passes", "triangles", "casters")
LOCKED = ("camera", "pipeline", "graphics", "unity", "device", "color", "scale", "msaa",
          "renderers", "materials", "view", "projection")
ACTIONS = ("combined", "stopped", "lights")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def flag_capture(pixels, reasons):
    if not np.any(pixels):
        reasons.add("black")
    # An intentional magenta surface also needs a human check. Never infer the shader from color alone.
    magenta = (pixels[:, :, 0] > 240) & (pixels[:, :, 1] < 16) & (pixels[:, :, 2] > 240)
    if magenta.mean() >= .01:
        reasons.add("check-magenta")


def read_role(folder, plan, job, index, role):
    key = f"{role}-{index}"
    row = json.loads((folder / f"{key}.json").read_text(encoding="utf-8"))
    require(row["role"] == role and row["yaw"] == job["yaw"][index] and row["image"] == key + ".png",
            f"{folder.name}/{key} does not match the plan")
    for field in LOCKED:
        require(field in row and row[field] not in (None, "", {}), f"missing {field}")
    for field in COUNTERS:
        values = row[field]
        require(len(values) == plan["frames"] and all(type(v) is int and v >= 0 for v in values),
                f"invalid {field} samples")
        row[field] = dict(median=median(values), low=min(values), high=max(values))
    require(row["draws"]["low"] > 0, "no rendered frame")
    expected = (bool(job["batchPaths"]), bool(job["stopCasting"]), job.get("pointShadowsOff", False))
    for action, enabled in zip(ACTIONS, expected):
        require((row[action] > 0) == (enabled and role == "candidate"), f"unexpected {action}")
    if role == "candidate":
        require(row["stopped"] == len(job["stopCasting"]), "wrong caster count")
        if job.get("bloom"):
            require(row["bloomSteps"] == job["bloom"], "Bloom override did not take effect")
    path = folder / row["image"]
    with Image.open(path) as image:
        require(image.size == (plan["width"], plan["height"]) and image.mode == "RGB", "invalid capture")
        pixels = np.asarray(image, dtype=np.int16)
    row["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    return row, pixels


def compare_job(root, plan, job):
    folder = root / job["id"]
    scan = job.get("scan", False)
    skip = folder / "skip.txt"
    if skip.exists():
        require(scan and not any(folder.glob("*.json")), "missing paired baseline")
        return dict(id=job["id"], result="excluded", reason=skip.read_text().strip(), views=[])
    angles = job["yaw"]
    require(len(set(angles)) == len(angles) and angles and (scan or (0 in angles and len(angles) >= 2)),
            "need distinct original and turned views for comparisons")
    roles = ("current",) if scan else ("current", "candidate")
    stems = {f"{role}-{i}" for i in range(len(angles)) for role in roles}
    for suffix in (".json", ".png"):
        require({f.stem for f in folder.glob("*" + suffix)} == stems, f"incomplete or stale {folder.name}")
    views = []
    reasons = set()
    for i, yaw in enumerate(angles):
        current, left = read_role(folder, plan, job, i, "current")
        view = dict(yaw=yaw, current=current)
        views.append(view)
        flag_capture(left, reasons)
        if scan:
            continue
        candidate, right = read_role(folder, plan, job, i, "candidate")
        for field in LOCKED:
            require(current[field] == candidate[field], f"{job['id']} {yaw} mismatched {field}")
        if not job.get("bloom"):
            require(current["bloomSteps"] == candidate["bloomSteps"], "unplanned Bloom change")
        flag_capture(right, reasons)
        delta = np.abs(left - right)
        changed = int(np.count_nonzero(delta.any(axis=2)))
        saved = current["draws"]["median"] - candidate["draws"]["median"]
        view.update(candidate=candidate, saved=saved, fraction=saved / current["draws"]["median"],
                    pixels=changed, maxChannel=int(delta.max()), meanAbsolute=float(delta.mean()))
        if changed:
            reasons.add("pixels")
        if saved <= 0:
            reasons.add("no-reduction")
        elif candidate["draws"]["high"] >= current["draws"]["low"]:
            reasons.add("overlap")
        if candidate["triangles"]["median"] > current["triangles"]["median"]:
            reasons.add("more-triangles")
        if candidate["passes"]["median"] > current["passes"]["median"]:
            reasons.add("more-passes")
    result = ("excluded" if scan else "review") if reasons else ("baseline" if scan else "lower-draws")
    return dict(id=job["id"], result=result, reason=",".join(sorted(reasons)), views=views)


def compare(root):
    plan = json.loads((root / "plan.json").read_text(encoding="utf-8"))
    require(plan["id"] == root.name and plan["frames"] >= 3 and plan["warm"] >= 2, "invalid run")
    ids = [job["id"] for job in plan["jobs"]]
    require(ids and len(set(ids)) == len(ids) and all(re.fullmatch(r"[A-Za-z0-9_-]+", key) for key in ids),
            "invalid job IDs")
    require(all(job["revision"] and (job.get("fixture") or (job["scene"] and job["pipeline"]))
                for job in plan["jobs"]), "missing provenance")
    return dict(plan=plan, results=[compare_job(root, plan, job) for job in plan["jobs"]])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("review", type=Path, help="Path to review/<plan-id>")
    root = parser.parse_args().review.resolve()
    report = compare(root)
    output = root / "comparison.json"
    output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    for case in report["results"]:
        print(case["id"], case["result"], case["reason"],
              [(v["current"]["draws"]["median"], v.get("saved")) for v in case["views"]])


if __name__ == "__main__":
    main()
