"""Read-only, component-level artwork proposals for the private Player gallery."""
import base64
from collections import defaultdict
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import re

import numpy as np
from PIL import Image

from audit_assets import IMAGES, digest, exact_path
import visual_regions
import review_priorities
from webgl_delivery import package_paths

SCHEMA = "unity-visual-review/1"
N = 32
Y, X = np.mgrid[:N, :N]
EDGE = (X < 5) | (X >= N-5) | (Y < 5) | (Y >= N-5)
MIDDLE = (X >= 8) & (X < 24) & (Y >= 8) & (Y < 24)
DIAMOND = (abs(X - 15.5) + abs(Y - 15.5)) < 16
EFFECT = re.compile(r"flare|spark|glow|halo|explos|explod|particle|smoke|burst|trail|vfx|lightning|fire|雪|烟|粒子|火花", re.I)
STATE = re.compile(r"(?:^|[_ .-])(on|off|active|idle|normal|disabled|pressed|selected?|hover|checked)(?:$|[_ .-])", re.I)
UTILITY = {"editor", "gizmos", "tests", "samples", "plugins", "examples", "demos"}


def thumb(image):
    copy = image.copy()
    copy.thumbnail((210, 155))
    output = BytesIO()
    copy.save(output, format="WEBP", quality=88)
    return "data:image/webp;base64," + base64.b64encode(output.getvalue()).decode("ascii")


def scaled(image):
    """Premultiply so invisible RGB never contributes to visual distance."""
    rgba = np.asarray(image.resize((N, N), Image.Resampling.BILINEAR), dtype=np.float32) / 255
    rgba[:, :, :3] *= rgba[:, :, 3:]
    return rgba


def diff(a, b):
    return float(np.abs(a - b).mean())


def footprint(a, b):
    return float(np.abs(a - b).sum() / max(1, np.maximum(a, b).sum()))


