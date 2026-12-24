"""Static file, scene component and controlled rendering observations. No receiver writes."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
from statistics import median

GUID = re.compile(rb"\bguid:\s*([0-9a-fA-F]{32})")
TYPES = {
    "textures": "png jpg jpeg tga tif tiff bmp psd exr hdr dds ktx ktx2 webp svg cubemap rendertexture",
    "models": "fbx obj dae blend glb gltf mesh ma mb spm 3ds",
    "materials": "mat", "physics": "physicmaterial physicsmaterial2d physicsmaterial",
    "shaders": "shader shadergraph shadervariants shadersubgraph compute hlsl cginc glsl",
    "prefabs": "prefab", "scenes": "unity", "atlases": "spriteatlas spriteatlasv2",
    "fonts": "ttf otf fontsettings", "ui-toolkit": "uxml uss tss",
    "effects": "vfx vfxoperator vfxblock flare", "motions": "anim controller overridecontroller playable mask",
    "lighting": "lighting giparams", "scripts": "cs asmdef asmref dll", "audio": "mp3 wav ogg aiff flac",
    "video": "mp4 mov webm", "settings": "asset preset",
}
EXTENSIONS = {ext: kind for kind, names in TYPES.items() for ext in names.split()}
SERIALIZED = {"prefab", "unity", "asset", "mat", "controller", "anim", "spriteatlas", "spriteatlasv2",
              "lighting", "uxml", "uss", "shadergraph", "vfx", "playable", "preset"}


def source_index(roots):
    """Read Unity GUIDs without assuming that serialized references are visible or shipped."""
    entries = {}
    by_guid = {}
    refs = defaultdict(set)
    for spec in roots:
        label, sep, base = spec.partition("=")
        folder = Path(base)
        if not sep or not re.fullmatch(r"[\w.-]+", label) or label in (".", "..") or not folder.is_dir():
            raise ValueError("use --assets LABEL=/path/to/Assets")
        if label in entries:
            raise ValueError("duplicate source label")
        entries[label] = []
        for path in sorted(folder.rglob("*")):
            if path.is_symlink() or not path.is_file() or path.name == ".DS_Store" or path.suffix.lower() == ".meta":
                continue
            rel = path.relative_to(folder).as_posix()
            ext = path.suffix.lower().lstrip(".")
            meta = path.with_name(path.name + ".meta")
            match = GUID.search(meta.read_bytes()) if meta.is_file() and not meta.is_symlink() else None
            guid = match[1].decode().lower() if match else ""
            entry = dict(path=rel, kind=EXTENSIONS.get(ext, "other"), bytes=path.stat().st_size, guid=guid, uses=[])
            entries[label].append(entry)
            if guid:
                key = (label, guid)
                if key in by_guid:
                    raise ValueError(f"ambiguous GUID in {label} for {rel}")
                by_guid[key] = entry
            if ext == "cs":
                text = path.read_text(encoding="utf-8", errors="replace")
                hints = {
                    "IMGUI": r"\b(?:OnGUI|GUI|GUILayout)\s*[\.(]",
                    "uGUI": r"UnityEngine\.UI\b|\b(?:Canvas|GraphicRaycaster|TextMeshProUGUI|TMP_Text)\b",
                    "UI Toolkit": r"UIElements|UIDocument|VisualElement",
                    "manual rendering": r"\b(?:GL\.|Graphics\.(?:Draw|Blit|Render)|CommandBuffer|OnRender(?:Image|Object)|ScriptableRendererFeature|ScriptableRenderPass)",
                    "dynamic assets": r"\b(?:Resources\.Load|Addressables\.|AssetBundle\b|Sprite\.Create|RenderTexture\b)",
                    "material changes": r"\.(?:material|materials|SetPropertyBlock)\b",
                    "effects": r"\b(?:VisualEffect|ParticleSystem|TrailRenderer|LineRenderer)\b",
                }
                entry["hints"] = {name: [n for n, line in enumerate(text.splitlines(), 1) if re.search(rx, line)]
                                  for name, rx in hints.items() if re.search(rx, text)}
            if ext in SERIALIZED:
                raw = path.read_bytes()
                refs[label, rel].update(token.decode().lower() for token in GUID.findall(raw))
                if ext in ("prefab", "unity"):
                    components = Counter(token.decode() for token in re.findall(rb"^([A-Za-z][A-Za-z0-9_]+):\s*$", raw, re.M))
                    entry["serialized"] = dict(components)
                if ext == "mat":
                    entry["instancingFlag"] = bool(re.search(rb"m_EnableInstancingVariants: 1", raw))
    for (label, rel), found in refs.items():
        for guid in sorted(found):
            item = by_guid.get((label, guid))
            if item and rel != item["path"]:
                item["uses"].append(rel)
    return {key: dict(counts=dict(Counter(x["kind"] for x in rows)), files=rows) for key, rows in entries.items()}


def read_audit(folder, job, frames, result):
    def read(name):
        return json.loads((folder / "audit" / name).read_text(encoding="utf-8"))

    if result.get("reason") == "missing-prefab":
        return dict(available=False, reason="missing-prefab")
    data = read("inventory.json")
    if data["source"] != job["scene"]:
        raise ValueError("inventory source mismatch")
    rows = data["entries"]
    data.update(available=True, active=dict(Counter(x["group"] for x in rows if x["enabled"])),
                inactive=dict(Counter(x["group"] for x in rows if not x["enabled"])))
    if not job.get("isolate") or not result["views"]:
        return data
    observations = read("isolation.json")["samples"]
    names = [x["group"] for x in observations]
    if len(names) < 2 or len(names) != len(set(names)) or names[0] != "control" or names[-1] != "restored":
        raise ValueError("diagnostic controls missing or duplicated")
    for row in observations:
        for field in ("draws", "passes", "triangles"):
            values = row[field]
            if len(values) != frames or any(type(x) is not int or x < 0 for x in values):
                raise ValueError("invalid diagnostic samples")
    reference = observations[0]
    baseline = result["views"][0]["current"]
    stable = result["result"] == "baseline" and all(
        len(set(reference[key] + observations[-1][key])) == 1 and
        baseline[key]["low"] == baseline[key]["high"] == reference[key][0]
        for key in ("draws", "passes", "triangles"))
    for row in observations[1:-1]:
        steady = stable and all(len(set(row[k])) == 1 for k in ("draws", "passes", "triangles"))
        row["drawDelta"] = median(reference["draws"]) - median(row["draws"]) if steady else None
    data.update(stable=stable, observations=observations)
    return data
