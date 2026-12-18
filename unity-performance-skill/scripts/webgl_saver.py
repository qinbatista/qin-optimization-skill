"""Resolve WebGL artwork imports and check one cold, default browser navigation."""

import argparse
import copy
import json
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

from game_saver import BLOCKS, DEFAULT


def prepare(plan, inventory):
    """Build an isolated release plan from an independent texture ID -> surface map."""
    result = copy.deepcopy(plan)
    if result["target"] != "WebGL" or not inventory:
        raise ValueError("Expected a WebGL plan and a nonempty artwork inventory")
    tiers = {t["id"]: t for t in result["tiers"]}
    if len(tiers) != len(result["tiers"]) or DEFAULT not in tiers:
        raise ValueError("Use unique tiers including lite")
    if any(not key or surface not in BLOCKS for key, surface in inventory.items()):
        raise ValueError("Classify every artwork texture as detail, frame, background or compact")
    result.update(defaultTier=DEFAULT, quality=100)
    tiers[DEFAULT]["imports"] = [
        {"name": name, "block": BLOCKS[surface]} for name, surface in sorted(inventory.items())
    ]
    return result


def verify(release, inventory):
    """Check actual decoded Texture2D records and observed encoded response sizes."""
    tiers = {v["id"]: v for v in release["versions"]}
    if release["defaultTier"] != DEFAULT or DEFAULT not in tiers or len(tiers) != len(release["versions"]):
        raise ValueError("The default must select exactly one lite tier")
    chosen = tiers[DEFAULT]
    base = release["versions"][0]
    if not inventory or any(set(v["images"]) != set(inventory) for v in tiers.values()):
        raise ValueError("The packaged artwork differs from the inventory")
    for key, surface in inventory.items():
        image = chosen["images"][key]
        block = BLOCKS.get(surface)
        if not block or image["format"] != f"ASTC_{block}x{block}" or image["bytes"] <= 0:
            raise ValueError(f"Unexpected data saver payload for {key}")
        if any(image[k] <= 0 or image[k] != base["images"][key][k] for k in ("width", "height")):
            raise ValueError(f"Changed import size for {key}")
    net = chosen["network"]
    if (net["selected"] != DEFAULT or net["noticeBeforeLoad"] is not True or
            "quality" in parse_qs(urlsplit(net["url"]).query, keep_blank_values=True)):
        raise ValueError("Test the visible notice on a default navigation without a quality override")
    files = net["assets"]
    expected = {Path(path).name for path in chosen["urls"].values()}
    if (len(files) != len(expected) or {row[0] for row in files} != expected
            or sum(row[0].endswith((".data.gz", ".data.br")) for row in files) != 1
            or any(row[1] <= 0 for row in files) or net["html"] <= 0):
        raise ValueError("Cold trace must contain only the selected payload and its dependencies")
    cold = net["html"] + sum(row[1] for row in files)
    if cold != chosen["cold"] or cold != min(v["cold"] for v in tiers.values()):
        raise ValueError("The default is not the smallest measured cold delivery")
    return {"defaultTier": DEFAULT, "textureCount": len(inventory),
            "textureBytes": sum(v["bytes"] for v in chosen["images"].values()),
            "coldBytes": cold, "tiersCompared": len(tiers), "noticeBeforeLoad": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "verify"))
    parser.add_argument("manifest", type=Path)
    parser.add_argument("inventory", type=Path)
    args = parser.parse_args()
    action = prepare if args.action == "prepare" else verify
    result = action(json.loads(args.manifest.read_text()), json.loads(args.inventory.read_text()))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
