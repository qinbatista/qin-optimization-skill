"""Rank review leads by measured cost and evidence without authorizing a change."""
from collections import defaultdict
from math import prod
from pathlib import Path
import re

from audit_assets import LEAVES, PROTECTED

REVISION = 7
LAYOUT_VERSION = 3
# Triage defaults, not size budgets. Use bytes before display rounding.
KIB = 1024
MIN_GROUP = 32 * KIB
MIN_PROCEDURAL = 128 * KIB
MIN_CLEANUP = 64 * KIB
REPEATED_PIXELS = 128 * 128
PROTECTED_FOLDERS = PROTECTED | {"thirdparty", "third party", "third-party", "sdk", "default resources",
                                  "editor default resources", "packages", "spine", "textmesh pro",
                                  "addressableassetsdata", "presets", "debug", "tools", "documentation", "preview", "previews", "demo", "demos",
                                  "examples", "vendor", "external", "backup", "templates", "fonts"}
RESERVED = re.compile(r"(?:^|[ _.-])(fallback|default|placeholder|mock|test|template|sample|backup)(?:$|[ _.-])", re.I)


def metrics(members):
    # Count each file once, even for many cells or frames. A zero is distinct from a missing record.
    unique = {item["path"]: item for item in members}.values()
    amounts = [item.get("packedBytes") for item in unique if item["packed"]]
    known = [n for n in amounts if n is not None]
    return dict(sourceBytes=sum(item["bytes"] for item in unique), packedBytes=sum(known) if known else None,
                incomplete=len(known) != len(amounts), files=len(unique))


def visual_reason(group, sources, rows=None):
    parts = group["members"]
    kind = group["kind"]
    cost = group["cost"]
    amount = cost["packedBytes"] or 0
    if any(not item["packed"] for item in parts):
        return "sourceOnly"
    if cost["incomplete"] or cost["packedBytes"] is None:
        return "unknownCost"
    if kind in {"region", "sequence", "banner"}:
        # An atlas may contain hundreds of unrelated parts. Never assign its bytes to a crop.
        if cost["files"] < 2 or cost["files"] != len(parts):
            return "sameSheet"
        area = sum(prod(sources[m["path"]]["dimensions"]) for m in parts)
        repeated = group.get("matchingPixels", 0) * (len(parts) - 1)
        if repeated < REPEATED_PIXELS or repeated < area * .01 or amount < MIN_GROUP:
            return "smallRegion"
        return "regionMatch"
    if kind == "exact":
        records = [(rows or {}).get(m["path"], {}) for m in parts]
        if any("localiz" in owner.casefold() or "localis" in owner.casefold()
               for r in records for owner in r.get("incoming", [])):
            return "localized"
        imports = {tuple(r.get("unity", {}).get(k) for k in ("role", "format", "width", "height",
                                                             "sprites", "mips", "configuredPPU")) for r in records}
        if len(imports) > 1:
            return "differentImport"
        repeats = amount - max(m["packedBytes"] for m in parts)
        if repeats < 8 * KIB and cost["sourceBytes"] - max(m["bytes"] for m in parts) < 128 * KIB:
            return "small"
        return "duplicate"
    if amount < MIN_GROUP:
        return "small"
    if group["method"] in ("vfx", "shader") or kind == "solid":
        return "small" if amount < MIN_PROCEDURAL else "trial"
    if kind in ("corners", "plate", "hollow", "switch", "rim", "glyph") and group["score"] >= 90:
        # A visual family can justify a design review, not a claim of byte savings.
        if len(parts) >= 3 and sum(m["packedBytes"] >= 8 * KIB for m in parts) >= 2:
            return "commonPart"
    return "lookOnly"


