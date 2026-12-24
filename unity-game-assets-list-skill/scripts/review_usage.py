"""Trace saved image consumers and alternatives without launching Unity or building a Player."""

import argparse
from collections import defaultdict
import json
from pathlib import Path
import re
import sys

from PIL import Image

import asset_routes
import ui_sharing
from audit_assets import IMAGES, PROTECTED, digest, exact_path, read, receipts, sources, unique
from player_assets import source_fingerprint
from texture_budget import attach
from texture_review import settings

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "unity-ui-art-optimization-skill/scripts"))
from audit_ui import fingerprint, near_pairs, signature
from compact_ui import compact, cuts, gradient_strip, shrink_sliced_band, transpose
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "unity-ugui-skill/scripts"))
from saved_controls import annotate_controls

IMPORT_KEYS = set(("textureType textureShape sRGBTexture alphaUsage alphaIsTransparency isReadable enableMipMap "
                   "streamingMipmaps nPOTScale filterMode wrapU wrapV wrapW spritePixelsToUnits spriteMode "
                   "spriteBorder spritePivot spriteMeshType swizzle").split())
ATLAS = (".spriteatlas", ".spriteatlasv2")
CONTAINERS = (".unity", ".prefab", ".asset", ".mat", ".uss", ".uxml", ".anim", ".controller", *ATLAS)


def importer(file):
    """Saved importer fields are constraints. Automatic formats need a native probe."""
    meta = Path(str(file) + ".meta")
    if not meta.is_file():
        return {}
    text = meta.read_text("utf-8", errors="replace")
    if not re.search(r"^TextureImporter:", text, re.M):
        return {}
    fields = dict(settings(file))
    for key, value in re.findall(r"^ {2,4}(\w+): (.+)$", text.partition("  platformSettings:")[0], re.M):
        if key in IMPORT_KEYS:
            fields[key] = value.strip()
    for block in re.split(r"^  - serializedVersion:", text, flags=re.M)[1:]:
        platform = dict(re.findall(r"^    (\w+): (.+)$", block, re.M))
        name = platform.get("buildTarget")
        if name and (name == "DefaultTexturePlatform" or platform.get("overridden") == "1"):
            fields[name] = {k: platform[k] for k in ("textureFormat", "textureCompression", "compressionQuality",
                                                     "crunchedCompression", "resizeAlgorithm") if k in platform}
    return fields


def single_axis_trial(image):
    """Nominate a flat band when detail across the other axis rules out a full nine-slice."""
    for vertical in (False, True):
        try:
            start, end = cuts(transpose(image) if vertical else image)
            # A lone guard on an undecorated edge needs no separate quad.
            start = 0 if start == 1 else start
            end = 0 if end == 1 else end
            border = [0, end, 0, start] if vertical else [start, 0, end, 0]
            part = shrink_sliced_band(image, border)
        except ValueError:
            continue
        return dict(border=border, provisionalSize=list(part.size))
    return None


def inspect_image(file, selected, samples, thumbs, groups, name, *, quick=False):
    """Use full decoded PNG samples only within the lossless comparison scope."""
    groups["bytes", digest(file)].append(name)
    info = {}
    try:
        with Image.open(file) as opened:
            info.update(encoding=opened.format, mode=opened.mode, width=opened.width, height=opened.height)
            if opened.format != "PNG" or opened.n_frames != 1 or opened.width * opened.height > 16_000_000:
                return dict(info, limitation="Byte comparison only. Verify source precision, frames and channels.")
            with file.open("rb") as stream:
                info["depth"] = stream.read(25)[24]
            if info["depth"] != 8:
                if opened.mode == "P" and info["depth"] in (1, 2, 4) and opened.getcolors(1):
                    info["solid"] = list(opened.convert("RGBA").getpixel((0, 0)))
                return dict(info, limitation="Byte comparison only. Preserve original precision.")
            image = opened.convert("RGBA")
        alpha = image.getchannel("A")
        lo, hi = alpha.getextrema()
        info.update(alphaRange=[lo, hi], occupied=alpha.getbbox())
        pixels = fingerprint(image)
        groups["rgba", image.size, pixels].append(name)
        if not hi:
            return dict(info, limitation="Zero alpha. Check hidden data, masks and shader use.")
        if image.getcolors(1) is not None:
            info["solid"] = list(image.getpixel((0, 0)))
            groups["solid", lo].append(name)
            return info
        mask = fingerprint(alpha)
        if lo < 255:
            groups["alpha", image.size, mask].append(name)
        samples[name] = dict(width=image.width, height=image.height, sourceSize=image.size,
                             pixels=pixels, mask=mask, transparent=lo < 255)
        thumbs[name] = signature(image)
        if selected:
            try:
                part, border = compact(image, "slice")
            except ValueError:
                pass
            else:
                info["stretchBands"] = True
                info["sliceSample"] = dict(size=list(part.size), border=border)
                groups["slice", part.size, tuple(border), fingerprint(part)].append(name)
            if quick:
                return info
            if image.width == 1 or image.height == 1:
                info["line"] = dict(axis="U" if image.width == 1 else "V", size=list(image.size))
            elif info["mode"] in ("RGB", "RGBA"):
                try:
                    line, detail = gradient_strip(image, 3)
                except ValueError:
                    pass
                else:
                    info["gradient"] = dict(size=list(line.size), **detail)
            caps = None
            # Existing horizontal or vertical sliced controls can retain their exact border.
            if info["mode"] in ("RGB", "RGBA"):
                saved = importer(file)
                border = re.fullmatch(r"\{x: (\d+), y: (\d+), z: (\d+), w: (\d+)\}", saved.get("spriteBorder", ""))
                if saved.get("spriteMode") == "1" and border:
                    caps = list(map(int, border.groups()))
                    try:
                        part = shrink_sliced_band(image, caps)
                    except ValueError:
                        pass
                    else:
                        info["slicedBand"] = dict(border=caps, provisionalSize=list(part.size))
            try:
                cell, _ = compact(image, "tile")
                info["period"] = list(cell.size)
            except ValueError:
                pass
            if (not info.get("stretchBands") and caps == [0, 0, 0, 0]
                    and not any(k in info for k in ("line", "gradient", "period"))):
                trial = single_axis_trial(image)
                if trial:
                    info["singleAxisTrial"] = trial
    except (ValueError, OSError, SyntaxError, Image.DecompressionBombError) as error:
        info["limitation"] = str(error)
    return info


