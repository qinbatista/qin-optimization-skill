"""Join game-owned ID relationships and reverse Unity dependencies without executing game code."""

from collections import defaultdict, deque
import json
from pathlib import Path
import posixpath
import re
from urllib.parse import unquote

from scene_assets import META_GUID

LIVE = ("live", "saved", "remote", "fallback")
PRESERVE = ("test", "authoring")
CHECKS = ("selectors", "savesAndRemote", "dynamicLoads", "buildsAndVariants", "toolsAndTests")
GUID = re.compile(rb"(?<![0-9a-f])[0-9a-f]{32}(?![0-9a-f])", re.I)
SOURCE = set((".cs .lua .js .ts .json .xml .csv .txt .tsv .bytes .yaml .yml .uss .uxml .asset "
              ".prefab .unity .mat .anim .shader .shadergraph .shadersubgraph .vfx .vfxoperator "
              ".meta .cginc .hlsl .spriteatlas .spriteatlasv2 .controller .playable .compute "
              ".shadervariants .asmdef .overridecontroller .inputactions").split())
LITERAL = re.compile(r"""(?:'([^'\r\n]{1,512})'|"([^"\r\n]{1,512})")""")
STYLE_URL = re.compile(r"""url\(\s*['"]?([^'"\r\n)]{1,1024})['"]?\s*\)""", re.I)
KEY_PREFIX = re.compile(r'"([\w./-]{2,128}[-_./])"\s*\+')


def source_graph(project, files, selected, *, sites=None, hint_sites=None):
    """Text matches are vetoes, never a certificate that a binary asset is unused."""
    guids, names, parents, hints = {}, {}, defaultdict(set), defaultdict(set)
    for name in files:
        if not name.endswith(".meta"):
            continue
        match = META_GUID.search((project / name).read_bytes())
        if match:
            guid = match[1].decode()
            if guid in names or guid == "0" * 32:
                raise ValueError(f"Invalid or duplicate asset GUID: {name}, {names.get(guid)}")
            names[guid] = name[:-5]
            guids[name[:-5]] = guid
    aliases = defaultdict(set)
    for name in selected:
        path = Path(name)
        for alias in (name, path.name, path.stem, path.with_suffix("").as_posix()):
            aliases[alias.casefold()].add(name)
    dynamic = defaultdict(set)
    for name in files:
        path = project / name
        extension = path.suffix.lower()
        if extension not in SOURCE:
            continue
        owner = name.removesuffix(".meta")
        with path.open("rb") as stream:
            for number, line in enumerate(stream, 1):
                for token in GUID.finditer(line):
                    dep = names.get(token[0].decode().lower())
                    if dep and dep != owner:
                        parents[dep].add(owner)
                        if sites is not None and dep in sites:
                            # Only associate a local ID from the same inline Unity pointer.
                            prefix = line[:token.start()].decode("utf-8", "replace")
                            key, brace, pointer = prefix.rpartition("{")
                            local = re.search(r"\bfileID:\s*(-?\d+)", pointer) if brace and "}" not in pointer else None
                            field = re.search(r"([\w.]+):\s*$", key if brace else prefix)
                            sites[dep].append(dict(file=name, line=number, field=field[1] if field else None,
                                                   localId=local[1] if local else None))
                if extension in {".uss", ".uxml"} and b"url(" in line.lower():
                    for uri in STYLE_URL.findall(line.decode("utf-8", "replace")):
                        ref = unquote(uri.strip().split("?", 1)[0].split("#", 1)[0])
                        ref = ref.removeprefix("project://database/").lstrip("/")
                        if not ref.startswith(("Assets/", "Packages/")):
                            ref = posixpath.join(posixpath.dirname(owner), ref)
                        dep = posixpath.normpath(ref)
                        if dep in selected and dep != owner:
                            parents[dep].add(owner)
                            if sites is not None and dep in sites:
                                sites[dep].append(dict(file=name, line=number, field="url", localId=None))
                if b"'" in line or b'"' in line:
                    text = line.decode("utf-8", "replace")
                    if extension == ".cs" and b"+" in line:
                        for prefix in KEY_PREFIX.findall(text):
                            key = prefix.casefold().lstrip("/")
                            if key and key not in {"assets/", "packages/", "resources/", "images/"}:
                                dynamic[key].add(owner)
                    for single, double in LITERAL.findall(text):
                        key = (single or double).casefold().replace("\\", "/")
                        for alias in (key, key.rsplit("/", 1)[-1]):
                            for dep in aliases.get(alias, ()):
                                if dep != owner:
                                    hints[dep].add(owner)
                                    if hint_sites is not None and dep in hint_sites:
                                        hint_sites[dep].add((name, number))
    # Concatenated Addressables keys are a reason to trace the loader, not scene evidence.
    for dep in selected:
        name = "/" + dep.casefold()
        for prefix, owners in dynamic.items():
            if "/" + prefix in name:
                hints[dep].update(owners - {dep})
    return guids, parents, hints


