"""Size-first transport and release evidence for a Unity WebGL build copy."""
import csv
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import tempfile

ASSETS = Path(__file__).resolve().parents[1] / "assets/web-player"


def load(file):
    return json.loads(file.read_text(encoding="utf-8"))


def save(file, data):
    file.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def node_runtime():
    runtime = Path.home() / ".cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node"
    return os.environ.get("NODE_BIN") or (runtime if runtime.is_file() else "node")


def brotli(blob, *, decode=False):
    """Node is already part of the browser review toolchain. Use its native codec."""
    node = node_runtime()
    method = "brotliDecompressSync" if decode else "brotliCompressSync"
    js = f"process.stdout.write(require('node:zlib').{method}(require('node:fs').readFileSync(0)))"
    return subprocess.run([node, "-e", js], input=blob, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, check=True, timeout=180).stdout


def choose_transport(role, payload, compressed, *, encoder=brotli, gzip_only=False):
    # Keep the logical Unity role stable and publish only the smaller reversible representation.
    if role not in ("data.gz", "wasm.gz", "framework.js.gz") or gzip_only:
        return role, compressed
    try:
        candidate = encoder(payload)
        if len(candidate) < len(compressed) and encoder(candidate, decode=True) == payload:
            return role[:-2] + "br", candidate
    except (OSError, subprocess.SubprocessError) as err:
        print("Brotli 不可用，保留 Gzip · " + type(err).__name__)
    return role, compressed


def header(b):
    if b[:3] != b"\x1f\x8b\x08" or b[3] & 224:
        raise ValueError("Invalid gzip header")
    flags = b[3]
    p = 10
    if flags & 4:
        p += 2 + struct.unpack_from("<H", b, p)[0]
    for mask in (8, 16):
        if flags & mask:
            p = b.index(0, p) + 1
    if flags & 2:
        p += 2
    return p


def recompress(blob, folder, seven):
    """Keep Unity's exact gzip header. Apply only a proven, smaller deflate stream."""
    payload = gzip.decompress(blob)
    if not seven.exists():
        return blob
    f = folder / "candidate.gz"
    try:
        subprocess.run(
            [seven, "a", "-tgzip", "-mx=9", "-si", "-bso0", "-bsp0", f],
            input=payload,
            cwd=folder,
            check=True,
            timeout=150,
        )
        candidate = f.read_bytes()
        result = blob[: header(blob)] + candidate[header(candidate) :]
        if len(result) < len(blob) and gzip.decompress(result) == payload:
            return result
    except (subprocess.SubprocessError, ValueError, OSError, EOFError, struct.error) as exc:
        print("保留 Unity 原始文件 · " + str(exc))
    finally:
        f.unlink(missing_ok=True)
    return blob


def trim_receiver(receiver, plan):
    """Only alter the isolated WebGL receiver. Never prune an unreviewed UI dependency."""
    options = plan.get("player", {})
    if options.get("uguiOnly") is not True:
        return
    assets = receiver / "Assets"
    for source in assets.rglob("*"):
        ext = source.suffix.lower()
        if ext in (".uxml", ".uss", ".tss") or (
            ext in (".cs", ".asmdef", ".asmref", ".xml")
            and "UnityEngine.UIElements" in source.read_text(errors="replace")
        ):
            raise ValueError("检测到 UI Toolkit 用途，先核对 uguiOnly 设置 · " + source.name)
    manifest = receiver / "Packages/manifest.json"
    package = load(manifest)
    if package["dependencies"].pop("com.unity.modules.uielements", None) is not None:
        save(manifest, package)


def release_evidence(receiver, tiers, plan):
    """Verify actual linker artifacts, resolved packages and every texture variant."""
    opts = plan.get("player", {})
    bee = receiver / "Library/Bee"
    dag = max(bee.glob("Player*.dag.json"), key=lambda p: p.stat().st_mtime_ns).read_text()
    web = bee / "artifacts/WebGL"
    key = "UnityEngine.UIElementsModule"
    cpp = web / "il2cppOutput/cpp/Il2CppCodeRegistration.cpp"
    settings = (receiver / "ProjectSettings/ProjectSettings.asset").read_text()
    lock = load(receiver / "Packages/packages-lock.json")["dependencies"]
    assemblies = web / "ManagedStripped"
    if not (assemblies / "UnityEngine.UI.dll").is_file():
        raise ValueError("未找到 UGUI 的 WebGL 裁剪结果")
    facts = dict(
        sizeFlags=("-Oz" in dag and "-flto" in dag),
        toolkitPackage="com.unity.modules.uielements" in lock,
        toolkitAssembly=(assemblies / (key + ".dll")).exists(),
        toolkitRegistered="g_UnityEngine_UIElementsModule_CodeGenModule" in cpp.read_text(),
        splashOff=all(f"  m_ShowUnitySplash{key}: 0" in settings for key in ("Logo", "Screen")),
        splashBytes={},
    )
    for t in plan["tiers"]:
        with (tiers / t["id"] / "packed.tsv").open() as stream:
            rows = csv.reader(stream, delimiter="\t")
            facts["splashBytes"][t["id"]] = sum(
                int(r[3]) for r in rows if len(r) == 4 and "Splash Screen Unity Logo" in r[1]
            )
    if not facts["sizeFlags"]:
        raise ValueError("未检测到 WebGL -Oz 和 -flto 编译参数")
    if opts.get("uguiOnly") and any(facts[k] for k in ("toolkitPackage", "toolkitAssembly", "toolkitRegistered")):
        raise ValueError("UI Toolkit 仍被引入，请检查传递依赖和 IL2CPP 注册表")
    if opts.get("skipSplash") and (not facts["splashOff"] or any(facts["splashBytes"].values())):
        raise ValueError("WebGL 启动画面设置未生效")
    return facts


