"""Make a fresh Unity surface family from a recipe. No image, Editor or project mutation required."""

import argparse
import json
import math
from pathlib import Path
import re
import shutil
import uuid

HERE = Path(__file__).resolve().parents[1]
SOURCE = HERE.parent / "unity-effects-skill/assets/FlowSky2D"
SHADER = HERE / "assets/ProceduralSurface.shader"
COMMON = ("FlowSky2DPlayer.cs", "Qin.UnityEffects.FlowSky2D.asmdef", "FlowSky2D.cginc", "FlowSky2D.shader")
FORMAT = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,55}")
SHADER_GUID = "e9c6943c48b95f018bd1ed0d40bc32a7"


def subjects():
    source = (SOURCE / "FlowSky2DPlayer.cs").read_text()
    match = re.search(r"enum FlowSky2DCase\s*{([^}]+)}", source)
    if not match:
        raise ValueError("Missing FlowSky2D subject table")
    names = [name.strip() for name in match[1].split(",")]
    if len(set(names)) != len(names) or not all(FORMAT.fullmatch(name) for name in names):
        raise ValueError("Check the serialized subject table")
    return names


def replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Runtime template changed at {old!r}")
    return text.replace(old, new)


def identity(family, name):
    return uuid.uuid5(uuid.NAMESPACE_URL, "qin-unity-skills/procedural/" + family + "/" + name).hex


def number(value, low, high):
    if type(value) not in (int, float) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f"Expected a number from {low} to {high}")
    return str(value)


def metadata(template, guid):
    text = (SOURCE / (template + ".meta")).read_text()
    return replace(text, "guid: " + text.split("guid: ")[1][:32], "guid: " + guid)


def presets(recipe):
    if not isinstance(recipe, dict) or set(recipe) != {"family", "surfaces"}:
        raise ValueError("Specify a family and a list of surfaces")
    family, entries = recipe["family"], recipe["surfaces"]
    if not FORMAT.fullmatch(family) or not isinstance(entries, list) or not entries:
        raise ValueError("Use a stable family name and at least one surface")
    names, files, seen = subjects(), {}, set()
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) - {"name", "subject", "seconds", "tint", "exposure", "mirror"}:
            raise ValueError("Unexpected surface field")
        name = entry["name"]
        if not FORMAT.fullmatch(name) or name.lower() in seen:
            raise ValueError("Each surface needs a unique identifier")
        seen.add(name.lower())
        key = family + "_" + name
        case = names.index(entry["subject"])
        loop = case < names.index("WaterBolt")
        duration = number(entry.get("seconds", 4 if loop else 2.4), 0.1, 3600)
        tint = entry.get("tint", [1, 1, 1, 1])
        if not isinstance(tint, list) or len(tint) != 4 or type(entry.get("mirror", False)) is not bool:
            raise ValueError("Specify four tint components and a boolean mirror")
        color = ", ".join(f"{k}: {number(v, 0, 1)}" for k, v in zip("rgba", tint))
        exposure = number(entry.get("exposure", 0), -4, 4)
        mirror = int(entry.get("mirror", False))
        mat_id = identity(family, name + ".mat")
        mat = (SOURCE / "FlowSky2D.mat").read_text()
        mat = replace(mat, "m_Name: FlowSky2D", "m_Name: " + key)
        # Neutral presets share the exact original pass. Only authored color or mirror changes need a new one.
        mat = replace(mat, "- _Case: 0", f"- _Case: {case}")
        if mirror or tint != [1, 1, 1, 1] or float(exposure):
            mat = replace(mat, "guid: 8d420fba20f74c8b92fb306b8af92acb", "guid: " + SHADER_GUID)
            mat = replace(mat, "m_Floats:", f"m_Floats:\n    - _Exposure: {exposure}\n    - _Mirror: {mirror}")
            mat = replace(mat, "m_Colors: []", "m_Colors:\n    - _Tint: {" + color + "}")
        prefab = (SOURCE / "FlowSky2D.prefab").read_text()
        prefab = replace(prefab, "m_Name: FlowSky2D", "m_Name: " + key)
        prefab = replace(prefab, "guid: eb9681c2f4a742728d48158bade03308", "guid: " + mat_id)
        prefab = replace(prefab, "subject: 0", "subject: " + str(case))
        if loop:
            prefab = replace(prefab, "loopSeconds: 4", "loopSeconds: " + duration)
        else:
            prefab = replace(prefab, "castSeconds: 2.4", "castSeconds: " + duration)
        files[key + ".mat"] = mat
        files[key + ".mat.meta"] = metadata("FlowSky2D.mat", mat_id)
        files[key + ".prefab"] = prefab
        files[key + ".prefab.meta"] = metadata("FlowSky2D.prefab", identity(family, name + ".prefab"))
    return files


def generate(recipe, output, shared=None):
    """Install the shared player once. Stage additional materials without duplicating runtime GUIDs."""
    files = presets(recipe)
    runtime = {name + suffix: (SOURCE / (name + suffix)).read_bytes()
               for name in COMMON for suffix in ("", ".meta")}
    shader = SHADER.read_text() if any(SHADER_GUID in value for value in files.values()) else None
    if shared:
        shared = shared.resolve(strict=True)
        for name, data in runtime.items():
            if (shared / name).read_bytes() != data:
                raise ValueError(f"Different shared runtime at {name}")
        if shader:
            existing = shared / SHADER.name
            if not existing.exists():
                if not FORMAT.fullmatch(shared.name) or shared.parent != output.resolve().parent:
                    raise ValueError("Place customized families next to the shared runtime with a simple folder name")
                shader = replace(shader, '"FlowSky2D.cginc"', f'"../{shared.name}/FlowSky2D.cginc"')
                # A neutral runtime can have an adjustment pass in a previously staged sibling.
                siblings = list(shared.parent.glob("*/" + SHADER.name))
                if len(siblings) > 1:
                    raise ValueError("Resolve duplicate surface shaders before generating another family")
                if siblings:
                    existing = siblings[0]
            if existing.exists():
                meta = existing.with_name(existing.name + ".meta")
                if existing.read_text() != shader or f"guid: {SHADER_GUID}\n" not in meta.read_text():
                    raise ValueError("Incompatible shared surface shader")
                shader = None
        runtime = {}
    if shader:
        files[SHADER.name] = shader
        files[SHADER.name + ".meta"] = metadata("FlowSky2D.shader", SHADER_GUID)
    output.mkdir(parents=True, exist_ok=False)
    try:
        for name, data in runtime.items():
            (output / name).write_bytes(data)
        for name, text in files.items():
            (output / name).write_bytes(text.encode("utf-8"))
    except OSError:
        shutil.rmtree(output)
        raise
    return dict(prefabs=sorted(name for name in files if name.endswith(".prefab")),
                sharedRuntime=bool(shared), textureInputs=0, output=str(output))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--recipe", type=Path)
    source.add_argument("--test-set", action="store_true", help="Generate one preset per supported subject for a clean replay")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--shared", type=Path, help="An existing generated runtime or adjacent original FlowSky2D")
    args = parser.parse_args()
    try:
        recipe = (dict(family="Replay", surfaces=[dict(name=name, subject=name) for name in subjects()])
                  if args.test_set else json.loads(args.recipe.read_bytes()))
        print(json.dumps(generate(recipe, args.output, args.shared)))
    except (OSError, ValueError, KeyError, TypeError, OverflowError) as error:
        parser.exit(2, f"Surface creation stopped: {error}\n")


if __name__ == "__main__":
    main()
