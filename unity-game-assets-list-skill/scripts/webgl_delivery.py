"""Bind a WebGL release and its detailed BuildReport to one Player inventory."""

from collections import Counter, defaultdict
import json
from hashlib import sha256
from pathlib import Path
import re


CORE = re.compile(r"^.+\.(data|wasm|framework\.js)(?:\.(?:gz|br|unityweb))?$")
ROLES = {"data", "wasm", "framework.js"}


def measure(inventory, release, packed_report, remote=None):
    """Run inside the same isolated build job, before releasing any artifacts."""
    if inventory["target"] != "WebGL" or inventory["sourceChangedDuringCapture"] or inventory["issues"]:
        raise ValueError("Expected a complete, current WebGL inventory.")
    files = []
    # Some projects copy ServerData into the deployed site during postprocessing.
    if (release / "ServerData").is_dir():
        remote = None
    for location, directory in (("site", release), ("remote", remote)):
        if directory is None:
            continue
        if not directory.is_dir() or directory.resolve() != directory:
            raise ValueError("Use a real WebGL build directory.")
        for path in sorted(directory.rglob("*")):
            if path.is_symlink():
                raise ValueError("Linked WebGL output is unsupported.")
            if not path.is_file() or path.name.startswith("."):
                continue
            name = path.relative_to(directory).as_posix()
            match = CORE.fullmatch(path.name) if location == "site" and path.parent == release / "Build" else None
            role = match[1] if match else "bundle" if path.suffix == ".bundle" else "other"
            source = "remote" if name.startswith("ServerData/") else location
            item = dict(name=name, location=source, role=role, bytes=path.stat().st_size)
            if match:
                digest = sha256()
                with path.open("rb") as stream:
                    for block in iter(lambda: stream.read(1024 * 1024), b""):
                        digest.update(block)
                item["sha256"] = digest.hexdigest()
            files.append(item)
    sizes = Counter()
    with packed_report.open(encoding="utf-8-sig") as stream:
        for line in stream:
            _, path, _, length, _ = line.rstrip("\r\n").split("\t")
            if path.startswith(("Assets/", "Packages/")):
                sizes[path] += int(length)
    result = dict(target="WebGL", profile=inventory["profile"], files=files, packed=dict(sizes),
                  sourceInputsFingerprint=inventory["sourceInputsFingerprint"])
    validate(result, inventory)
    return result


def validate(evidence, inventory):
    if (inventory["target"] != "WebGL" or any(evidence[key] != inventory[key]
            for key in ("target", "profile", "sourceInputsFingerprint"))):
        raise ValueError("WebGL measurement and Player inventory differ.")
    core = Counter()
    seen = set()
    for item in evidence["files"]:
        key = item["location"], item["name"]
        if (key in seen or key[0] not in ("site", "remote") or not isinstance(key[1], str)
                or item["role"] not in ROLES | {"bundle", "other"}
                or type(item["bytes"]) is not int or item["bytes"] < 0):
            raise ValueError("Invalid or duplicate WebGL file.")
        seen.add(key)
        if "entries" in item and (not isinstance(item["entries"], list)
                                  or not all(isinstance(s, str) for s in item["entries"])):
            raise ValueError("Invalid WebGL bundle entries.")
        if item["role"] in ROLES:
            path = Path(key[1])
            match = CORE.fullmatch(path.name)
            if (key[0] != "site" or path.parent != Path("Build") or not match or match[1] != item["role"]
                    or not item["bytes"] or not re.fullmatch("[a-f0-9]{64}", item["sha256"])):
                raise ValueError("Invalid WebGL core file.")
            core[item["role"]] += 1
    if core != Counter(ROLES):
        raise ValueError("Expected one WebGL data, Wasm and framework file.")
    validate_sides(evidence, inventory)
    if any(type(n) is not int or n < 0 for n in evidence["packed"].values()):
        raise ValueError("Invalid Unity packed byte count.")
    for key in ("sections", "groups", "related"):
        for name, values in evidence.get(key, {}).items():
            if (not name or not isinstance(values, list) or not all(isinstance(v, str) for v in values)
                    or len(set(values)) != len(values)):
                raise ValueError("Invalid WebGL grouping.")
    if not all(isinstance(v, str) for v in evidence.get("keywords", {}).values()):
        raise ValueError("Invalid WebGL search terms.")
    return sum(item["bytes"] for item in evidence["files"] if item["role"] in ROLES)


def package_paths(view):
    """Use recorded membership, including explicit zero-byte records, before any visual grouping."""
    if view.get("target") != "WebGL":
        return {item["path"] for item in view["assets"]}
    sides = view.get("webgl", {}).get("byLocation")
    if not sides or set(sides) != {"site", "remote"} or not any(sides.values()):
        raise ValueError("Capture the final WebGL build with local and remote asset records first.")
    return set(sides["site"]) | set(sides["remote"])