def stream_offsets(file, decoded_size):
    script = Path(__file__).with_name("stream_offsets.cjs")
    marks = json.loads(subprocess.check_output([node_runtime(), script, file], timeout=45))
    if (len(marks) != 65 or marks[0] != 0 or marks[-1] != decoded_size or
            any(type(v) != int for v in marks) or sorted(marks) != marks):
        raise ValueError("流式下载计量与文件不符 " + file.name)
    return marks


def require(ok, message):
    if not ok:
        raise ValueError(message)


def textures(data, expected, audit, *, motion_asset=None):
    import UnityPy
    from UnityPy.enums import TextureFormat

    require(data[:16] == b"UnityWebData1.0\0", "WebGL 数据头不符")
    pos = 20
    native = None
    while pos < struct.unpack_from("<I", data, 16)[0]:
        start, n, size = struct.unpack_from("<III", data, pos)
        key = data[pos + 12 : pos + 12 + size].decode()
        if key == "data.unity3d":
            native = data[start : start + n]
        elif key.endswith("global-metadata.dat"):
            audit["metadataBytes"] = n
        pos += 12 + size
    require(native is not None, "找不到 data.unity3d")
    env = UnityPy.load(native)
    seen = {}
    hashes = {}
    audit["otherTextures"] = []
    for obj in env.objects:
        if obj.type.name == "TextAsset":
            asset = obj.read()
            if asset.m_Name == motion_asset:
                require("embeddedStrokes" not in audit, "存在重复的 motion asset")
                direction = json.loads(asset.m_Script).get("direction") or {}
                audit["embeddedStrokes"] = len(direction.get("strokes", []))
        if obj.type.name != "Texture2D":
            continue
        tex = obj.read()
        role = tex.m_Name
        if tex.m_CompleteImageSize and tex.image_data:
            digest = hashlib.sha256(tex.image_data).hexdigest()
            hashes.setdefault(digest, []).append(role)
        if role not in expected:
            if tex.m_CompleteImageSize:
                audit["otherTextures"].append(dict(name=role, bytes=tex.m_CompleteImageSize))
            continue
        im = expected[role]
        actual = TextureFormat(tex.m_TextureFormat).name
        if "ASTC_RGB" in actual:
            actual = "ASTC_" + actual.split("_")[-1]
        require(role not in seen and tex.m_CompleteImageSize > 0, "重复或空贴图 " + role)
        require(
            [tex.m_Width, tex.m_Height, actual] == [im["width"], im["height"], im["format"]],
            "包内尺寸或格式不符 " + role,
        )
        seen[role] = dict(**im, bytes=tex.m_CompleteImageSize)
    require(set(seen) == set(expected) and seen, "包内缺少贴图")
    audit["duplicatePayloads"] = [names for names in hashes.values() if len(names) > 1]
    return seen


