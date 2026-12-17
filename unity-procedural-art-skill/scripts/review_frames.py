"""Find saved Unity frame players and Spine attachment keys without changing the game."""

import argparse
import json
import math
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "unity-game-assets-list-skill/scripts"))
from audit_assets import exact_path, sources
from player_assets import source_fingerprint


FORMATS = {".prefab", ".unity", ".anim", ".json", ".skel", ".skel.bytes", ".vfx"}
DOCUMENT = re.compile(r"^--- !u!(\d+) &(-?\d+).*?$", re.M)
MODULE = re.compile(r"^  UVModule:\n((?:    .*\n)+)", re.M)
SCALARS = ("mode", "timeMode", "fps", "tilesX", "tilesY", "animationType", "rowIndex", "rowMode", "cycles")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def named(name):
    require(isinstance(name, str) and name.strip(), "Invalid slot, attachment or region")
    return name


def unique(items):
    result = dict(items)
    require(len(items) == len(result), "Duplicate JSON key")
    return result


def spine(data):
    """Track logical keys by slot. Resolve path aliases before examining atlas regions."""
    require(str(data["skeleton"]["spine"]).startswith("4."), "Check Spine export version")
    slots, declarations, selected, tracks = set(), {}, set(), []
    setup = {}
    require(isinstance(data["slots"], list), "Unsupported slots")
    for slot in data["slots"]:
        name = named(slot["name"])
        require(name not in slots, "Duplicate slot")
        slots.add(name)
        if slot.get("attachment") is not None:
            setup[name] = named(slot["attachment"])
            selected.add((name, setup[name]))
    for clip, animation in data["animations"].items():
        require("attachments" not in animation and "deform" not in animation, "Check attachment timelines")
        for slot, timelines in animation.get("slots", {}).items():
            require(slot in slots, "Unknown animated slot")
            if "attachment" not in timelines:
                continue
            keys = timelines["attachment"]
            require(isinstance(keys, list) and keys, "Incomplete timeline")
            times = []
            for key in keys:
                time = key.get("time", 0)
                require(type(time) in (int, float) and math.isfinite(time) and time >= 0
                        and (not times or time >= times[-1][0]), "Invalid attachment time")
                value = key.get("name")
                if value is not None:
                    selected.add((slot, named(value)))
                times.append([time, value])
            tracks.append(dict(clip=clip, slot=slot, keys=times))
    skins = data["skins"]
    require(isinstance(skins, list) and len(skins) == 1 and skins[0]["name"] == "default",
            "Resolve skin selection and overrides")
    for slot, parts in skins[0]["attachments"].items():
        require(slot in slots, "Unknown skin slot")
        for key, part in parts.items():
            kind = part.get("type", "region")
            require(kind in {"mesh", "region", "clipping", "point", "boundingbox", "path"}
                    and "sequence" not in part and "parent" not in part, "Resolve sequence or linked attachment")
            region = None
            if kind in {"region", "mesh"}:
                region = named(part.get("path", part.get("name", key)))
            declarations[slot, named(key)] = region
    require(selected <= declarations.keys(), "Unresolved attachment")
    visible = {declarations[key] for key in selected}
    missing = sorted({path for path in declarations.values() if path and path not in visible})
    return dict(kind="spine", setup=setup, tracks=tracks, unobservedRegions=missing)


def unity_text(text):
    """Read only explicit records. Curves, built-in defaults and overrides require live inspection."""
    parts = DOCUMENT.split(text + "\n")
    if len(parts) == 1 or "\0" in text:
        return [dict(kind="manual", reason="Resolve binary or unrecognized Unity serialization")]
    records = []
    for type_id, file_id, body in zip(parts[1::3], parts[2::3], parts[3::3]):
        if type_id == "198":
            for match in MODULE.finditer(body):
                data = dict(re.findall(r"^    (\w+): ([^\n]+)$", match[1], re.M))
                if data.get("enabled") == "1":
                    records.append(dict(kind="particle-sheet", fileID=file_id,
                                        fields={k: data[k] for k in SCALARS if k in data}))
        elif type_id == "74":
            # A Sprite key can change at the same time as an event. Retain the exact binding site.
            curves = re.search(r"^  m_PPtrCurves:\n((?:(?:    |  - ).*\n)+)", body, re.M)
            if curves:
                for entry in re.split(r"^  - ", curves[1], flags=re.M):
                    if re.search(r"^    attribute: m_Sprite$", entry, re.M):
                        records.append(dict(kind="sprite-curve", fileID=file_id, binding=entry.strip()))
        elif body.startswith("\nVisualEffect:"):
            records.append(dict(kind="visual-effect", fileID=file_id))
    return records


def inspect(file):
    if file.suffix.lower() == ".vfx":
        return [dict(kind="vfx-graph", reason="Inspect live Output, flipbook mode and shader inputs")]
    if file.name.lower().endswith((".skel", ".skel.bytes")):
        return [dict(kind="manual", reason="Resolve binary Spine data in the runtime")]
    text = file.read_text(encoding="utf-8-sig", errors="replace")
    if file.suffix.lower() != ".json":
        return unity_text(text)
    try:
        data = json.loads(text, object_pairs_hook=unique)
        if isinstance(data, dict) and "skeleton" in data:
            return [spine(data)]
        return []
    except (AttributeError, TypeError, IndexError, KeyError, ValueError, OverflowError, RecursionError) as error:
        return [dict(kind="manual", reason=f"Unresolved JSON or attachment map: {error}")]


def graph_inputs(project):
    """Saved configuration hints only. The active quality level and target can override the pipeline."""
    hints = {}
    for name, key in [("manifest.json", "requested"), ("packages-lock.json", "resolved")]:
        path = project / "Packages" / name
        if path.is_file():
            packages = json.loads(path.read_bytes(), object_pairs_hook=unique)["dependencies"]
            hints[key] = sorted(p for p in packages if p.startswith("com.unity.render-pipelines.")
                                or p == "com.unity.visualeffectgraph")
    for name, field in [("GraphicsSettings", "m_CustomRenderPipeline"),
                        ("QualitySettings", "customRenderPipeline")]:
        path = project / "ProjectSettings" / (name + ".asset")
        if path.is_file():
            hints[name] = re.findall(r"^ +" + field + r": (.+)$", path.read_text("utf-8", errors="replace"), re.M)
    return hints


def review(project, paths=None):
    project = project.resolve(strict=True)
    stamp = source_fingerprint(project, direct=True)
    files = {p for p in sources(project) if p.startswith("Assets/") and p.lower().endswith(tuple(FORMATS))}
    selected = files if paths is None else {exact_path(p) for p in paths}
    require(selected <= files, f"Missing or unsupported frame source: {sorted(selected - files)}")
    owners = {}
    for path in sorted(selected):
        records = inspect(project / path)
        if records:
            owners[path] = records
    hints = graph_inputs(project)
    require(stamp == source_fingerprint(project, direct=True), "Saved project changed during review")
    return dict(schema="qin-frame-owners/1", sourceInputsFingerprint=stamp, inspected=len(selected), owners=owners,
                graphInputs=hints,
                scope="Saved hints only. Check dynamic selection, shared atlases, other imports and native playback. "
                      "An unobserved region never authorizes removal.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, type=Path)
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument("--path", action="append")
    selection.add_argument("--all-frames", action="store_true")
    args = parser.parse_args()
    try:
        print(json.dumps(review(args.project, args.path), ensure_ascii=False, indent=2))
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(2, f"Frame review stopped: {error}\n")


if __name__ == "__main__":
    main()
