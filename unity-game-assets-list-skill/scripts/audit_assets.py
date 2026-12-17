"""Review Unity source bytes, actual use, and game-specific reachability. Default to read-only."""

import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

from PIL import Image, ImageChops

import asset_routes
import player_assets
import scene_assets

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "unity-code-skill/scripts"))
from hidden_process import hidden_process_options

IMAGES = set(".png .jpg .jpeg .tga .webp .tiff .tif .bmp .psd .gif .dds".split())
LEAVES = set(".png .jpg .jpeg .tga .webp .wav .ogg .mp3 .aiff".split())
PROTECTED = set("editor resources streamingassets plugins gizmos tests test samples development diagnostics".split())


def read(path):
    return json.loads(path.read_bytes()) if path else None


def exact_path(path):
    if (not path.startswith(("Assets/", "Packages/")) or "\\" in path or ":" in path
            or any(part in ("", ".", "..") for part in path.split("/"))):
        raise ValueError(f"Use an exact Unity asset path: {path}")
    return path


def unique(rows):
    result = {}
    for row in rows:
        path = exact_path(row["path"])
        if path in result:
            raise ValueError(f"Duplicate input: {path}")
        result[path] = row
    return result


def sources(project):
    for base in player_assets.INPUT_DIRS:
        for folder, dirs, files in os.walk(project / base):
            dirs[:] = [name for name in dirs if name != ".git"]
            for file in files:
                yield (Path(folder) / file).relative_to(project).as_posix()


def physical(project, name):
    path = project / exact_path(name)
    if name.startswith("Packages/") and not path.is_file():
        _, package, child = name.split("/", 2)
        root = project / "Library/PackageCache"
        if root.is_dir():
            files = [p / child for p in root.iterdir() if p.name.startswith(package + "@") and (p / child).is_file()]
            if len(files) == 1 and files[0].resolve() == files[0]:
                return files[0]
    return path


def image_info(file, flags, edge, quick):
    try:
        with Image.open(file) as im:
            w, h = im.size
            result = dict(width=w, height=h, mode=im.mode)
            if max(w, h) >= edge:
                flags.append("long-edge")
            if quick:
                return result
            im.load()
            if "A" in im.getbands() or "transparency" in im.info:
                rgba = im.convert("RGBA")
                alpha = rgba.getchannel(3)
                transparent = alpha.histogram()[0]
                result.update(transparentPixels=transparent, transparentPercent=round(100 * transparent / (w * h), 4),
                              alphaBounds=alpha.getbbox(),
                              alpha16Bounds=alpha.point([0] * 16 + [255] * 240).getbbox())
                if transparent:
                    r, g, b = (rgba.getchannel(k) for k in "RGB")
                    rgb = ImageChops.lighter(ImageChops.lighter(r, g), b)
                    invisible = ImageChops.multiply(rgb, alpha.point([255] + [0] * 255))
                    hidden = w * h - invisible.histogram()[0]
                    result["hiddenColorPixels"] = hidden
                    if transparent > w * h * .75:
                        flags.append("mostly-transparent")
                    if hidden > w * h * .25:
                        flags.append("hidden-rgb")
            if im.format == "PNG":
                # A high IDAT share locates bytes in the encoded pixels, including hidden RGB.
                total = 0
                with file.open("rb") as stream:
                    stream.seek(8)
                    while chunk := stream.read(8):
                        n = int.from_bytes(chunk[:4], "big")
                        if chunk[4:] == b"IDAT":
                            total += n
                        stream.seek(n + 4, 1)
                        if chunk[4:] == b"IEND":
                            break
                result["imageDataBytes"] = total
                if file.stat().st_size - total > 100000:
                    flags.append("large-png-overhead")
            return result
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as error:
        flags.append("decode-error")
        return dict(error=str(error))


