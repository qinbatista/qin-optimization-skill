"""Plan texture imports and check the actual contents of standalone delivery packages."""
import hashlib
import json
from pathlib import Path
import re
import subprocess


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def texture_meta(template, guid, limit, mipmaps=False):
    if not re.fullmatch(r"[0-9a-f]{32}", guid) or limit not in (32, 64, 128, 256, 512, 1024, 2048, 4096, 8192):
        raise ValueError("Invalid texture identity or import limit")
    template = re.sub(r"(?m)^guid: .*", "guid: "+guid, template)
    template = re.sub(r"maxTextureSize: [0-9]+", f"maxTextureSize: {limit}", template)
    if mipmaps:
        template = template.replace("enableMipMap: 0", "enableMipMap: 1")
    template = re.sub(r"alphaIsTransparency: [01]", "alphaIsTransparency: 1", template)
    return template.encode("utf-8")


def candidates(game, review, folder, allowed, has_filter, can_trim, strip_tag, alpha_tag):
    """Return reversible proposals. Never alter source pixels or existing imports."""
    import numpy as np
    from PIL import Image
    alpha, bg, rows = {}, {}, []
    for im in sorted(review["images"], key=lambda x: -(x["packedBytes"] or 0)):
        path = Path(im["path"])
        name = path.stem
        row = dict(
            id=name,
            path=str(path),
            sourceBytes=im["sourceBytes"],
            packedBytes=im["packedBytes"],
            action="保留独立图层，核实动态引用",
        )
        rows.append(row)
        if path.parent != folder or name not in allowed or path.suffix != ".png" or not im["packedBytes"]:
            continue
        meta = Path(str(path) + ".meta")
        s = (game / meta).read_text()
        if (
            "overridden: 1" in s
            or not re.search(r"(?m)^  userData: *$", s)
            or not all(
                t in s for t in ("textureType: 0", "enableMipMap: 0", "wrapU: 1", "wrapV: 1", "filterMode: 1")
            )
        ):
            row["action"] = "保留现有配置或已优化的导入设置"
            continue
        with Image.open(game / path) as src:
            w, h = src.size
            channel = np.asarray(src.getchannel("A")) if "A" in src.getbands() else None
        row["size"] = [w, h]
        row["emptyPercent"] = 0 if channel is None else round(float((channel <= 1).mean()) * 100, 2)
        if name == "background":
            # Background is the only discretionary resolution change. No cascading 1024 -> 512.
            if (
                max(w, h) > 1280
                and im["packedBytes"] >= 3000000
                and set(re.findall(r"maxTextureSize: ([0-9]+)", s)) == {"2048"}
                and not row["emptyPercent"]
            ):
                bg[str(meta)] = s.replace("maxTextureSize: 2048", "maxTextureSize: 1024")
                row["action"] = "试验远景 1024，单独复验前景细节"
            else:
                row["action"] = "保留远景的当前精度"
            continue
        if not has_filter or row["emptyPercent"] < 5:
            row["action"] = "保留精度，透明区很少或导入器不匹配"
            continue
        trim = (
            name == "hud"
            and can_trim
            and w >= 2 * h
            and h >= 128
            and channel[: h // 4 + 6].max() <= 1
            and channel[-(h // 4 + 6) :].max() <= 1
        )
        tag = strip_tag if trim else alpha_tag
        row["action"] = "试裁上下透明边并对齐法线" if trim else "保留采样精度，清理不可见颜色"
        alpha[str(meta)] = re.sub(r"(?m)^  userData: *$", "  userData: " + tag, s)
    choices = []
    if bg:
        choices.append(("背景与透明区" if alpha else "背景", {**alpha, **bg}))
    if alpha:
        choices.append(("仅透明区", alpha))
    if any(strip_tag in s for s in alpha.values()):
        choices.append(
            ("保留底栏尺寸", {k: s.replace(strip_tag, alpha_tag) for k, s in alpha.items()})
        )
    return rows, choices


def benefits(before, after):
    return (
        all(before[k] == after[k] for k in ("imageSourceBytes", "imageCount"))
        and all(
            after[k] <= before[k] for k in ("normalBytes", "streamBytes", "remoteBytes", "imagePackedBytes")
        )
        and after["zipBytes"] < before["zipBytes"]
        and after["compressedStreamBytes"] < before["compressedStreamBytes"]
        and after["deliveryBytes"] < before["deliveryBytes"]
        and after["fingerprint"] != before["fingerprint"]
    )


def verify_log(text, destination):
    plan = load(destination / 'data-saver.json')
    lines = [line for line in text.splitlines() if line.startswith('[Data Saver] Assets/')]
    for item in plan['imports']:
        matches = [s for s in lines if s.startswith('[Data Saver] ' + item['path'] + ' ')]
        if len(matches) != 1 or not matches[0].endswith(' ' + item['format']):
            raise ValueError('原生包贴图导入不符合省流量规则 ' + item['path'])
    plan['results'] = lines
    save(destination / 'data-saver.json', plan)


def archive(destination):
    """Package a signed application without the comparison fixtures or source images."""
    import zipfile
    app, = destination.glob("*.app")
    plan = load(destination / "data-saver.json")
    if plan["defaultTier"] != "lite" or len(plan["imports"]) != len(plan["results"]):
        raise ValueError("省流量导入记录不完整")
    path = destination / "Player-Mac.zip"
    subprocess.run(["codesign", "--verify", "--deep", "--strict", app], check=True)
    subprocess.run(["ditto", "-c", "-k", "--zlibCompressionLevel", "9", "--keepParent",
                    "--sequesterRsrc", app, path], check=True)
    with zipfile.ZipFile(path) as z:
        if z.testzip():
            raise ValueError("Mac 省流量包校验失败")
        if plan["imports"]:
            stream, = [m for m in z.infolist() if m.filename.endswith("/Data/resources.assets.resS")]
            plan.update(streamBytes=stream.file_size, compressedStreamBytes=stream.compress_size)
    plan.update(zipBytes=path.stat().st_size, zipSha=hashlib.sha256(path.read_bytes()).hexdigest())
    save(destination / "data-saver.json", plan)
    return path, plan