def deletion_candidate(item, row, native, owners, full_graph, atlases, runtime_folders):
    path = Path(item["path"])
    if (path.parent not in runtime_folders or item["packed"] or item["bytes"] < MIN_CLEANUP or item["path"] in atlases
            or item.get("regions") or owners or item.get("utility") or item.get("unreadable")
            or path.suffix.lower() not in LEAVES or {p.casefold() for p in path.parts} & PROTECTED_FOLDERS
            or RESERVED.search(path.stem) or not row.get("guid") or not row.get("sha256")
            or row.get("bytes") != item["bytes"] or row.get("decision") not in ("review", "retire")
            or row.get("textureReview", {}).get("action") or row.get("textureReview", {}).get("budget")
            or row.get("packedBy") != [] or row.get("sceneIndices") != [] or row.get("incoming") != []
            or row.get("routes") or row.get("literalHints") != [] or (row.get("checks") and row["decision"] != "retire")):
        return False
    return (full_graph and native.get("guid") == row["guid"] and native.get("incoming") == []
            and native.get("observations") == [] and not native.get("layouts")
            and native.get("width", 0) > 0 and native.get("height", 0) > 0)


def display_size(samples):
    hits = [s for s in samples if s.get("width", 0) > 0 and s.get("height", 0) > 0]
    if hits:
        return [max(s[k] for s in hits) for k in ("width", "height")]


def resolution(item, row, owners):
    """Separate verified budgets from preview-only questions and missing observations."""
    if not item["packed"] or not item.get("dimensions") or item.get("regions") or item.get("utility"):
        return None
    review = row.get("textureReview", {})
    if review.get("editor") or review.get("action") in {"resized", "shared", "preserve", "development"}:
        return None
    native = row.get("unity", {})
    source = item["dimensions"]
    imported = item.get("imported", source)
    budget = review.get("budget", {})
    packed = item.get("packedBytes") or 0
    if packed < 64 * KIB and item["bytes"] < 256 * KIB:
        return None
    if native.get("sprites", 0) > 1 or native.get("role") not in (None, "Sprite", "Default"):
        return None
    if budget:
        if (budget.get("decision") != "resize" or budget.get("grid") != [1, 1]
                or not all(a < b for a, b in zip(budget["target"], imported))):
            return None
        # A new native sample can invalidate a budget computed before the page was reopened.
        for hit in native.get("observations", []):
            if not hit.get("width") or not hit.get("height"):
                continue
            if any(hit[axis] > bound * abs(hit.get(uv, 1)) for axis, uv, bound in
                   zip(("width", "height"), ("u", "v"), budget["target"])):
                return None
        return dict(reason="measured", peak=budget["peakCell"], target=budget["target"],
                    locations=sorted(owners or set(row.get("incoming", []))),
                    evidence=budget["evidence"]["coverage"])
    layouts = native.get("layouts", [])
    # Material inputs may be lookup tables or masks. A screen rectangle cannot size them.
    if not layouts and not owners and not display_size(native.get("observations", [])) and row.get("incoming") and all(
            p.endswith((".mat", ".shader", ".shadergraph", ".compute", ".vfx")) for p in row["incoming"]):
        return None
    observations = native.get("observations", [])
    hits = [s for s in layouts + observations if s.get("width", 0) > 0 and s.get("height", 0) > 0]
    if hits:
        peak = display_size(hits)
        evidence = sorted({(s.get("scene") or "") + " / " + (s.get("node") or "") for s in hits})
        data = dict(peak=peak, locations=evidence, preview=bool(layouts), observed=bool(observations))
        if any(a >= b for a, b in zip(peak, imported)):
            return None
        orientations = {s["viewportWidth"] > s["viewportHeight"] for s in hits
                        if s.get("viewportWidth") and s.get("viewportHeight")}
        if (len(orientations) == 2 and all(a * 2 <= b for a, b in zip(peak, imported))
                and all(s.get("kind") == "Simple" for s in layouts)
                and all(s.get("kind") == "ugui-bounds" and s.get("u", 1) == s.get("v", 1) == 1
                        for s in observations)
                and not row.get("literalHints") and not review.get("action")
                and not any(p.endswith((".anim", ".mat", ".spriteatlas", ".spriteatlasv2"))
                            for p in row.get("incoming", []))):
            return dict(reason="layout", **data)
        if any(s.get("kind") != "Simple" for s in layouts) or max(a / b for a, b in zip(peak, imported)) > .7:
            return None
    else:
        data = dict(locations=sorted(owners or set(row.get("incoming", []))))
    if (item.get("packedBytes") or 0) >= MIN_PROCEDURAL or item["bytes"] >= 512 * KIB:
        return dict(reason="needPeak", **data)
    return None


