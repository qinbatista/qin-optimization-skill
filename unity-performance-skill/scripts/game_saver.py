"""Plan a size-first Unity player release and select the smallest verified complete delivery."""

import argparse
import json
from pathlib import Path, PurePosixPath
import sys

DEFAULT = "lite"
BLOCKS = {"detail": 6, "frame": 8, "background": 10, "compact": 12}
DESKTOP = {"StandaloneOSX", "StandaloneWindows", "StandaloneWindows64", "StandaloneLinux64"}
MOBILE = {"iOS": "iPhone", "Android": "Android", "tvOS": "tvOS", "VisionOS": "VisionOS"}


def plan(target, inventory, *, astc=None):
    """Use Unity BuildTarget names. Preserve special-purpose imports as explicit exceptions."""
    if not target or not isinstance(inventory, dict):
        raise ValueError("Expected a Unity target and a path-keyed inventory")
    platform = "Standalone" if target in DESKTOP else MOBILE.get(target, target)
    if astc is None:
        astc = target in {"iOS", "tvOS", "VisionOS"}
    imports = []
    for path, spec in sorted(inventory.items()):
        if not path.startswith("Assets/") or ".." in PurePosixPath(path).parts or "\\" in path:
            raise ValueError(f"Invalid artwork path {path}")
        surface = spec["surface"]
        if surface not in BLOCKS and not spec.get("preserve"):
            raise ValueError(f"Classify the shipping texture {path}")
        quality = 100
        alpha = spec.get("alpha", True)
        if spec.get("preserve"):
            fmt = "Preserve"
        elif astc:
            block = BLOCKS[surface]
            fmt = f"ASTC_{block}x{block}"
        elif target in DESKTOP:
            fmt = "DXT5Crunched" if alpha else "DXT1Crunched"
            quality = {"detail": 65, "frame": 50, "background": 35, "compact": 25}[surface]
        elif target == "Android":
            fmt = "ETC2_RGBA8Crunched" if alpha else "ETC_RGB4Crunched"
            quality = {"detail": 65, "frame": 50, "background": 35, "compact": 25}[surface]
        else:
            fmt = "Automatic"
        imports.append(dict(path=path, format=fmt, quality=quality, reason=spec.get("preserve", "")))
    return dict(target=target, platform=platform, defaultTier=DEFAULT, imports=imports)


def smallest(candidates, required):
    """Rank measured releases for the same target and content, including deferred bytes."""
    if not candidates or len({c["target"] for c in candidates}) != 1:
        raise ValueError("Compare one target at a time")
    valid = []
    for c in candidates:
        if c["passed"] is not True or set(c["assets"]) != set(required) or len(c["assets"]) != len(required):
            continue
        if type(c["packageBytes"]) is not int or c["packageBytes"] <= 0:
            raise ValueError("Measure the actual delivered package")
        if type(c["remoteBytes"]) is not int or c["remoteBytes"] < 0:
            raise ValueError("Measure remote content, using zero only for local delivery")
        valid.append(c)
    if not valid:
        raise ValueError("No verified candidate covers the complete inventory")
    return min(valid, key=lambda c: (c["packageBytes"] + c["remoteBytes"], c["packageBytes"]))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("target")
    cli.add_argument("inventory", type=Path)
    cli.add_argument("--astc", action=argparse.BooleanOptionalAction, default=None)
    args = cli.parse_args()
    release = plan(args.target, json.loads(args.inventory.read_text()), astc=args.astc)
    print(f"Data Saver enabled for {args.target} before packaging. "
          f"Review fine detail on {len(release['imports'])} textures.", file=sys.stderr, flush=True)
    print(json.dumps(release, indent=2))


if __name__ == "__main__":
    main()
