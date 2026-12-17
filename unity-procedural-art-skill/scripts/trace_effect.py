"""Inspect saved Unity effect owners, including surfaces with no source images."""

import argparse
from collections import defaultdict
import json
from pathlib import Path
import posixpath
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "unity-game-assets-list-skill/scripts"))
from asset_routes import source_graph
from audit_assets import IMAGES, exact_path, sources
from player_assets import source_fingerprint

# The usage scanner handles common formats. Other textures still need a native inspection.
IMAGE_INPUTS = IMAGES | {".exr", ".hdr", ".psb", ".ktx", ".ktx2", ".svg", ".avif", ".heic", ".pvr", ".astc"}
SHADERS = {".shader", ".shadergraph", ".shadersubgraph", ".cginc", ".hlsl", ".compute"}
PARTICLES = {".vfx", ".vfxoperator", ".vfxblock"}
HOSTS = {".unity", ".prefab", ".mat", ".asset", ".anim", ".controller", ".playable"}
INCLUDE = re.compile(r'^[ \t]*#\s*include(?:_with_pragmas)?\s*"([^"\n]+)"', re.M)
CLOCK = re.compile(r"\b(?:_Time|_Phase|_TimeParameters|unity_DeltaTime|Time\.deltaTime|Time\.time|TimeNode)\b")
EMITTER = re.compile(r"^(?:ParticleSystem|VisualEffect):", re.M)


def trace(project, paths):
    project = project.resolve(strict=True)
    stamp = source_fingerprint(project, direct=True)
    files = set(sources(project))
    if paths is None:
        paths = sorted(p for p in files if p.startswith("Assets/") and (
            p.lower().endswith((".mat", ".vfx")) or
            (p.lower().endswith((".prefab", ".unity")) and
             EMITTER.search((project / p).read_text("utf-8", errors="replace")))))
    for path in paths:
        if (exact_path(path) not in files or not path.startswith("Assets/")
                or Path(path).suffix.lower() not in (SHADERS | PARTICLES | HOSTS)):
            raise ValueError(f"Start at an existing effect owner under Assets: {path}")
    guids, parents, hints = source_graph(project, sorted(files), set(paths))
    edges = defaultdict(set)
    for child, owners in parents.items():
        for owner in owners:
            edges[owner].add(child)
    records = {}
    for root in paths:
        pending = [root]
        visited = set()
        categories = defaultdict(set)
        while pending:
            name = pending.pop()
            if name in visited:
                continue
            visited.add(name)
            suffix = Path(name).suffix.lower()
            if name not in files:
                categories["unresolved"].add(name)
                continue
            if suffix in IMAGE_INPUTS:
                categories["images"].add(name)
                continue
            if suffix in PARTICLES:
                categories["particles"].add(name)
            if suffix in SHADERS:
                categories["shaders"].add(name)
            if suffix == ".mat":
                categories["materials"].add(name)
            if suffix == ".cs":
                categories["scripts"].add(name)
            if suffix not in SHADERS | HOSTS | PARTICLES | {".cs"}:
                categories["other"].add(name)
                continue
            text = (project / name).read_text("utf-8", errors="replace")
            if suffix in {".prefab", ".unity"} and EMITTER.search(text):
                categories["particles"].add(name)
            if suffix in SHADERS | PARTICLES | {".cs"} and CLOCK.search(text):
                categories["clockHints"].add(name)
            if suffix in SHADERS:
                for include in INCLUDE.findall(text):
                    file = include if include.startswith(("Assets/", "Packages/")) else posixpath.join(posixpath.dirname(name), include)
                    child = posixpath.normpath(file)
                    if child in files:
                        edges[name].add(child)
                    else:
                        categories["externalIncludes"].add(include)
            pending.extend(edges[name])
        route = "check-renderer"
        if categories["particles"]:
            route = "inspect-particle-output"
        elif categories["shaders"]:
            route = "inspect-surface"
        records[root] = dict(guid=guids.get(root), route=route, incoming=sorted(parents[root]),
                             literalHints=sorted(hints[root]), images=sorted(categories.pop("images", ())),
                             **{key: sorted(items) for key, items in sorted(categories.items()) if items})
    if source_fingerprint(project, direct=True) != stamp:
        raise ValueError("Saved project changed. Inspect a coherent source revision.")
    return dict(schema="qin-effect-owners/1", sourceInputsFingerprint=stamp, owners=records,
                scope="Saved references only. Verify live overrides, hidden imports, runtime loads and the actual draw.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, type=Path)
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument("--path", action="append")
    selection.add_argument("--all-effects", action="store_true", help="Index project materials, VFX assets and serialized emitters")
    args = parser.parse_args()
    try:
        print(json.dumps(trace(args.project, args.path), ensure_ascii=False, indent=2))
    except (OSError, ValueError) as error:
        parser.exit(2, f"Effect trace stopped: {error}\n")


if __name__ == "__main__":
    main()