def many(value):
    return value if isinstance(value, list) else [value]


def identifier(value):
    if type(value) not in (int, str) or not str(value).strip():
        raise ValueError(f"Invalid selector value {value!r}")
    return str(value)


def table(data, spec, nodes, roots):
    """Map flat JSON arrays in project-specific schemas to namespaced nodes."""
    for key in spec.get("rows", "").split(".") if spec.get("rows") else ():
        data = data[key]
    if not isinstance(data, list):
        raise ValueError("A route table must select an array.")
    for row in data:
        key = spec["prefix"] + identifier(row[spec["id"]])
        assets = [identifier(v) for field in spec.get("assets", []) for v in many(row[field])]
        links = [prefix + identifier(v) for field, prefix in spec.get("links", {}).items()
                 for v in many(row[field])]
        nodes.append(dict(id=key, links=links, assets=assets))
        if "root" in spec:
            roots[spec["root"]].append(key)


def routes(project, spec, fingerprint, guids, parents):
    reached, reviews, gaps = defaultdict(dict), {}, []
    if not spec:
        return reached, reviews, ["No game ID and loading review."]
    if spec["schema"] != "unity-asset-routes/1" or spec["sourceInputsFingerprint"] != fingerprint:
        raise ValueError("Wrong project or stale route review.")
    roots = spec["roots"]
    if set(roots) != set(LIVE + PRESERVE) or any(not isinstance(v, list) for v in roots.values()):
        raise ValueError(f"Supply explicit arrays for all root kinds: {LIVE + PRESERVE}")
    roots = {kind: list(values) for kind, values in roots.items()}
    nodes = list(spec.get("nodes", []))
    for source in spec.get("tables", []):
        file = project / source["file"]
        if not file.is_file() or file.resolve() != file or not file.is_relative_to(project / "Assets"):
            raise ValueError(f"Use a local JSON table under Assets: {file}")
        table(json.loads(file.read_bytes()), source, nodes, roots)
    graph = {}
    for node in nodes:
        key = identifier(node["id"])
        if key in graph or not all(isinstance(node.get(k, []), list) for k in ("links", "assets")):
            raise ValueError(f"Ambiguous node {key}")
        graph[key] = node
    edges = defaultdict(set)
    for dep, owners in parents.items():
        for owner in owners:
            edges[owner].add(dep)
    for kind, entries in roots.items():
        queue = deque((identifier(n), []) for n in entries)
        seen = set()
        while queue:
            key, trail = queue.popleft()
            if key in seen:
                continue
            seen.add(key)
            if key not in graph:
                gaps.append(f"Missing {kind} selector {key}")
                continue
            node = graph[key]
            trail = trail + [key]
            queue.extend((identifier(link), trail) for link in node.get("links", []))
            for path in node.get("assets", []):
                if path not in guids or not (project / path).is_file():
                    gaps.append(f"Unresolved {kind} asset {path}")
                    continue
                queue_assets = deque([(path, trail)])
                while queue_assets:
                    asset, via = queue_assets.popleft()
                    if kind in reached[asset]:
                        continue
                    reached[asset][kind] = via + [asset]
                    queue_assets.extend((dep, via + [asset]) for dep in sorted(edges[asset]))
    if spec.get("unresolved") != []:
        gaps.append("Incomplete game selectors, providers or build coverage.")
    for review in spec.get("reviews", []):
        path = review["path"]
        if path in reviews or not review.get("guid") or review["guid"] != guids.get(path):
            raise ValueError(f"Stale or ambiguous reviewed identity: {path}")
        checks = review.get("checks", {})
        if all(isinstance(checks.get(k), str) and checks[k].strip() and not checks[k].strip().startswith("<")
               and checks[k].lower().strip()
               not in {"yes", "ok", "none", "unknown", "todo", "n/a", "?"} for k in CHECKS):
            reviews[path] = checks
    return reached, reviews, sorted(set(gaps))
