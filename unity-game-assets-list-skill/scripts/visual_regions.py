"""Read bounded, named source rectangles without importing or rewriting an atlas."""
from collections import defaultdict
from pathlib import Path
import re

from PIL import Image

from audit_assets import IMAGES


def descriptor(root, name):
    file = root / name
    try:
        if file.resolve() == file and file.is_file() and file.stat().st_size <= 4_000_000:
            return file.read_text("utf-8-sig")
    except (OSError, ValueError, RuntimeError):
        pass
    return ""


def pages(root, paths):
    """Index Spine page names against the reviewed sources only. Never follow atlas paths."""
    index = defaultdict(list)
    for name in sorted(paths):
        if not name.lower().endswith((".atlas.txt", ".atlas", ".atlas-source.txt")):
            continue
        page, region = None, None
        for line in descriptor(root, name).splitlines():
            line = line.strip()
            if not line:
                page = region = None
            elif ":" not in line:
                relative = (Path(name).parent / line).as_posix()
                if relative in paths and Path(line).suffix.lower() in IMAGES:
                    page, region = relative, None
                elif page:
                    region = {}
                    index[page].append((line, region))
            elif region is not None:
                key, value = line.split(":", 1)
                region[key.strip()] = value.strip()
    return index


def sprites(meta, height):
    """Unity sprite rectangles use bottom-left coordinates."""
    section = meta.partition("\n    sprites:")[2].split("\n    outline:", 1)[0]
    for block in re.split(r"\n    - ", section)[1:]:
        name = re.search(r"^      name: (.+)$", block, re.M)
        rect = re.search(r"^      rect:\n((?:        [^\n]*\n){4,6})", block + "\n", re.M)
        if name and rect:
            values = dict(re.findall(r"^        (x|y|width|height): (\d+)(?:\.0+)?$", rect[1], re.M))
            if len(values) == 4:
                try:
                    x, y, w, h = (int(values[k]) for k in ("x", "y", "width", "height"))
                except ValueError:
                    continue
                yield name[1], {"bounds": f"{x},{height - y - h},{w},{h}"}


def extract(image, regions):
    budget = 2 * image.width * image.height
    for i, (name, fields) in enumerate(regions):
        if i >= 4096:
            break
        degrees = fields.get("rotate", "false").lower()
        if degrees not in {"0", "false", "90", "true"}:
            continue
        turned = degrees in {"90", "true"}
        bounds = fields.get("bounds") or fields.get("xy", "") + "," + fields.get("size", "")
        try:
            x, y, w, h = map(int, bounds.split(","))
        except ValueError:
            continue
        right, bottom = (x + h, y + w) if turned else (x + w, y + h)
        if min(x, y) < 0 or min(w, h) < 2 or right > image.width or bottom > image.height or w * h > budget:
            continue
        budget -= w * h
        part = image.crop((x, y, right, bottom))
        if turned:
            part = part.transpose(Image.Transpose.ROTATE_270)
        yield name, part, [x, y, w, h, int(turned) * 90]
