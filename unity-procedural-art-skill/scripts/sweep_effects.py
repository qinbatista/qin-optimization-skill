"""Join saved images, frame players and particle hosts in one read-only review."""

import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path

from PIL import Image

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


def shared_spine_regions(project, names):
    """Compare unrotated RGBA regions inside authored single-page Spine exports."""
    groups = defaultdict(list)
    for name in sorted(names):
        if not name.startswith("Assets/") or not name.lower().endswith(".png"):
            continue
        file = project / name
        page = file.with_suffix(".atlas.txt")
        # A preserved authoring descriptor can be parked outside Spine's automatic import route.
        source_only = file.with_suffix(".atlas-source.txt")
        if not page.exists():
            page = source_only
        if not page.is_file() or page.resolve() != page or file.resolve() != file:
            continue
        try:
            if page.stat().st_size > 4_000_000:
                continue
            text = page.read_text("utf-8-sig").strip()
            lines = [line.strip() for line in text.splitlines()]
            if not lines or lines[0] != file.name or "" in lines:
                continue
            with Image.open(file) as opened, file.open("rb") as data:
                if (opened.format != "PNG" or opened.mode not in ("RGB", "RGBA") or opened.n_frames != 1
                        or opened.width * opened.height > 16_000_000 or data.read(25)[24:25] != b"\x08"):
                    continue
                image = opened.convert("RGBA")
        except (ValueError, OSError, SyntaxError, Image.DecompressionBombError):
            continue
        if len(lines) < 3 or lines[1].replace(" ", "") != f"size:{image.width},{image.height}":
            continue
        header, regions, current = [], [], None
        for line in lines[1:]:
            if ":" not in line:
                current = {}
                regions.append((line, current))
            elif current is None:
                header.append(line.replace(" ", ""))
            else:
                key, value = line.split(":", 1)
                current[key.strip()] = value.strip()
        # Bound work on invalid, overlapping and repeated regions in hand-edited exports.
        remaining = image.width * image.height * 2
        contract = tuple(item for item in header if not item.startswith("size:"))
        for region, fields in regions:
            if fields.get("rotate", "false") not in ("false", "0") or "bounds" not in fields:
                continue
            try:
                x, y, w, h = map(int, fields["bounds"].split(","))
            except ValueError:
                continue
            if x < 0 or y < 0 or min(w, h) < 1 or x + w > image.width or y + h > image.height:
                continue
            remaining -= w * h
            if remaining < 0:
                break
            pixels = image.crop((x, y, x + w, y + h)).tobytes()
            groups[w, h, contract, hashlib.sha256(pixels).hexdigest()].append(
                dict(path=name, region=region, bounds=[x, y, w, h], offsets=fields.get("offsets"),
                     descriptor=page.relative_to(project).as_posix(), authoringOnly=page == source_only))
    matches = defaultdict(list)
    for (_, _, _, sha), entries in groups.items():
        paths = {item["path"] for item in entries}
        if len(paths) > 1:
            for path in paths:
                matches[path].append(dict(sha256=sha, entries=entries))
    return matches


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
    regions = shared_spine_regions(project, images)
    for path, row in rows.items():
        row["sharedSpineRegions"] = regions.get(path, [])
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