def alternatives(project, names, selected, *, quick=False):
    samples, thumbs, groups, images = {}, {}, defaultdict(list), {}
    matches = {name: {} for name in selected}
    for name in sorted(names):
        images[name] = inspect_image(project / name, name in selected, samples, thumbs, groups, name, quick=quick)
    # Strongest match first. A match is evidence for investigation, never interchangeability.
    for key, members in sorted(groups.items(), key=lambda item: ("bytes", "rgba", "slice", "alpha", "solid").index(item[0][0])):
        for name in selected.intersection(members):
            for other in members:
                if other != name:
                    matches[name].setdefault(other, key[0])
    for left, right, _ in near_pairs(samples, thumbs, selected=selected):
        for name, other in ((left, right), (right, left)):
            if name in selected:
                matches[name].setdefault(other, "similar")
    return images, matches


def trace_owners(selected, parents, hints):
    """Keep each reachable owner once, including cycles through materials and Prefabs."""
    pending = list(selected)
    graph = {}
    while pending:
        path = pending.pop()
        if path in graph:
            continue
        incoming = sorted(parents[path])
        graph[path] = dict(incoming=incoming, literalHints=sorted(hints[path]))
        pending.extend(incoming)
    return graph


def retention(row):
    if set(row["routes"]).intersection(asset_routes.LIVE):
        return "keep-live-route"
    if row["unity"].get("observations"):
        return "keep-observed-binding"
    if set(row["routes"]).intersection(asset_routes.PRESERVE):
        return "preserve-authoring-or-test"
    if not row["guid"] or not row["importer"] or PROTECTED.intersection(row["path"].lower().split("/")):
        return "check-owner-and-loader"
    if row["incoming"] or row["literalHints"]:
        return "trace-before-rebinding"
    return "unresolved-no-reference"


def evaluate(row):
    """Summarize leads, keeping measured demand separate from saved layout or import caps."""
    info, native = row["image"], row["unity"]
    controls = defaultdict(set)
    for site in row["sites"]:
        if site.get("gameObjectId") and site["localId"] and site["field"] in ("m_Sprite", "m_Texture"):
            controls[site["localId"]].add((site["file"], site["gameObjectId"]))
    row["sharedControls"] = {key: len(users) for key, users in controls.items() if len(users) > 1}
    budget = row.get("textureReview", {}).get("budget", {})
    size = "measure-peak"
    if budget.get("decision") in ("preserve", "resize"):
        size = "verify-import"
        if native.get("width") and native.get("height"):
            peak = [pixels * n for pixels, n in zip(budget["peakCell"], budget["grid"])]
            actual = [native["width"], native["height"]]
            if any(have < need for have, need in zip(actual, peak)):
                size = "import-below-peak"
            elif budget["decision"] == "preserve":
                size = "keep-resolution"
            elif all(have <= want for have, want in zip(actual, budget["target"])):
                size = "import-already-limited"
            else:
                size = "review-surviving-uses"
    row["sizeCheck"] = size
    row["formatCheck"] = "verify-native-format"
    if native.get("format"):
        alpha = info.get("alphaRange")
        if alpha and alpha[0] < 255:
            row["formatCheck"] = "verify-alpha-and-shader-channels"
        elif alpha:
            row["formatCheck"] = "check-opaque-format-and-data-channels"
        else:
            row["formatCheck"] = "inspect-source-channels"


