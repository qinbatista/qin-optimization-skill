"""Compute a conservative source canvas from all proven consumers of one Unity texture."""

import math

from audit_assets import unique


def positive(value, field):
    if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
        raise ValueError(f"Require a positive finite {field}")
    return value


def pair(values, field, *, integral=False):
    if not isinstance(values, list) or len(values) != 2:
        raise ValueError(f"Expected two values for {field}")
    for value in values:
        positive(value, field)
        if integral and type(value) is not int:
            raise ValueError(f"Require integer {field}")
    return values


def text(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Missing {field}")
    return value


def projected(use, cell):
    """The box includes layout transforms. Only additional peak zoom belongs in zoom."""
    width, height = pair(use["box"], "unclipped draw box")
    zoom = positive(use["zoom"], "peak zoom")
    if zoom < 1:
        raise ValueError("Include the resting state in peak zoom")
    fit = use["fit"]
    if fit == "effect":
        # Bound the intermediate raster, even when a larger screen later stretches it.
        scale = min(positive(use["maxScale"], "render scale"),
                    positive(use["longCap"], "long edge cap") / max(width, height))
        edge = math.ceil(min(width, height) * scale) * positive(use["fraction"], "short edge fraction")
        width = height = edge
    elif fit not in ("stretch", "cover", "contain"):
        raise ValueError("Unsupported sampling. Use the project renderer for sliced or custom geometry.")
    u, v = pair(use.get("uv", [1, 1]), "sampled UV fractions")
    if max(u, v) > 1:
        raise ValueError("Tiling requires a per-tile measurement")
    if fit in ("cover", "contain"):
        choose = max if fit == "cover" else min
        scale = choose(width / (cell[0] * u), height / (cell[1] * v))
        width, height = cell[0] * u * scale, cell[1] * v * scale
    return [math.ceil(width * zoom / u), math.ceil(height * zoom / v)]


def budget(row, record):
    """A dependency, loaded handle or missed draw cannot authorize a reduction or deletion."""
    if not row.get("guid") or row["guid"] != record["guid"]:
        raise ValueError(f"Source identity changed for {row['path']}")
    canvas = [row["image"][key] for key in ("width", "height")]
    grid = pair(record.get("grid", [1, 1]), "frame grid", integral=True)
    if any(size % count for size, count in zip(canvas, grid)):
        raise ValueError("The grid must divide the original canvas exactly")
    cell = [size // count for size, count in zip(canvas, grid)]
    align = record.get("align", 1)
    if type(align) is not int or not 1 <= align <= 256:
        raise ValueError("Specify a cell alignment from 1 to 256 pixels")
    if not isinstance(record["uses"], list):
        raise ValueError("Expected a list of consumer states")
    missing = []
    seen = set()
    draws = []
    for use in record["uses"]:
        name = text(use["state"], "consumer state")
        if name in seen:
            raise ValueError(f"Duplicate consumer state {name}")
        seen.add(name)
        text(use["proof"], "state evidence")
        kind = use["kind"]
        if kind in ("draw", "fallback"):
            draws.append(dict(state=name, pixels=projected(use, cell)))
        elif kind in ("unknown", "loaded", "authoring", "special"):
            missing.append(name)
        elif kind != "hidden":
            raise ValueError(f"Unknown use kind {kind}")
    result = dict(grid=grid, draws=draws, unresolved=missing, evidence=record)
    if not draws:
        return dict(result, decision="inspect", reason="No bounded draw. Check other pages and retirement routes.")
    peak = [max(d["pixels"][axis] for d in draws) for axis in range(2)]
    ratio = max(want / have for want, have in zip(peak, cell))
    # Round a whole cell up, then multiply by the grid. Never upscale the original.
    target = [min(size, math.ceil(size * ratio / align) * align) * count
              for size, count in zip(cell, grid)]
    result.update(peakCell=peak, target=target)
    if record.get("complete") is not True or not record.get("coverage") or missing:
        return dict(result, decision="inspect", reason="Check unresolved consumers, states and zoom.")
    text(record["coverage"], "coverage evidence")
    for hit in row.get("unity", {}).get("observations", []):
        # A visible fragment is a lower bound only. Never shrink from a clipped observation.
        if not hit.get("width") or not hit.get("height"):
            continue
        if any(math.ceil(hit[axis] / positive(abs(hit.get(uv, 1)), "observed UV")) > bound
               for axis, uv, bound in zip(("width", "height"), ("u", "v"), target)):
            return dict(result, decision="inspect", reason="Native observations exceed the proposed canvas.")
    if target == canvas:
        return dict(result, decision="preserve", reason="At least one consumer needs the current resolution.")
    if grid != [1, 1] and record.get("independentCells") is not True:
        return dict(result, decision="inspect", reason="Verify cell boundaries, gutters and the frame order.")
    return dict(result, decision="resize", reason="All declared states fit this canvas.")


def attach(report, evidence):
    if (not report.get("target") or evidence["schema"] != "unity-texture-bounds/1"
            or evidence["target"] != report["target"]
            or evidence["sourceInputsFingerprint"] != report["sourceInputsFingerprint"]):
        raise ValueError("Use current measurements for the same project, target and input fingerprint")
    rows = unique(report["rows"])
    measured = unique(evidence["rows"])
    for path, record in measured.items():
        if path not in rows or "width" not in rows[path]["image"]:
            raise ValueError(f"Measurement outside the image inventory: {path}")
        item = rows[path]
        item.setdefault("textureReview", {})["budget"] = budget(item, record)
    return measured