def receipts(args, project, snapshot):
    inventory, probe = read(args.inventory), read(args.probe)
    if inventory is not None:
        if (inventory["schema"] != "unity-player-assets/1" or inventory["issues"] != []
                or inventory.get("sourceChangedDuringCapture") is not False or inventory["sizeBasis"] != "source-file"
                or inventory.get("sourceInputsFingerprint") != snapshot or not inventory["target"]
                or not inventory["assets"]):
            raise ValueError("Require a complete current Player inventory for this saved project.")
        for row in inventory["assets"]:
            if not row["includedBy"] or type(row["bytes"]) is not int or row["bytes"] < 0:
                raise ValueError(f"Invalid Player input {row['path']}")
    if probe is not None:
        if (probe["schema"] != "unity-asset-probe/1" or probe["project"] != str(project)
                or probe["sourceInputsFingerprint"] != snapshot
                or (inventory and (probe["target"], probe["version"]) != (inventory["target"], inventory["editorVersion"]))):
            raise ValueError("Probe and inventory must match this project, revision, target and Editor.")
    return inventory, probe


def dimensions(row, expected):
    flags, info, unity = row["flags"], row["image"], row["unity"]
    w, h = info.get("width"), info.get("height")
    if expected.get("sourcePixels") and [w, h] != expected["sourcePixels"]:
        flags.append("wrong-source-size")
    if expected.get("sha256") and row["sha256"] != expected["sha256"]:
        flags.append("different-source-bytes")
    if unity.get("width") and w and [w, h] != [unity["width"], unity["height"]]:
        flags.append("import-resized")
    if "ppu" in expected:
        if not unity.get("effectivePPU"):
            flags.append("check-ppu")
        elif abs(unity["effectivePPU"] - expected["ppu"]) > .001:
            flags.append("wrong-ppu")
    if w and unity.get("effectivePPU"):
        row["importedCanvasUnits"] = [round(unity[k] / unity["effectivePPU"], 6) for k in ("width", "height")]
    observed = [[o["width"], o["height"]] for o in unity.get("observations", []) if o["width"] and o["height"]]
    if observed:
        row["observedMaxPixels"] = [max(axis) for axis in zip(*observed)]
    # Retain this as a prompt for review even when user-supplied bounds are available.
    maximum = expected.get("maxDisplayPixels", row.get("observedMaxPixels"))
    if maximum and w and unity.get("sprites", 0) <= 1:
        if len(maximum) != 2 or min(maximum) <= 0:
            raise ValueError(f"Invalid display bounds for {row['path']}")
        ratios = [a / b for a, b in zip((w, h), maximum)]
        row["sourceToDisplay"] = [round(r, 3) for r in ratios]
        if min(ratios) >= 2:
            flags.append("check-oversampling")
        if max(ratios) < 1:
            flags.append("check-upscaling")


def decision(row, proof, shipping, dependencies):
    path, unity, reach = row["path"], row["unity"], row["routes"]
    if set(reach).intersection(asset_routes.LIVE):
        return "keep", "Reachable game ID or dependency."
    if unity.get("observations"):
        return "keep", "Observed scene binding. Inspect the draw path before resizing."
    if path.startswith("Packages/") or not row["guid"] or row["bytes"] is None or "decode-error" in row["flags"]:
        return "review", "Package owned, missing identity or unreadable source."
    if (proof and row["packedBy"] and set(reach).intersection(asset_routes.PRESERVE)
            and not shipping and not row["literalHints"]
            and all(dependencies.get(p) and not set(dependencies[p]).intersection(asset_routes.LIVE)
                    for p in row["incoming"])):
        return "exclude", "Retain test or authoring source. Disconnect the proven packaging root."
    if row["incoming"] or row["literalHints"]:
        return "review", "Inspect incoming references and code or key matches."
    if row["packedBy"]:
        return "review", "Trace the Player inclusion root and all consumers."
    if reach:
        return "keep", "Preserve test or authoring input."
    if not proof:
        return "review", "Need current Player, reverse graph and complete game-specific checks."
    parts = Path(path)
    if parts.suffix.lower() not in LEAVES or PROTECTED.intersection(p.casefold() for p in parts.parts):
        return "review", "Protected folder or composite type. Use the owning workflow."
    return "retire", "Reviewed loose leaf with no known production, test, authoring or packaging path."


