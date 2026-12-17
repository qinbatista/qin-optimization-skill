"""Join saved images, frame players and particle hosts in one read-only review."""

import argparse
from collections import defaultdict
import json
from pathlib import Path

from review_frames import review as review_frames
from trace_effect import IMAGE_INPUTS, trace
from audit_assets import IMAGES, sources, unique
from player_assets import source_fingerprint
from review_usage import review as review_images
import webgl_delivery


def delivery(project, stamp, audit):
    report = json.loads(audit.read_text("utf-8"))
    if (report["project"] != str(project) or report["sourceInputsFingerprint"] != stamp
            or report["playerStatus"] != "current" or report["target"] != "WebGL"):
        raise ValueError("Require the current WebGL review for this project.")
    player = report["player"]
    web = player["webgl"]
    inventory = dict(assets=report["rows"], profile=web["profile"], target=report["target"],
                     sourceInputsFingerprint=stamp)
    core = webgl_delivery.validate(web, inventory)
    totals = {side: sum(f["bytes"] for f in web["files"] if f["location"] == side)
              for side in ("site", "remote")}
    if (player["target"] != "WebGL" or player["deliveryBytes"] != sum(totals.values())
            or player["coreBytes"] != core or "byLocation" not in web):
        raise ValueError("Incomplete or inconsistent WebGL delivery records.")
    return (dict(profile=web["profile"], fileBytes=totals, totalBytes=sum(totals.values())),
            web["byLocation"], unique(report["rows"]))


def atlas_hints(project, owners):
    """Check page headers for paired Spine exports. Runtime atlas overrides still need inspection."""
    hints = defaultdict(list)
    for path, records in owners.items():
        if not any(record["kind"] == "spine" for record in records):
            continue
        atlas = Path(path).with_suffix(".atlas.txt")
        source = project / atlas
        if not source.is_file() or not source.resolve().is_relative_to(project / "Assets"):
            continue
        header = True
        for line in source.read_text("utf-8-sig", errors="replace").splitlines():
            name = line.strip()
            if header and name and Path(name).suffix.lower() in IMAGE_INPUTS:
                hints[(atlas.parent / name).as_posix()].append(path)
            header = not name
    return hints


def sweep(project, audit=None):
    project = project.resolve(strict=True)
    stamp = source_fingerprint(project, direct=True)
    build, sides, inventory = delivery(project, stamp, audit) if audit else (None, {}, {})
    frames = review_frames(project)
    effects = trace(project, None)
    hosts = defaultdict(list)
    for owner, record in effects["owners"].items():
        for image in record["images"]:
            hosts[image].append(owner)
    # Include unattached sources, embedded package images and build-only records.
    images = {p for p in sources(project) if p.startswith(("Assets/", "Packages/"))
              and Path(p).suffix.lower() in IMAGE_INPUTS}
    if any(p.startswith("Assets/") and Path(p).suffix.lower() in IMAGES for p in images):
        usage = review_images(argparse.Namespace(project=project, target="WebGL" if build else None,
                                                path=None, probe=None, inventory=None, bounds=None, routes=None))
    else:
        usage = dict(sourceInputsFingerprint=stamp, rows=[], owners={}, coverageGaps=["No supported images."])
    rows = unique(usage["rows"])
    images.update(p for p, item in inventory.items() if item.get("image") or Path(p).suffix.lower() in IMAGE_INPUTS)
    for path in images.union(hosts):
        rows.setdefault(path, dict(path=path, manual=True))
    hints = atlas_hints(project, frames["owners"])
    for path, row in rows.items():
        row["spinePageHints"] = sorted(set(hints.get(path, [])))
        row["effectHosts"] = sorted(hosts.get(path, []))
        row["frameHosts"] = sorted(set(row["effectHosts"] + row.get("incoming", [])) & frames["owners"].keys())
        row["packedByLocation"] = {key: sizes[path] for key, sizes in sides.items() if path in sizes}
        row["packedBytes"] = sum(row["packedByLocation"].values()) if row["packedByLocation"] else None
        row["packedBy"] = inventory.get(path, {}).get("packedBy", [])
    if (any(scan["sourceInputsFingerprint"] != stamp for scan in (frames, effects, usage))
            or source_fingerprint(project, direct=True) != stamp):
        raise ValueError("Saved inputs changed. Repeat all scans on one revision.")
    usage["rows"] = sorted(rows.values(), key=lambda r: (r["packedBytes"] is None, -(r["packedBytes"] or 0), r["path"]))
    return dict(schema="qin-effect-sweep/1", sourceInputsFingerprint=stamp, delivery=build,
                images=usage, frames=frames, effects=effects,
                scope="Saved hosts can share a page or include multiple emitters. Verify each draw. "
                      "Only delivery.fileBytes measures downloads. Missing packed records remain unknown.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--audit", type=Path, help="Optional matching WebGL review/audit.json")
    args = parser.parse_args()
    try:
        print(json.dumps(sweep(args.project, args.audit), ensure_ascii=False, indent=2))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError) as error:
        parser.exit(2, f"Effect sweep stopped: {error}\n")


if __name__ == "__main__":
    main()