def validate_sides(evidence, inventory):
    """A single source can have different physical records in the two downloads."""
    if "byLocation" not in evidence:
        return
    sides = evidence["byLocation"]
    if set(sides) != {"site", "remote"}:
        raise ValueError("Expected local and remote measurements.")
    paths = {r["path"] for r in inventory["assets"]}
    combined = Counter()
    for key, sizes in sides.items():
        if not isinstance(sizes, dict) or any(path not in paths or type(n) is not int or n < 0
                                              for path, n in sizes.items()):
            raise ValueError("Invalid source in platform measurements.")
        if sizes and not any(f["location"] == key for f in evidence["files"]):
            raise ValueError("The source has no matching delivery file.")
        combined.update(sizes)
    if dict(combined) != evidence["packed"]:
        raise ValueError("Local and remote measurements do not reconcile.")


TYPES = {".prefab": "GameObject", ".mat": "Material", ".shader": "Shader", ".asset": "ScriptableObject",
         ".spriteatlas": "SpriteAtlas", ".spriteatlasv2": "SpriteAtlas", ".anim": "AnimationClip",
         ".ttf": "Font", ".otf": "Font", ".unity": "SceneAsset", ".json": "TextAsset", ".bytes": "TextAsset",
         ".txt": "TextAsset", **dict.fromkeys((".png", ".jpg", ".jpeg", ".tga", ".psd", ".exr"), "Texture2D"),
         **dict.fromkeys((".mp3", ".wav", ".ogg", ".aiff"), "AudioClip")}


def attach(inventory, project, release, packed_report, remote=None, layout=None):
    """Admit direct build records and the explicit and implicit inputs of matching bundles."""
    evidence = measure(inventory, release, packed_report, remote)
    sources = {a["path"]: a for a in inventory["assets"]}
    groups = {}
    recorded = set()
    sides = {"site": Counter(), "remote": Counter()}

    def include(path, route, kind):
        if not path.startswith(("Assets/", "Packages/")) or path.lower().endswith((".cs", ".dll")):
            return False
        source = project / path
        if path not in sources:
            if (".." in source.parts or source.resolve() != source or not source.is_file()
                    or not source.with_name(source.name + ".meta").is_file()):
                return False  # Generated inputs stay in the physical file count.
            row = dict(path=path, type=TYPES.get(source.suffix.lower(), kind), bytes=source.stat().st_size,
                       includedBy=[], sceneIndices=[])
            sources[path] = row
            inventory["assets"].append(row)
        reasons = sources[path]["includedBy"]
        if route not in reasons and (not reasons or route != "build-report"):
            reasons.append(route)
        return True

    with packed_report.open(encoding="utf-8-sig") as stream:
        for line in stream:
            file, path, kind, amount, _ = line.rstrip("\r\n").split("\t")
            if include(path, "build-report", kind.split(".")[-1]):
                groups.setdefault(path, set()).add(file)
                sides["site"][path] += int(amount)

    bundles = {}
    for item in evidence["files"]:
        if item["role"] == "bundle":
            bundles.setdefault((Path(item["name"]).name, item["bytes"]), []).append(item)
    if layout and layout.is_file() and bundles:
        report = json.loads(layout.read_text(encoding="utf-8-sig"))
        if report.get("BuildError"):
            raise ValueError("Addressables reported a failed content build.")
        refs = {r["rid"]: r["data"] for r in report["references"]["RefIds"]}

        def entries(items):
            return (refs[r["rid"]] for r in items)

        def collect(bundle, group):
            key = bundle["Name"], bundle["FileSize"]
            if len(bundles.get(key, [])) != 1 or key in recorded:
                return
            recorded.add(key)
            item = bundles[key][0]
            route = "remote-addressables" if item["location"] == "remote" else "local-addressables"
            item["entries"] = []
            for file in entries(bundle["Files"]):
                item["entries"].extend(a["AssetPath"] for a in entries(file["Assets"]) if a["AssetPath"])
                for asset in entries(file["Assets"] + file["OtherAssets"]):
                    path = asset["AssetPath"]
                    if not include(path, route, "Object"):
                        continue
                    groups.setdefault(path, set()).update((group, item["name"]))
                    sides[item["location"]][path] += asset["SerializedSize"] + asset["StreamedSize"]

        for group in entries(report["Groups"]):
            for bundle in entries(group["Bundles"]):
                collect(bundle, group["Name"])
        for bundle in entries(report["BuiltInBundles"]):
            collect(bundle, "Built-in")
    evidence["unmappedBundles"] = sum(len(items) for key, items in bundles.items() if key not in recorded)
    evidence["groups"] = {k: sorted(v) for k, v in groups.items()}
    evidence["byLocation"] = {side: dict(counts) for side, counts in sides.items()}
    combined = sides["site"].copy()
    combined.update(sides["remote"])
    evidence["packed"] = dict(combined)
    validate(evidence, inventory)
    inventory["webgl"] = evidence
