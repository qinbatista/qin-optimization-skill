"""Compare selected gzip payloads and registered WebGL frame regions. Never edit game assets."""

import argparse
import json
import math
from pathlib import Path

from webgl_size import PARTS, payload_digest


def read_tier(root, tier):
    files = {}
    for key in PARTS:
        path = root / tier["files"][key]
        if not path.name.endswith("." + key):
            raise ValueError(f"Expected .{key} for {tier['id']}")
        files[key] = {"bytes": path.stat().st_size, "decodedSha256": payload_digest(path)}
    return files


def region_metrics(reference, candidate, box):
    import numpy as np

    x, y, w, h = box
    if not all(type(n) is int for n in box) or x < 0 or y < 0 or min(w, h) < 2:
        raise ValueError(f"Invalid frame region {box}")
    if x + w > reference.width or y + h > reference.height:
        raise ValueError(f"Region outside frame {box}")
    bounds = x, y, x + w, y + h

    def signals(frame):
        rgb = np.asarray(frame.crop(bounds), dtype=np.float32)
        energy = sum(float(np.mean(np.diff(rgb, axis=k) ** 2)) for k in (0, 1))
        return rgb, energy

    a, ea = signals(reference)
    b, eb = signals(candidate)
    delta = a - b
    mse = float(np.mean(delta ** 2))
    return dict(mae=float(np.mean(np.abs(delta))), edgeRatio=(eb + 1) / (ea + 1),
                psnrDb=10 * math.log10(255 ** 2 / mse) if mse else None, identical=mse == 0)


def compare(root, plan):
    from PIL import Image

    tiers = plan["tiers"]
    if len(tiers) < 2 or len({t["id"] for t in tiers}) != len(tiers):
        raise ValueError("Choose one reference and at least one distinct candidate")
    reference = tiers[0]
    if not reference["frames"] or not plan["regions"]:
        raise ValueError("Provide matched captures and areas to inspect")
    packages = [read_tier(root, tier) for tier in tiers]
    results = []
    for tier, files in zip(tiers, packages):
        if set(tier["frames"]) != set(reference["frames"]):
            raise ValueError("Missing matched moment")
        if any(files[k]["decodedSha256"] != packages[0][k]["decodedSha256"] for k in PARTS[1:]):
            raise ValueError("Wasm or framework differs. Separate the code change from texture trials.")
        core = sum(item["bytes"] for item in files.values())
        frames = {}
        for moment, path in tier["frames"].items():
            with Image.open(root / reference["frames"][moment]) as old, Image.open(root / path) as new:
                if old.size != new.size or old.format != "PNG" or new.format != "PNG":
                    raise ValueError("Use PNGs at the same native resolution")
                a, b = old.convert("RGB"), new.convert("RGB")
                frames[moment] = {name: region_metrics(a, b, box) for name, box in plan["regions"].items()}
        results.append(dict(id=tier["id"], files=files, coreBytes=core, frames=frames,
                            deltaBytes=core - (results[0]["coreBytes"] if results else core)))
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    args = parser.parse_args()
    print(json.dumps(compare(args.plan.parent, json.loads(args.plan.read_text(encoding="utf-8"))),
                     ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