def review(args, *, gallery_paths=None):
    project = args.project.resolve(strict=True)
    before = source_fingerprint(project, direct=True)
    files = sorted(sources(project))
    names = {p for p in files if p.startswith("Assets/") and Path(p).suffix.lower() in IMAGES}
    if gallery_paths is not None:
        names &= gallery_paths
        if not names:
            return dict(uiSharing=ui_sharing.build(project, []))
    selected = {exact_path(p) for p in args.path} if args.path else names
    if not selected or selected - names:
        raise ValueError(f"Require existing project images under Assets. Missing {sorted(selected - names)}")

    sites = {p: [] for p in selected}
    literals = {p: set() for p in selected}
    containers = {p for p in files if p.lower().endswith(CONTAINERS)}
    guids, parents, hints = asset_routes.source_graph(project, files, names | containers, sites=sites,
                                                     hint_sites=literals)
    annotate_controls(project, (site for path in selected for site in sites[path]))
    # A folder packable or group entry is a possible owner, never a painted control.
    folders = {}
    for name in names:
        inherited = {p.as_posix(): sorted(parents[p.as_posix()]) for p in Path(name).parents
                     if parents.get(p.as_posix())}
        if inherited:
            folders[name] = inherited
            parents[name].update(inherited)
    _, probe = receipts(args, project, before)
    native = unique(probe["rows"]) if probe else {}
    if probe and (not probe["target"] or args.target and args.target != probe["target"]):
        raise ValueError("Probe target differs from the requested platform")
    if probe and not selected.intersection(native):
        raise ValueError("Probe contains none of the selected images")
    for path, item in native.items():
        if not item["guid"] or item["guid"] != guids.get(path):
            raise ValueError(f"Stale native binding for {path}")
        parents[path].update(exact_path(p) for p in item["incoming"])
    routes, _, gaps = asset_routes.routes(project, read(args.routes), before, guids, parents)
    if not probe:
        gaps.append("No Unity import or frame observations. Saved controls only.")
    elif not probe.get("sampledFrames"):
        gaps.append("Import only. No Play frames sampled.")
    elif probe.get("resolvedOverflowAvailable") is False:
        gaps.append("Verify UI Toolkit stylesheet clipping on the mounted panel.")
    images, matches = alternatives(project, names, selected, quick=gallery_paths is not None)
    related = selected.union(*(peers.keys() for peers in matches.values()))
    imports = {path: importer(project / path) for path in related}
    graph = trace_owners(related, parents, hints)

    def atlases(path):
        return sorted(p for p in parents[path].union(*folders.get(path, {}).values()) if p.lower().endswith(ATLAS))

    rows = []
    for path in sorted(selected):
        peers = []
        for other, kind in sorted(matches[path].items()):
            a, b = imports[path], imports[other]
            differences = sorted(key for key in a.keys() | b.keys() if a.get(key) != b.get(key))
            if not a or not b:
                differences.append("unknown-import")
            if atlases(path) != atlases(other):
                differences.append("atlas")
            peers.append(dict(path=other, match=kind, differences=differences,
                              sourceSize=[images[other].get(axis) for axis in ("width", "height")]))
        row = dict(path=path, guid=guids.get(path), image=images[path], importer=imports[path],
                   sites=sites[path], folderReferences=folders.get(path, {}), atlases=atlases(path),
                   literalSites=[dict(file=f, line=n) for f, n in sorted(literals[path])],
                   routes=routes.get(path, {}), unity=native.get(path, {}), alternatives=peers, **graph[path])
        row["retention"] = retention(row)
        rows.append(row)
    report = dict(schema="unity-image-relationships/1", sourceInputsFingerprint=before,
                  target=probe["target"] if probe else args.target, coverageGaps=gaps,
                  comparedSources=len(names), rows=rows, owners=graph,
                  limitedComparisons={p: info["limitation"] for p, info in images.items() if "limitation" in info})
    if args.bounds:
        attach(report, read(args.bounds))
    for row in rows:
        evaluate(row)
    report["uiSharing"] = ui_sharing.build(project, rows)
    if before != source_fingerprint(project, direct=True):
        raise ValueError("Saved inputs changed during review. Repeat the trace.")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True)
    scope = parser.add_mutually_exclusive_group(required=True)
    scope.add_argument("--path", action="append", help="Exact Assets/... image path, repeat as needed")
    scope.add_argument("--all-images", action="store_true", help="Trace every supported project image")
    parser.add_argument("--routes", type=Path, help="Game-owned selector and loader evidence")
    parser.add_argument("--probe", type=Path, help="Existing import and optional Play observations")
    parser.add_argument("--bounds", type=Path, help="Current game-owned peak measurements")
    parser.add_argument("--target", help="Platform for bounds without a probe")
    parser.set_defaults(inventory=None)
    try:
        print(json.dumps(review(parser.parse_args()), ensure_ascii=False, indent=2))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError) as error:
        parser.exit(2, f"Usage review stopped: {error}\n")


if __name__ == "__main__":
    main()