def inspect_tier(root, version, shots, *, motion_asset=None, frozen_marker="[WebReview] frozen", viewport=(1280, 720)):
    from PIL import Image
    name = version["id"]
    qa = load(shots / (name + ".json"))
    require(qa["ready"] == "true" and [qa["width"], qa["height"]] == list(viewport), "画布没有就绪")
    require(all(status == 200 for status, _ in qa["requests"]), "请求失败")
    expected = {Path(version["urls"][f["role"]]).name: f["final"] for f in version["files"]}
    require(
        len(qa["assets"]) == len(expected) == 4 and {f: s for f, s, _ in qa["assets"]} == expected,
        "冷启动实际请求与清单不符",
    )
    require(qa["html"] + sum(expected.values()) == version["cold"], "页面和首包字节不符")
    logs = (shots / (name + ".log")).read_text()
    require(
        frozen_marker in logs
        and "Exception:" not in logs
        and not any(l.startswith(("error ", "ERROR ", "FAILED ")) for l in logs.splitlines()),
        "浏览器异常",
    )
    data = None
    for f in version["files"]:
        file = root / "Site" / version["urls"][f["role"]]
        require(
            file.resolve().parent == (root / "Site/Build").resolve() and hashlib.sha256(file.read_bytes()).hexdigest() == f["sha"],
            "内容摘要不符",
        )
        if f["role"].endswith(".gz"):
            encoding = f.get("encoding", "gzip")
            require(encoding in ("br", "gzip") and file.suffix == (".br" if encoding == "br" else ".gz"),
                    "压缩类型和资源名不符")
            raw = brotli(file.read_bytes(), decode=True) if encoding == "br" else gzip.decompress(file.read_bytes())
            require(hashlib.sha256(raw).hexdigest() == f["decodedSha"], "压缩文件还原不符")
            require(len(raw) == f.get("decodedBytes", len(raw)), "解压字节不符")
            if f["role"] == "data.gz":
                data = raw
    version["contentAudit"] = {}
    images = textures(data, version["images"], version["contentAudit"], motion_asset=motion_asset)
    version.update(textureBytes=sum(v["bytes"] for v in images.values()), network=qa, images=images)
    screen = shots / (name + ".png")
    with Image.open(screen) as p:
        require(p.size == tuple(viewport), "截屏尺寸不符")
    return dict(
        id=name,
        files={k: "../Site/" + v for k, v in version["urls"].items() if k.endswith(".gz")},
        frames={"ready": name + "/screen.png"},
    )


def settings(text, options, width, height):
    """Adjust only reviewed properties in a disposable receiver."""
    overrides = dict(
        webGLMaximumMemorySize=512,
        webGLMemoryGrowthMode=1,
        webGLWebAssemblyTable=1,
        defaultScreenWidthWeb=width,
        defaultScreenHeightWeb=height,
    )
    if options.get("skipSplash") is True:
        overrides.update(m_ShowUnitySplashScreen=0, m_ShowUnitySplashLogo=0)
    for k, n in overrides.items():
        text, count = re.subn(f"(?m)^  {k}: [0-9]+$", f"  {k}: {n}", text)
        if count != 1:
            raise ValueError("缺少 Unity 设置 " + k)
    return text


def build_files(build, media, scratch, memo, roles, recompress, choose_transport):
    """Write one verified representation per distinct payload across the requested tiers."""
    dest = media.parent
    details = []
    urls = {}
    for role in roles:
        raw = (build / ("WebGL." + role)).read_bytes()
        unpacked = gzip.decompress(raw) if role.endswith(".gz") else raw
        sha = hashlib.sha256(unpacked).hexdigest()
        key = (sha, role)
        if key not in memo:
            with tempfile.TemporaryDirectory(dir=scratch) as work:
                result = recompress(raw, Path(work)) if role.endswith(".gz") else raw
            gzip_size = len(result) if role.endswith(".gz") else None
            extension, result = choose_transport(role, unpacked, result)
            path = media / (sha[:18] + "." + extension)
            path.write_bytes(result)
            memo[key] = (path, gzip_size)
        path, gzip_size = memo[key]
        urls[role] = path.relative_to(dest).as_posix()
        details.append(
            dict(
                role=role, raw=len(raw), final=path.stat().st_size, decodedBytes=len(unpacked),
                decodedSha=sha, sha=hashlib.sha256(path.read_bytes()).hexdigest(), gzipBytes=gzip_size,
                encoding={".gz": "gzip", ".br": "br"}.get(path.suffix, "identity")
            )
        )
    return urls, details


def metrics(a, b, boxes, policy, design=(1600, 900)):
    import numpy as np
    """Thresholds use 8-bit channel values and squared RGB gradients on identical replay frames."""
    if a.shape != b.shape or a.ndim != 3 or min(a.shape[:2]) < 16:
        raise ValueError("实机对照尺寸不一致")

    def energy(x):
        return float(np.mean(np.diff(x, axis=0) ** 2) + np.mean(np.diff(x, axis=1) ** 2))

    sy, sx = a.shape[0] / design[1], a.shape[1] / design[0]
    result = {}
    for key, (x, y, w, h) in boxes.items():
        roi = np.s_[round(sy * y) : round(sy * (y + h)), round(sx * x) : round(sx * (x + w))]
        left, right = a[roi].astype(np.float32), b[roi].astype(np.float32)
        if min(left.shape[:2]) < 2:
            raise ValueError("实机对照区域无效 " + key)
        delta = float(np.abs(left - right).mean())
        ratio = (energy(right) + 1) / (energy(left) + 1)
        limit, floor = policy[key.split("-")[0]]
        result[key] = {
            "mae": round(delta, 5),
            "edgeRatio": round(ratio, 5),
            "ok": delta <= limit and floor <= ratio <= 1 / floor,
        }
    return result


def select_tiers(profile, default="lite"):
    settings = dict(profile)
    if profile.get("selectable") is not True:
        settings["tiers"] = [tier for tier in profile["tiers"] if tier["id"] == default]
    return settings
