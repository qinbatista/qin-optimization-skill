"""Conservative stripping for reviewed, solid-clear, single-camera Unity 6 uGUI receivers."""
import csv
import hashlib
import json
import re


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


UNSAFE = re.compile(
    r"\b(?:RenderSettings|LightmapSettings|GraphicsSettings|ReflectionProbe|Skybox|MeshRenderer|"
    r"SkinnedMeshRenderer|DepthTextureMode|SetReplacementShader|RenderPipelineAsset|LensFlare|"
    r"CameraEvent|LightProbeGroup|MotionVectorGenerationMode|Shader\s*\.\s*Find)\b"
    r"|#pragma\s+(?:surface|multi_compile_fog|multi_compile_instancing)|unity_SpecCube|UNITY_APPLY_FOG"
)


def review(root, spec):
    assets = root / "Assets"
    if assets.is_symlink() or any(p.is_symlink() for p in assets.rglob("*")):
        return "redirected asset"
    for key in ("scene", "effects"):
        path = root / spec[key]
        if not path.resolve().is_relative_to(assets.resolve()) or path.resolve() != path.absolute():
            return "path"
    for path in (root/"ProjectSettings").glob("*.asset"):
        if path.resolve() != path.absolute():
            return "settings"

    scene = root / spec["scene"]
    settings = root / "ProjectSettings"
    if list(assets.rglob("*.unity")) != [scene] or digest(scene) not in spec["scenes"]:
        return "scene"
    if (digest(settings/"GraphicsSettings.asset") != spec["graphics"] or
            digest(settings/"QualitySettings.asset") != spec["quality"]):
        return "graphics"
    packages = load(root / "Packages/manifest.json")["dependencies"]
    if any("render-pipelines" in key or "shadergraph" in key for key in packages):
        return "pipeline"
    sources = []
    for path in assets.rglob("*"):
        if "Editor" in path.relative_to(assets).parts:
            continue
        ext = path.suffix.lower()
        if ext in (".prefab", ".fbx", ".obj", ".shadergraph", ".compute", ".vfx", ".lighting", ".shadervariants"):
            return path.name
        if ext in (".mat", ".shader") and path.parent != root / spec["effects"]:
            return path.name
        if ext in (".cs", ".shader", ".cginc", ".hlsl"):
            text = path.read_text()
            if UNSAFE.search(text):
                return path.name
            sources.append(text)
    code = "\n".join(sources)
    if (code.count(".clearFlags") != 1 or "camera.clearFlags = CameraClearFlags.SolidColor;" not in code
            or "RenderMode.ScreenSpaceCamera" not in code):
        return "camera"
    return None


def stage(root, plan, spec, optional_passes, log=print):
    if plan.get("player", {}).get("trimCanvas3D") is not True:
        return
    reason = review(root, spec)
    report = root/"canvas-trim.json"
    if reason:
        log("保留原渲染设置，存在未核对的依赖 · " + reason)
        save(report, dict(applied=False, reason=reason))
        return
    if not (root / "isolated-web-build").is_file():
        raise ValueError("Canvas stripping requires a marked build copy")
    assets = root/"Assets"
    gr = root/"ProjectSettings/GraphicsSettings.asset"
    body = re.sub(r"(?m)^  m_AlwaysIncludedShaders:\n(?:  - [^\n]+\n)+",
                  "  m_AlwaysIncludedShaders: []\n", gr.read_text())
    body = body.replace("    m_Mode: 1", "    m_Mode: 0")
    for key in ("LightmapStripping", "FogStripping"):
        body = body.replace("  m_" + key + ": 0", "  m_" + key + ": 1")
    gr.write_text(re.sub(r"(?m)^(  m_(?:Lightmap|Fog)Keep\w+: )1$", r"\g<1>0", body))
    sc = root / spec["scene"]
    data = re.sub(r"(?m)^(  m_(?:SkyboxMaterial|SpotCookie|LightingDataAsset): ).+$",
                  r"\g<1>{fileID: 0}", sc.read_text())
    for key, value in dict(ClearFlags=2, DefaultReflectionMode=1, DefaultReflectionResolution=16,
                           ReflectionIntensity=0, AmbientMode=3, EnableBakedLightmaps=0, HDR=0, AllowMSAA=0).items():
        data = re.sub(r"(?m)^( +m_" + key + r": )\d+$", r"\g<1>" + str(value), data)
    sc.write_text(data)
    removed = optional_passes(assets)
    if any(not re.fullmatch(r"[A-Za-z0-9_-]+", role) for role in removed):
        raise ValueError("Expected a reviewed shader name")
    for role in removed:
        for ext in (".mat", ".shader", ".mat.meta", ".shader.meta"):
            (root/spec["effects"]/(role+ext)).unlink()
    save(report, dict(applied=True, omitted=removed))


def evidence(root, tiers, plan, facts, spec):
    record = root/"canvas-trim.json"
    if not record.exists():
        return
    info = facts["canvasTrim"] = load(record)
    if not info["applied"]:
        return
    info["tiers"] = {}
    for tier in plan["tiers"]:
        name = tier["id"]
        with (tiers/name/"packed.tsv").open() as stream:
            rows = [row for row in csv.reader(stream, delimiter="\t") if len(row) == 4]
        shaders = [r for r in rows if r[2] == "UnityEngine.Shader"]
        if not shaders or any(row[2] == "UnityEngine.Cubemap" for row in rows):
            raise ValueError("核对裁剪结果，Shader 清单为空或仍有环境立方体贴图")
        paths = {row[1] for row in rows}
        required = {p.relative_to(root).as_posix() for p in (root/spec["effects"]).glob("*.shader")}
        if not required <= paths or any(f"{spec['effects']}/{key}.shader" in paths for key in info["omitted"]):
            raise ValueError("项目 Shader 与实际 Player 不符")
        info["tiers"][name] = dict(shaderBytes=sum(int(row[3]) for row in shaders), cubemaps=0)
    assemblies = root/"Library/Bee/artifacts/WebGL/ManagedStripped"
    facts["jsonDependencies"] = [key for key in ("Newtonsoft.Json", "System.Data", "System.Xml")
                                 if (assemblies/(key+".dll")).exists()]