def audit(args):
    project = args.project.resolve(strict=True)
    snapshot = player_assets.source_fingerprint(project, direct=True)
    inventory, probe = receipts(args, project, snapshot)
    packed = unique(inventory["assets"]) if inventory else {}
    native = unique(probe["rows"]) if probe else {}
    files = set(sources(project))
    scope = {p for p in files if p.startswith("Assets/") and not p.endswith(".meta")} | set(packed)
    scene = None
    if args.scene_id:
        if not inventory:
            raise ValueError("--scene-id needs a current inventory.")
        scene = scene_assets.lookup_scene(inventory, args.scene_id, project)
        scope = {r["path"] for r in scene.pop("assets")}
    if args.path:
        missing = set(args.path) - scope
        if missing:
            raise ValueError(f"Missing or out-of-scope selection: {sorted(missing)}")
        scope = set(args.path)
    if not scope:
        raise ValueError("No source matches the selected scope.")
    if args.quick:
        guids, parents, hints = {}, {}, {}
        gaps = ["Header-only scan. No use or deletion inference."]
        reach, reviews = {}, {}
    else:
        guids, parents, hints = asset_routes.source_graph(project, files, scope)
        for path, data in native.items():
            if not data["guid"] or data["guid"] != guids.get(path):
                raise ValueError(f"Probe GUID mismatch: {path}")
            parents[path].update(exact_path(p) for p in data["incoming"])
        reach, reviews, gaps = asset_routes.routes(project, read(args.routes), snapshot, guids, parents)
    if inventory and probe and probe.get("inventorySha256") != digest(args.inventory):
        gaps.append("Recapture the Player inventory and reverse graph together for changes.")
    spec = unique(read(args.spec)) if args.spec else {}
    if set(spec) - scope:
        raise ValueError("The size contract contains unknown or out-of-scope paths.")
    rows = []
    for path in sorted(scope):
        file = physical(project, path)
        flags, info = [], {}
        stat = file.stat() if file.is_file() else None
        entry, observed = packed.get(path, {}), native.get(path, {})
        if not stat:
            flags.append("missing-source")
        else:
            if entry and stat.st_size != entry["bytes"]:
                raise ValueError(f"Inventory byte mismatch for {path}")
            if stat.st_size >= args.max_bytes:
                flags.append("large-file")
            if file.suffix.lower() in IMAGES:
                info = image_info(file, flags, args.edge, args.quick)
        row = dict(path=path, guid=guids.get(path), bytes=stat.st_size if stat else None,
                   allocatedBytes=stat.st_blocks * 512 if stat and hasattr(stat, "st_blocks") else None,
                   sha256=None, image=info, flags=flags, unity=observed, expected=spec.get(path, {}),
                   packedBy=entry.get("includedBy", []), sceneIndices=entry.get("sceneIndices", []),
                   incoming=sorted(parents.get(path, ())), literalHints=sorted(hints.get(path, ())),
                   routes=reach.get(path, {}), checks=reviews.get(path))
        if stat and (path in spec or path in reviews or path in native or (not args.quick and "width" in info)):
            row["sha256"] = digest(file)
        dimensions(row, row["expected"])
        proof = inventory and probe and probe["fullGraph"] is True and observed and path in reviews and not gaps
        shipping = set(row["packedBy"]) - {"resources", "streaming-assets", "local-addressables"}
        row["decision"], row["reason"] = decision(row, proof, shipping, reach)
        rows.append(row)
    if player_assets.source_fingerprint(project, direct=True) != snapshot:
        raise ValueError("Inputs changed during review. Scan again.")
    rows.sort(key=lambda row: (-(row["bytes"] or 0), row["path"]))
    return dict(schema="unity-asset-audit/1", project=str(project), sourceInputsFingerprint=snapshot,
                target=(inventory or probe or {}).get("target"), profile=inventory.get("profile") if inventory else None,
                scene=scene, coverageGaps=gaps, count=len(rows), bytes=sum(r["bytes"] or 0 for r in rows),
                packedBytes=sum(packed[p]["bytes"] for p in scope & packed.keys()) if inventory else None,
                rows=rows)


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def save(args, report):
    out = args.out.resolve()
    project = Path(report["project"])
    if out.is_relative_to(project) and not out.is_relative_to(project / "Cache"):
        raise ValueError("Write output to a new task folder outside the project inputs.")
    out.mkdir()
    (out / "audit.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    fields = ("path", "guid", "bytes", "allocatedBytes", "width", "height", "imageDataBytes", "transparentPercent",
              "hiddenColorPixels", "importedWidth", "importedHeight", "textureBytes", "effectivePPU", "observedMaxPixels",
              "sourceToDisplay", "flags", "packedBy", "sceneIndices", "routes", "incoming", "literalHints", "decision", "reason")
    if "textureSummary" in report:
        fields += ("sha256", "textureReview")
    with (out / "assets.csv").open("x", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in report["rows"]:
            unity = row["unity"]
            flat = dict(row, **row["image"], importedWidth=unity.get("width"), importedHeight=unity.get("height"),
                        textureBytes=unity.get("textureBytes"), effectivePPU=unity.get("effectivePPU"))
            writer.writerow({k: json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v
                             for k, v in flat.items() if k in fields})
    return dict(output=str(out), count=report["count"], bytes=report["bytes"], packedBytes=report["packedBytes"], flags=sum(bool(r["flags"]) for r in report["rows"]), gaps=report["coverageGaps"][:5])



def git(project, *arguments):
    return subprocess.run(["git", "--literal-pathspecs", "-C", str(project), *arguments],
                          capture_output=True, check=True, **hidden_process_options()).stdout


def preflight(project, row, destination, *, pair_only=False):
    name = row["path"]
    if not name.startswith("Assets/") or not row["sha256"]:
        raise ValueError("Require a local source and original digest.")
    if (project / "Temp/UnityLockfile").exists():
        raise ValueError("Close the active import session or use an isolated clean checkout.")
    paths = [name, name + ".meta"]
    scope = paths if pair_only else player_assets.INPUT_DIRS
    if git(project, "status", "--porcelain", "--untracked-files=all", "--", *scope):
        raise ValueError("Unity inputs must be clean and committed before changing a file pair.")
    tracked = git(project, "ls-files", "-z", "--", *paths).decode().split("\0")[:-1]
    if sorted(tracked) != sorted(paths):
        raise ValueError("Require both tracked paths with exact spelling.")
    for item in paths:
        file = project / item
        if (file.resolve() != file or not file.is_file() or file.stat().st_nlink != 1
                or git(project, "hash-object", "--no-filters", "--", item).strip()
                != git(project, "rev-parse", "HEAD:./" + item).strip()):
            raise ValueError(f"Require an ordinary, byte-recoverable file: {item}")
    if digest(project / name) != row["sha256"]:
        raise ValueError("Payload changed.")
    if destination:
        target = project / exact_path(destination)
        if (not destination.startswith("Assets/") or target.resolve() != target or not target.parent.is_dir()
                or target.name != Path(name).name or not target.is_relative_to(project / "Assets")
                or any(part.casefold() in ("resources", "streamingassets", "plugins") for part in Path(destination).parts)
                or any(os.path.lexists(str(target) + suffix) for suffix in ("", ".meta"))
                or subprocess.run(["git", "-C", str(project), "check-ignore", "--", destination, destination + ".meta"],
                                  capture_output=True, **hidden_process_options()).returncode != 1):
            raise ValueError("Use a new same-name destination under an existing non-packed Assets folder.")


def change(args, report):
    row, = report["rows"]
    name = row["path"]
    project = Path(report["project"])
    if row["decision"] != args.operation:
        raise ValueError(f"Refusing {args.operation}: {row['decision']}, {row['reason']}")
    destination = getattr(args, "to", None)
    if destination and (row["incoming"] or row["packedBy"] != ["resources"] or "/Resources/" not in name
                        or Path(name).suffix.lower() not in LEAVES or row["checks"].get("moveTo") != destination):
        raise ValueError("Only a reviewed Resources leaf can move. Edit other inclusion edges in their owner.")
    preflight(project, row, destination)
    if not args.apply:
        print(json.dumps(dict(dryRun=True, action=args.operation, path=name, destination=destination)))
        return
    if player_assets.source_fingerprint(project, direct=True) != report["sourceInputsFingerprint"]:
        raise ValueError("Inputs changed after review.")
    changed = []
    try:
        for suffix in ("", ".meta"):
            path = project / (name + suffix)
            if destination:
                target = project / (destination + suffix)
                # Create exclusively, even when another process races the last check.
                os.link(path, target)
                try:
                    path.unlink()
                except BaseException:
                    target.unlink()
                    raise
            else:
                path.unlink()
            changed.append(suffix)
        if any(os.path.lexists(str(project / name) + suffix) for suffix in changed):
            raise ValueError("A removed path reappeared.")
        if destination and digest(project / destination) != row["sha256"]:
            raise ValueError("Moved bytes changed.")
    except BaseException:
        for suffix in reversed(changed):
            if not os.path.lexists(str(project / name) + suffix):
                if destination:
                    (project / (destination + suffix)).rename(project / (name + suffix))
                else:
                    git(project, "restore", "--source=HEAD", "--worktree", "--", name + suffix)
        raise
    print(json.dumps(dict(changed=name, destination=destination, guid=row["guid"], requireFreshVerification=True)))


def verify(args):
    project = args.project.resolve(strict=True)
    old = read(args.before)
    snapshot = player_assets.source_fingerprint(project, direct=True)
    current, _ = receipts(args, project, snapshot)
    row = unique(old["rows"])[args.path]
    if (old["schema"] != "unity-asset-audit/1" or old["project"] != str(project)
            or old["sourceInputsFingerprint"] == snapshot or (old["target"], old["profile"])
            != (current["target"], current.get("profile")) or not row.get("guid") or not row.get("sha256")):
        raise ValueError("Need a fresh same-project, same-target and profile comparison with original identity.")
    packed = unique(current["assets"])
    if args.path in packed or args.to in packed:
        raise ValueError("An inclusion path remains in the new Player inventory.")
    records = []
    for meta in (project / "Assets").rglob("*.meta"):
        match = scene_assets.META_GUID.search(meta.read_bytes())
        if match and match[1].decode() == row["guid"]:
            records.append(meta.relative_to(project).as_posix()[:-5])
    if args.to:
        target = project / exact_path(args.to)
        if not row["packedBy"] or records != [args.to] or digest(target) != row["sha256"]:
            raise ValueError("Exclusion must preserve a unique source GUID and original bytes.")
    elif records or row["decision"] != "retire":
        raise ValueError("Expected retirement of an eligible, fully removed identity.")
    if args.to != args.path and any(os.path.lexists(str(project / args.path) + s) for s in ("", ".meta")):
        raise ValueError("Original path or metadata still exists.")
    if player_assets.source_fingerprint(project, direct=True) != snapshot:
        raise ValueError("Inputs changed during verification.")
    print(json.dumps(dict(verified="excluded" if args.to else "retired", path=args.path, target=current["target"])))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="operation", required=True)
    for action in ("scan", "retire", "exclude", "verify"):
        sub = commands.add_parser(action)
        sub.add_argument("--project", required=True, type=Path)
        sub.add_argument("--inventory", required=action != "scan", type=Path)
        if action == "verify":
            sub.set_defaults(probe=None)
            sub.add_argument("--path", required=True)
            sub.add_argument("--before", required=True, type=Path)
            sub.add_argument("--to", help="Preserved asset path after disconnection, including unchanged paths")
            continue
        sub.add_argument("--probe", type=Path, required=action != "scan")
        sub.add_argument("--routes", type=Path, required=action != "scan")
        sub.set_defaults(max_bytes=1000000, edge=4092, spec=None, scene_id=None, quick=False)
        if action == "scan":
            sub.add_argument("--path", action="append")
            sub.add_argument("--scene-id")
            sub.add_argument("--out", required=True, type=Path)
            sub.add_argument("--spec", type=Path, help="Per-asset source and display contracts")
            sub.add_argument("--max-bytes", type=int, default=1000000)
            sub.add_argument("--edge", type=int, default=4092)
            sub.add_argument("--quick", action="store_true", help="Read headers and bytes only")
        else:
            sub.add_argument("--path", required=True, nargs=1)
            sub.add_argument("--apply", action="store_true", help="Change exactly one authorized file pair")
            if action == "exclude":
                sub.add_argument("--to", required=True)
    args = parser.parse_args()
    try:
        if args.operation == "verify":
            verify(args)
        elif args.operation == "scan":
            if args.quick and (args.routes or args.probe):
                raise ValueError("Use a full scan for route or probe evidence.")
            print(json.dumps(save(args, audit(args))))
        else:
            change(args, audit(args))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError) as error:
        parser.exit(2, f"Audit stopped: {error}\n")


if __name__ == "__main__":
    main()
