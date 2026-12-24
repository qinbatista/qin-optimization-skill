"""Index saved UI placements separately from candidate source pairs and runtime leads."""

from collections import defaultdict
from pathlib import Path
import re

DIRECT = {"m_Sprite", "m_Texture"}
STATES = {"m_HighlightedSprite", "m_PressedSprite", "m_SelectedSprite", "m_DisabledSprite"}
SCHEMA = "unity-ui-sharing/1"


def hierarchy(project, uses):
    """Resolve text RectTransform paths, including repeated leaf names in one prefab."""
    by_file = defaultdict(dict)
    for use in uses:
        if use.get("gameObjectId"):
            by_file[use["file"]][use["line"]] = use
    for path, wanted in by_file.items():
        names, owners, parents, components = {}, {}, {}, {}
        kind = identity = None
        with (project / path).open(encoding="utf-8-sig", errors="replace") as stream:
            for line, text in enumerate(stream, 1):
                if text.startswith("---"):
                    doc = re.match(r"--- !u!(\d+) &(-?\d+)", text)
                    kind, identity = doc.groups() if doc else (None, None)
                elif kind == "1" and text.startswith("  m_Name:"):
                    names[identity] = text.partition(":")[2].strip()
                elif kind in ("224", "4"):
                    ref = re.match(r"  (m_GameObject|m_Father): \{fileID: (-?\d+)\}", text)
                    if ref:
                        (owners if ref[1] == "m_GameObject" else parents)[identity] = ref[2]
                elif kind == "114":
                    if line in wanted:
                        wanted[line]["component"] = components.setdefault(identity, {})
                    value = re.match(r"  (m_Color|m_Material|m_Type|m_PreserveAspect): (.+)$", text)
                    if value:
                        components.setdefault(identity, {})[value[1]] = value[2].strip()
        transforms = {owner: key for key, owner in owners.items()}
        for use in wanted.values():
            key, chain, seen = transforms.get(use["gameObjectId"]), [], set()
            while key in owners and key not in seen:
                seen.add(key)
                chain.append(names.get(owners[key]) or "#" + owners[key])
                key = parents.get(key)
            use["control"] = "/".join(reversed(chain)) or use.get("gameObject", "")


def build(project, rows):
    """Count a GUID and signed local ID once per owner, never once per button state."""
    groups, pairs, ui = {}, [], set()
    by_path = {row["path"]: row for row in rows}
    for row in rows:
        name = row["path"]
        for site in row["sites"]:
            field, local = site.get("field"), site.get("localId")
            if site["file"].lower().endswith((".uss", ".uxml")):
                # A URL can also include a GUID. It establishes a file reference only.
                kind, local = "style", None
            elif site.get("gameObjectId"):
                kind = "state" if field in STATES else "field"
                if field in DIRECT and row.get("guid") and local and local != "0":
                    kind = "direct"
            else:
                continue
            ui.add(name)
            key = name, local
            group = groups.setdefault(key, dict(path=name, guid=row.get("guid"), localId=local, uses=[]))
            uses = group["uses"]
            if kind == "style" and uses and (uses[-1]["file"], uses[-1]["line"]) == (site["file"], site["line"]):
                continue
            uses.append(dict(site, kind=kind))

    hierarchy(project, (site for group in groups.values() for site in group["uses"]))
    for group in groups.values():
        direct = {(s["file"], s["gameObjectId"]) for s in group["uses"] if s["kind"] == "direct"}
        group.update(controls=len(direct), owners=len({f for f, _ in direct}))
    seen = set()
    for name in sorted(ui):
        for alt in by_path[name]["alternatives"]:
            other = alt["path"]
            key = tuple(sorted((name, other)))
            if key in seen or other not in by_path:
                continue
            seen.add(key)
            pair = dict(left=name, right=other, match=alt["match"], differences=alt["differences"])
            if alt["match"] == "slice":
                pair["sample"] = by_path[name]["image"]["sliceSample"]
            pairs.append(pair)
    order = ("bytes", "rgba", "slice", "alpha", "solid", "similar")
    pairs.sort(key=lambda p: (order.index(p["match"]), p["left"], p["right"]))
    items = sorted(groups.values(), key=lambda g: (-g["owners"], -g["controls"], g["path"], g["localId"] or ""))
    shared = [g for g in items if g["controls"] > 1]
    counts = dict(images=len(ui), shared=len(shared), acrossFiles=sum(g["owners"] > 1 for g in shared),
                  controls=sum(g["controls"] for g in shared), pairs=len(pairs),
                  indirect=sum(s["kind"] != "direct" for g in items for s in g["uses"]))
    return dict(schema=SCHEMA, counts=counts, groups=items, pairs=pairs)


def for_gallery(project, view):
    """Project the saved UI trace onto admitted Player images, including legacy live snapshots."""
    from argparse import Namespace
    from review_usage import review

    allowed = {item["path"] for item in view["assets"]}
    args = Namespace(project=project, path=None, target=view["target"], probe=None,
                     inventory=None, bounds=None, routes=None)
    return review(args, gallery_paths=allowed)["uiSharing"]