def corners(image):
    w, h = image.size
    side = min(192, w // 2, h // 2)
    alpha = np.asarray(image.getchannel("A").crop((0, 0, side, side)))
    # The diagonal inset normalizes the same corner ornament at different radii.
    inset = int(np.argmax(np.diag(alpha) > 127))
    if inset < 2 or inset > side // 2:
        return None
    r = min(side, inset * 5)
    return np.stack([scaled(image.crop((x, y, x+r, y+r)))[::2, ::2]
                     for x in (0, w-r) for y in (0, h-r)])


def icon_mask(rgb, alpha):
    # Sample the underlying plate on both sides of each row, excluding the glyph.
    left = np.cumsum(alpha > .8, axis=1)
    band = ((left > 1) & (left <= 4)) | ((left >= left[:, -1:] - 3) & (left < left[:, -1:]))
    fill = (rgb * band[:, :, None]).sum(axis=1) / np.maximum(1, band.sum(axis=1, keepdims=True))
    foreground = (np.abs(rgb - fill[:, None, :]).mean(axis=2) > .18) & (alpha > .98) & (left > 3) & (left < left[:, -1:] - 2)
    foreground[:23] = foreground[-23:] = False
    foreground[:, :23] = foreground[:, -23:] = False
    mask = Image.fromarray(foreground.astype("uint8") * 255)
    if foreground.sum() >= 30:
        return np.asarray(mask.crop(mask.getbbox()).resize((N, N)), dtype=np.float32) / 255


@dataclass(eq=False)
class Sample:
    item: dict
    digest: bytes
    pixels: np.ndarray
    shape: np.ndarray
    ratio: float
    category: str
    detail: float
    state: bool
    corner: object = None
    glyph: object = None


def sample(image, item):
    w, h = image.size
    name = item.get("region") or Path(item["path"]).stem
    raw = scaled(image)
    alpha = raw[:, :, 3]
    if not alpha.max():
        return None
    digest = sha256(image.tobytes()).digest()
    if max(w, h) / min(w, h) >= 6 and min(w, h) <= 28:
        pixels = raw if w >= h else raw.transpose(1, 0, 2)
        category = "line"
    else:
        box = image.getchannel("A").point(lambda x: 255 if x >= 24 else 0).getbbox()
        pixels = raw if not box or box == (0, 0, w, h) else scaled(image.crop(box))
        category = "art"
    a = pixels[:, :, 3]
    shape = a / max(.001, float(a.max()))
    rgb = pixels[:, :, :3]
    detail = float(pixels.std(axis=(0, 1)).max())
    ratio = w / h
    glyph = corner = None
    if category != "line":
        if detail < .007 and float(raw.std(axis=(0, 1)).max()) < .009:
            category = "fill"
        elif .86 < ratio < 1.16 and diff(shape, DIAMOND) < .065:
            category = "diamond"
            large = np.asarray(image.resize((96, 96)), dtype=np.float32) / 255
            glyph = icon_mask(large[:, :, :3], large[:, :, 3])
        elif shape.mean() < .94:
            category = "shape"
        if min(w, h) >= 38 and shape.mean() > .82 and detail > .045:
            corner = corners(image)
        if min(float(raw.std(axis=0).mean()), float(raw.std(axis=1).mean())) < .004 and detail > .055:
            category = "gradient"
            pixels = raw
    return Sample(item, digest, pixels, shape, ratio, category, detail, bool(STATE.search(name)), corner, glyph)


def compare(a, b):
    """Return the visible part that matches. A name or rectangular alpha alone never qualifies."""
    if a.item["dimensions"] == b.item["dimensions"] and a.digest == b.digest:
        return "region" if a.item.get("region") or b.item.get("region") else "exact", 1.
    scale = min(a.ratio, b.ratio) / max(a.ratio, b.ratio)
    if a.category == b.category == "line":
        small, large = sorted(min(s.item["dimensions"]) for s in (a, b))
        if large >= 16 and small <= 8:
            return None
        # Compare the intensity profile after normalizing direction, length and tint.
        def profile(s):
            y = s.pixels[:, :, :3].mean(axis=(0, 2)) + s.pixels[:, :, 3].mean(axis=0)
            return (y - y.min()) / max(.02, float(np.ptp(y)))
        x, y = profile(a), profile(b)
        d = min(diff(x, y), diff(x, y[::-1]))
        if d < .13 and min(x.std(), y.std()) > .1:
            return "line", 1 - d
        return None
    if a.category == b.category == "fill":
        d = diff(a.pixels, b.pixels)
        return ("fill", 1 - d) if d < .025 else None
    if a.category == b.category == "diamond":
        return "plate", 1 - diff(a.shape, b.shape)
    if a.category == b.category == "gradient":
        d = min(diff(a.pixels, p) for p in (b.pixels, b.pixels[::-1], b.pixels[:, ::-1]))
        return ("gradient", 1 - d) if d < .065 else None
    rgb = diff(a.pixels, b.pixels)
    if (a.corner is not None and b.corner is not None and min(a.shape.mean(), b.shape.mean()) > .94
            and min(a.ratio, b.ratio) > .3 and min(a.detail, b.detail) > .08 and min(a.shape.std(), b.shape.std()) > .012
            and (scale < .87 or rgb > .028)
            and max(s.pixels[MIDDLE, :3].std() for s in (a, b)) < .20):
        d = diff(a.corner, b.corner)
        # All four sample windows must contain actual trim, not four patches of empty canvas.
        if d < .116 and min(float(s.corner.std(axis=(1, 2)).mean()) for s in (a, b)) > .055:
            if diff(a.pixels[MIDDLE], b.pixels[MIDDLE]) < .125 or d < .035:
                return "corners", 1 - d
    if (scale > .95 and .88 < a.ratio < 1.15 and min(a.shape.mean(), b.shape.mean()) > .58
            and max(a.shape.mean(), b.shape.mean()) < .78 and diff(a.pixels[EDGE], b.pixels[EDGE]) < .055
            and diff(a.pixels[MIDDLE], b.pixels[MIDDLE]) > .08):
        return "rim", 1 - diff(a.pixels[EDGE], b.pixels[EDGE])
    if scale < .73:
        return None
    d = footprint(a.shape, b.shape)
    if (d < .105 and rgb < .048 and min(a.detail, b.detail) > .12
            and max(a.shape[MIDDLE].mean(), b.shape[MIDDLE].mean()) < .15):
        return "hollow", 1 - max(d, rgb)
    if (scale > .88 and a.category == b.category == "art" and diff(a.pixels[EDGE], b.pixels[EDGE]) < .025
            and min(s.pixels[EDGE, :3].std(axis=0).max() for s in (a, b)) > .09
            and diff(a.pixels[MIDDLE], b.pixels[MIDDLE]) > .08):
        return "panel", 1 - diff(a.pixels[EDGE], b.pixels[EDGE])
    if scale > .87 and d < .105 and rgb < .048 and min(a.detail, b.detail) > .03:
        if max(a.shape.mean(), b.shape.mean()) < .96 or rgb < .028:
            return "scale", 1 - max(rgb, d)
    if a.category == b.category == "shape" and d < .108 and scale > .86:
        if a.state != b.state and d > .03:
            return None
        if max(a.shape.mean(), b.shape.mean()) < .91:
            if (d < .075 and min(a.shape.mean(), b.shape.mean()) > .60
                    and diff(a.pixels[EDGE], b.pixels[EDGE]) < .12 and rgb > .04):
                if a.state and b.state and min(a.ratio, b.ratio) > 1.45:
                    return "switch", 1 - diff(a.pixels[EDGE], b.pixels[EDGE])
                if min(a.ratio, b.ratio) > .76 and max(a.ratio, b.ratio) < 1.25 and diff(a.pixels[EDGE], b.pixels[EDGE]) < .055:
                    return "rim", 1 - max(d, diff(a.pixels[EDGE], b.pixels[EDGE]))
            if d < .045 or max(a.shape.mean(), b.shape.mean()) < .58:
                return "mask", 1 - d
    if scale > .90 and min(a.ratio, b.ratio) > 1.45 and a.state and b.state and d < .08:
        edge = diff(a.pixels[EDGE], b.pixels[EDGE])
        if d < .1 and edge < .18 and min(a.detail, b.detail) > .07:
            return "switch", 1 - max(edge, d)
    return None


def families(samples):
    """Bound the search per aspect/coverage band. Compare every addition to a stable exemplar."""
    buckets = defaultdict(list)
    exact = defaultdict(list)
    for s in samples:
        key = (*s.item["dimensions"], s.digest)
        exact[key].append(s)
    # Collapse exact repetitions before comparing designs. Keep the separate files visible.
    for members in exact.values():
        if len(members) > 1 and len({s.item["path"] for s in members}) > 1:
            kind = "region" if any("region" in x.item for x in members) else "exact"
            yield kind, 1., members
        s = members[0]
        if s.item.get("utility") or s.item.get("region") or s.item.get("regions", 0) > 1:
            continue
        if s.category in {"diamond", "gradient", "line", "fill"}:
            keys = [s.category]
        else:
            # Overlapping buckets catch neighboring ratios and mask coverage.
            aspect = int(np.floor(np.log2(s.ratio) * 2))
            area = int(s.shape.mean() * 5)
            keys = [(aspect+i, area+j) for i in (0, 1) for j in (0, 1)]
            if s.corner is not None:
                keys.append("corners")
        for key in keys:
            buckets[key].append(s)
    best = {}
    for bucket in buckets.values():
        for i, s in enumerate(bucket):
            for b in bucket[max(0, i-96):i]:
                if b in best:
                    continue
                evidence = compare(s, b)
                if evidence and (s not in best or evidence[1] > best[s][1]):
                    best[s] = *evidence, b
    by_anchor = defaultdict(list)
    for s, (kind, score, b) in best.items():
        by_anchor[kind, b].append((score, s))
    for (kind, anchor), group in by_anchor.items():
        yield kind, min(t for t, _ in group), [anchor, *(s for _, s in group)]

    # A glyph may be reused independently of its plate.
    icons = [s for s in samples if not s.item.get("utility") and not s.item.get("region") and (s.glyph is not None or
             (s.category == "shape" and .17 < s.shape.mean() < .86 and .7 < s.ratio < 1.4))]
    for s in icons:
        if s.glyph is None:
            continue
        matches = [(footprint(s.glyph, x.shape), x) for x in icons if x.glyph is None]
        peers = [(d, x) for d, x in matches if d < .25]
        if peers:
            yield "glyph", 1 - max(d for d, _ in peers), [s, *(x for _, x in peers)]


def tiles(image):
    """Detect repeated islands (badge strips or grid diagrams) separated by transparent gutters."""
    if image.width < 96 or image.width < 1.45 * image.height or image.width * image.height > 4_000_000:
        return []
    alpha = np.asarray(image.getchannel("A")) > 32

    def bands(lines):
        # Close narrow cell seams without swallowing real gutters.
        for gap in (1, 2):
            bridge = lines[:-(gap+1)] & lines[gap+1:]
            for offset in range(1, gap+1):
                lines[offset:offset+len(bridge)] |= bridge
        edges = np.where(np.diff(np.pad(lines, 1)))[0]
        return [(int(x), int(y)) for x, y in zip(edges[::2], edges[1::2]) if y - x >= 12]

    groups = []
    for top, bottom in bands(alpha.any(axis=1))[:12]:
        for left, right in bands(alpha[top:bottom].any(axis=0))[:24]:
            rect = [left, top, right-left, bottom-top, 0]
            if right-left < 25 or bottom-top < 25:
                continue
            pixels = scaled(image.crop((left, top, right, bottom)))
            if pixels[:, :, 3].mean() < .51 or pixels[:, :, :3].std() < .08:
                continue
            for group in groups:
                box, first = group[0]
                if (abs(box[2] / rect[2] - 1) < .09 and abs(box[3] / rect[3] - 1) < .09
                        and ((diff(first[EDGE], pixels[EDGE]) < .14 and diff(first, pixels) < .14)
                             or (diff(first[:, :, 3], pixels[:, :, 3]) < .02
                                 and diff(first.std(axis=(0, 1)), pixels.std(axis=(0, 1))) < .015
                                 and diff(first.mean(axis=(0, 1)), pixels.mean(axis=(0, 1))) < .01))):
                    group.append((rect, pixels))
                    break
            else:
                groups.append([(rect, pixels)])
    return [[rect for rect, _ in g] for g in groups if len(g) >= 3]


def grouped_proposals(samples):
    """Merge repeated frame numbers by source sequence and suppress redundant mask subsets."""
    groups = list(families(samples))
    icons = [set(g) for kind, _, g in groups if kind == "glyph"]
    sequences = defaultdict(list)
    for kind, score, members in groups:
        if any(s.item.get("utility") for s in members):
            continue
        if kind in ("mask", "scale") and any(set(members) <= group for group in icons):
            continue
        if kind == "region":
            tags = tuple((s.item["path"], re.sub(r"\d+$", "", s.item.get("region", ""))) for s in members)
            numbers = {s.item.get("region", "")[len(tag):] for s, (_, tag) in zip(members, tags)}
            if len(numbers) == 1 and "" not in numbers:
                sequences[tags].append(members)
                continue
            if members[0].ratio >= 2.6:
                kind = "banner"
        yield kind, score, members, []
    for sequence in sequences.values():
        if len(sequence) > 1:
            frames = [[s.item["region"] for s in group] for group in sequence]
            yield "sequence", 1., sequence[0], frames
        else:
            yield "region", 1., sequence[0], []


def trial(s):
    """Require a pixel cue for each procedural lead. Timelines and savings need human checks."""
    if s.category == "gradient":
        return "ramp"
    if s.category == "line" and s.detail > .04:
        return "stroke"
    if s.category == "fill":
        return "solid"
    if min(s.item["dimensions"]) < 24 or s.detail < .025:
        return None
    rgba = s.pixels
    brightness = rgba[:, :, :3].mean(axis=2)
    energy = brightness if s.shape.min() > .93 else rgba[:, :, 3]
    radial = diff(energy, np.rot90(energy))
    if (.83 < s.ratio < 1.21 and energy[MIDDLE].mean() - energy[EDGE].mean() > .23
            and radial < .075 and brightness[EDGE].mean() < .10 and s.category != "diamond"
            and (s.shape.mean() < .55 or s.shape.min() > .96)):
        return "glow"
    if EFFECT.search(s.item["path"]) and (energy[EDGE].mean() < .35 or s.shape.mean() < .58):
        return "particles"
    return None


PRIORITY = ("corners", "plate", "banner", "hollow", "switch", "rim", "panel", "glyph", "tiles",
            "exact", "mask", "scale", "fill", "gradient", "line", "sequence", "region",
            "particles", "glow", "ramp", "stroke", "solid")
METHOD = {"banner": "merge", "sequence": "vfx", "region": "merge", "exact": "merge", "scale": "merge", "particles": "vfx",
          "glow": "shader", "ramp": "shader", "gradient": "shader", "stroke": "shader"}


def check_duplicate_files(project, proposals):
    """Byte equality is stronger than equality of the decoded image. Never infer it for a crop."""
    for row in proposals:
        if row["kind"] != "exact" or "sameBytes" in row:
            continue
        files = [project / exact_path(part["path"]) for part in row["members"]]
        try:
            if len(files) < 2 or any(f.resolve() != f or not f.is_file() for f in files):
                continue
            row["sameBytes"] = len({digest(f) for f in files}) == 1
        except OSError:
            continue  # Preserve the pixel-level finding if original bytes are unavailable.


def build(project, rows, view, *, project_wide=False):
    """Group delivered images only. Loose-file analysis requires a separate project audit."""
    paths = {row["path"] for row in rows if row["path"].startswith("Assets/")}
    packed = {a["path"]: a for a in view["assets"]}
    if not project_wide:
        allowed = package_paths(view)
        packed = {name: item for name, item in packed.items() if name in allowed}
    sources = sorted(p for p in paths if Path(p).suffix.lower() in IMAGES and (project_wide or p in packed))
    atlases = visual_regions.pages(project, paths)
    entries, samples, strips = [], [], []
    region_pixels = {}
    skipped = 0
    for name in sources:
        file = project / exact_path(name)
        item = dict(path=name, packed=name in packed)
        entries.append(item)
        if not item["packed"] and UTILITY.intersection(p.casefold() for p in file.relative_to(project).parts):
            item["utility"] = True
        try:
            if file.resolve() != file or not file.is_file():
                raise ValueError(name)
            item["bytes"] = file.stat().st_size
            with Image.open(file) as source:
                item["dimensions"] = list(source.size)
                if source.width * source.height > 32_000_000:
                    raise ValueError(name)
                image = source.convert("RGBA")
            if not packed.get(name, {}).get("preview"):
                item["preview"] = thumb(image)
            meta = visual_regions.descriptor(project, name + ".meta")
            regions = atlases.get(name) or (visual_regions.sprites(meta, image.height)
                                           if re.search(r"^  spriteMode: 2$", meta, re.M) else ())
            count = 0
            for label, part, rect in visual_regions.extract(image, regions):
                if part.size == image.size and rect[:2] == [0, 0] and name not in atlases:
                    continue
                count += 1
                region_pixels[name, label] = part.width * part.height
                region = dict(path=name, packed=item["packed"], region=label, bounds=rect,
                              dimensions=list(part.size))
                value = sample(part, region)
                if value is not None and not item.get("utility"):
                    samples.append(value)
            if count:
                item["regions"] = count
            elif not item.get("utility"):
                for group in tiles(image):
                    strips.append((name, group))
            value = sample(image, item)
            if value is not None:
                samples.append(value)
        except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
            item["unreadable"] = True
            skipped += 1
    proposals, matched = [], set()

    def add(kind, score, members, frames=None):
        proposals.append(dict(kind=kind, method=METHOD.get(kind, "ui"),
                              score=min(100 if kind in {"exact", "region", "sequence", "banner"} else 99,
                                        round(float(score) * 100)) if score is not None else None,
                              members=[s.item for s in members], frames=frames or []))
        matched.update(s.item["path"] for s in members)

    for kind, score, members, frames in grouped_proposals(samples):
        add(kind, score, members, frames)
    for name, group in strips:
        matched.add(name)
        proposals.append(dict(kind="tiles", method="ui", score=None, frames=[],
                              members=[dict(path=name, packed=name in packed, bounds=rect,
                                            region=f"#{i+1}", dimensions=rect[2:4])
                                       for i, rect in enumerate(group)]))
    for s in samples:
        if s.item.get("utility") or s.item.get("region") or s.item.get("regions", 0) > 1:
            continue
        kind = trial(s)
        if kind and (kind in {"particles", "glow"} or s.item["path"] not in matched):
            add(kind, None, [s])
    # Only render the individual regions that will be compared, never the full atlas as a frame.
    previews = defaultdict(list)
    for p in proposals:
        for part in p["members"]:
            if "bounds" in part:
                previews[part["path"]].append(part)
    for name, parts in previews.items():
        try:
            file = project / name
            if file.resolve() != file:
                continue
            with Image.open(file) as image:
                for part in parts:
                    x, y, w, h, rotation = part["bounds"]
                    right, bottom = (x+h, y+w) if rotation else (x+w, y+h)
                    crop = image.crop((x, y, right, bottom))
                    if rotation:
                        crop = crop.transpose(Image.Transpose.ROTATE_270)
                    part["preview"] = thumb(crop.convert("RGBA"))
        except (OSError, ValueError, Image.DecompressionBombError):
            continue
    check_duplicate_files(project, proposals)
    proposals.sort(key=lambda p: (not any(x["packed"] for x in p["members"]), PRIORITY.index(p["kind"]),
                                  -len(p["members"]), -(p["score"] or 0), p["members"][0]["path"]))
    recommended = review_priorities.prioritize(entries, proposals, rows, view, project_wide=project_wide,
                                               atlases=atlases, regions=region_pixels)
    counts = dict(recommended=recommended, images=len(entries), packed=sum(x["packed"] for x in entries),
                  regions=sum(x.get("regions", 0) for x in entries), skipped=skipped,
                  clusters=sum(len(p["members"]) > 1 and p["kind"] != "cleanup" for p in proposals),
                  resize=sum(p["kind"] == "resize" for p in proposals),
                  cleanup=sum(len(p["members"]) for p in proposals if p["kind"] == "cleanup"),
                  suggestions=len(proposals))
    return dict(schema=SCHEMA, ranking=review_priorities.REVISION, projectWide=project_wide, counts=counts, sources=entries, proposals=proposals)
