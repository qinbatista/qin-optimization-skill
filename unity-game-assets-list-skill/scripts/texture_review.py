"""Explain duplicate sources and bounded display measurements without modifying Unity inputs."""

from collections import defaultdict
from hashlib import sha256
import math
from pathlib import Path
import re

from PIL import Image

from asset_routes import source_graph
from audit_assets import digest, sources, unique


def pixel_key(file, dimensions):
    """Compare single-frame 8-bit PNG samples, including RGB under zero alpha."""
    with file.open("rb") as stream:
        header = stream.read(26)
    if header[:8] != b"\x89PNG\r\n\x1a\n" or len(header) < 26 or header[24] != 8 or math.prod(dimensions) > 32_000_000:
        return None
    with Image.open(file) as image:
        if image.n_frames != 1:
            return None
        return sha256(image.convert("RGBA").tobytes()).hexdigest()


def settings(file):
    meta = Path(str(file) + ".meta")
    if not meta.is_file() or meta.is_symlink():
        return {}
    text = meta.read_text("utf-8", errors="replace")
    values = {}
    limit = re.search(r"^  maxTextureSize: (\d+)", text, re.M)
    if limit:
        values["defaultLimit"] = int(limit[1])
    for block in re.split(r"^  - serializedVersion:", text, flags=re.M)[1:]:
        target = re.search(r"^    buildTarget: (.+)", block, re.M)
        limit = re.search(r"^    maxTextureSize: (\d+)", block, re.M)
        if target and limit and target[1] == "DefaultTexturePlatform":
            values["defaultLimit"] = int(limit[1])
        elif target and limit and re.search(r"^    overridden: 1$", block, re.M):
            values.setdefault("overrides", {})[target[1]] = int(limit[1])
    return values


def reviewed(record):
    """Keep a reviewed finding distinct from a file-size heuristic or permission to edit."""
    if record["action"] not in {"resized", "shared", "preserve", "development", "inspect"}:
        raise ValueError("Unknown texture review action")
    finding = dict(action=record["action"])
    for name in ("use", "zoom", "proof"):
        if not isinstance(record[name], str) or not record[name].strip():
            raise ValueError(f"Missing texture review field {name}")
        finding[name] = record[name]
    for name, count in (("before", 3), ("native", 2), ("peak", 2)):
        if name in record:
            values = record[name]
            if not isinstance(values, list) or len(values) != count or any(type(v) is not int or v <= 0 for v in values):
                raise ValueError(f"Invalid {name} measurements")
            finding[name] = values
    if finding["action"] == "resized" and not {"native", "before", "peak"} <= finding.keys():
        raise ValueError("Resizing requires original, import and peak display measurements")
    return finding


def analyze(report, evidence=None, *, graph_ready=False):
    """Attach source-only findings and optional project-owned, snapshot-bound conclusions."""
    project = Path(report["project"])
    images = unique(row for row in report["rows"] if "width" in row["image"])
    notes = {}
    if evidence is not None:
        if evidence["schema"] != "unity-texture-use/1" or evidence["sourceInputsFingerprint"] != report["sourceInputsFingerprint"]:
            raise ValueError("Wrong project or stale texture usage review")
        notes = unique(evidence["rows"])
        if notes.keys() - images.keys():
            raise ValueError("Usage review contains missing images")
    if not graph_ready:
        guids, incoming, hints = source_graph(project, list(sources(project)), images)
    buckets = defaultdict(list)
    groups = defaultdict(list)
    for path, row in images.items():
        file = project / path
        row["sha256"] = digest(file)
        if not graph_ready:
            row.update(guid=guids.get(path), incoming=sorted(incoming[path]), literalHints=sorted(hints[path]))
        info = row["image"]
        dimensions = info["width"], info["height"]
        buckets[dimensions].append(row)
        review = dict(editor="editor" in path.lower().split("/")[:-1], near4k=max(dimensions) >= 3584, **settings(file))
        row["textureReview"] = review
        if path in notes:
            review.update(reviewed(notes[path]))
            if review["action"] == "resized" and (review["editor"] or review["before"][2] <= row["bytes"]):
                raise ValueError(f"Expected a smaller runtime source for {path}")
            if review["action"] == "resized":
                native = review["native"]
                probe = row.get("unity", {})
                if (any(n < need for n, need in zip(native, review["peak"]))
                        or (probe.get("width") and native != [probe["width"], probe["height"]])):
                    raise ValueError(f"Native import does not cover the stated peak for {path}")

    extra = 0
    for dimensions, bucket in buckets.items():
        if len(bucket) < 2:
            continue
        decoded = {}
        for row in bucket:
            key = row["sha256"]
            if key not in decoded:
                try:
                    decoded[key] = pixel_key(project / row["path"], dimensions)
                except (ValueError, OSError, Image.DecompressionBombError):
                    decoded[key] = None
                    row["textureReview"]["decodeFailed"] = True
            groups[dimensions, decoded[key] or key].append(row)
    duplicates = [rows for rows in groups.values() if len(rows) > 1]
    for index, rows in enumerate(duplicates, 1):
        hashes = {row["sha256"] for row in rows}
        extra += sum(row["bytes"] for row in rows) - sum(next(r["bytes"] for r in rows if r["sha256"] == value) for value in hashes)
        for row in rows:
            row["textureReview"].update(group=index, match="bytes" if len(hashes) == 1 else "pixels")
    gap = "Text references and literal hints do not prove runtime use or build inclusion."
    if gap not in report.setdefault("coverageGaps", []):
        report["coverageGaps"].append(gap)
    report["textureSummary"] = dict(groups=len(duplicates), repeatedBytes=extra, reviewed=len(notes))
    return report["textureSummary"]