def prioritize(entries, proposals, rows, view, *, project_wide, atlases, regions):
    by_path = {r["path"]: r for r in rows}
    sources = {item["path"]: item for item in entries}
    owners = defaultdict(set)
    for group in view.get("uiSharing", {}).get("groups", []):
        for use in group["uses"]:
            owners[group["path"]].add(use["file"] + (" / " + use["control"] if use.get("control") else ""))
    locations = view.get("webgl", {}).get("byLocation", {})
    for path, item in sources.items():
        native = by_path[path].get("unity", {})
        if native.get("width") and native.get("height"):
            item["imported"] = [native["width"], native["height"]]
        for field, tag in (("layouts", "layoutSize"), ("observations", "playSize")):
            size = display_size(native.get(field, []))
            if size:
                item[tag] = size
                if field == "observations":
                    item["playViews"] = sorted({f'{o["viewportWidth"]}×{o["viewportHeight"]}'
                                                for o in native[field] if o.get("width") and o.get("height")
                                                and o.get("viewportWidth") and o.get("viewportHeight")})
        records = [store[path] for store in locations.values() if path in store]
        if item["packed"] and records:
            item["packedBytes"] = sum(records)
    priority = {"measured": 0, "duplicate": 1, "regionMatch": 2, "layout": 3, "commonPart": 4, "unused": 5}
    for group in proposals:
        for part in group["members"]:
            original = sources[part["path"]]
            if part.get("region"):
                part.update({k: original[k] for k in ("bytes", "packedBytes") if k in original})
        group["cost"] = metrics(group["members"])
        if group["kind"] in ("region", "sequence", "banner"):
            first = group["members"][0]
            frames = group.get("frames", [])
            group["matchingPixels"] = (sum(regions.get((first["path"], f[0]), 0) for f in frames)
                                       if frames else prod(first["dimensions"]))
        group["reason"] = visual_reason(group, sources, by_path)
    # Display measurements belong to shipped images even when the loose-file audit is off.
    for path, item in sources.items():
        if item["packed"] and not item.get("unreadable"):
            info = resolution(item, by_path[path], owners[path])
            if info:
                proposals.append(dict(kind="resize", method="resize", members=[item], frames=[], score=None,
                                      cost=metrics([item]), **info))
    if project_wide:
        # Restrict loose-file checks to folders that actually supply game artwork.
        runtime_folders = {Path(p).parent for p, s in sources.items() if s["packed"] and not s.get("utility")}
        full_graph = view.get("layoutProbe", {}).get("version") == LAYOUT_VERSION
        packed_names = defaultdict(list)
        for path, item in sources.items():
            if item["packed"]:
                packed_names[Path(path).name.casefold()].append(path)
        cleanup = defaultdict(list)
        for path, item in sources.items():
            row = by_path[path]
            if item.get("unreadable"):
                continue
            if deletion_candidate(item, row, row.get("unity", {}), owners[path], full_graph, atlases, runtime_folders):
                matches = packed_names.get(Path(path).name.casefold())
                if matches:
                    item["keepNamesakes"] = sorted(matches)
                cleanup[Path(path).parent].append(item)
        for folder, members in cleanup.items():
            members.sort(key=lambda m: -m["bytes"])
            proposals.append(dict(kind="cleanup", method="cleanup", members=members, frames=[], score=None,
                                  locations=[folder.as_posix()], cost=metrics(members), reason="unused"))
    for group in proposals:
        group["priority"] = group["reason"] in priority
    proposals.sort(key=lambda g: (priority.get(g["reason"], 9),
                                  -(g["cost"]["packedBytes"] or g["cost"]["sourceBytes"])))
    return sum(g["priority"] for g in proposals)
