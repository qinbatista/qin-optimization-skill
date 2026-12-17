"""Plan texture changes, apply selected game-owned PNG reductions and check a fresh Unity review."""

import argparse
from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile

from PIL import Image, ImageChops

import audit_assets as audit
import player_assets
from texture_budget import attach, pair


def load_report(file, current=True):
    report = audit.read(file)
    root = Path(report["project"]).resolve(strict=True)
    if report["schema"] != "unity-asset-audit/1" or report.get("scene"):
        raise ValueError("Use a whole-project Unity audit")
    if current and report["sourceInputsFingerprint"] != player_assets.source_fingerprint(root, direct=True):
        raise ValueError("Project inputs changed. Capture a fresh review.")
    return root, report


def scene_index(view, scene):
    names = view["scenes"] + view.get("addressableScenes", [])
    matches = [i for i, name in enumerate(names) if scene in (name, Path(name).stem)]
    if len(matches) != 1:
        raise ValueError(f"Select one exact scene or Unity path: {scene}")
    return matches[0], names[matches[0]]


def scene_files(file, report, scene):
    """Verify the saved picker, including package inputs absent from the Assets scan."""
    if report.get("playerStatus") != "current":
        raise ValueError("Require a complete local scene inventory")
    page = file.with_name("index.html").read_text("utf-8")
    payload = page.partition('<script type="application/json" id="data">')[2]
    view = json.loads(payload.partition("</script>")[0])
    if not (view.get("platformReview") or view.get("sceneOnly")) or any(
            view[k] != report["player"][k] for k in
            ("capturedAt", "target", "sceneGuids", "scenes", "addressableScenes")):
        raise ValueError("Gallery and audit are from different captures")
    i, name = scene_index(view, scene)
    sizes = {p: r["bytes"] for p, r in audit.unique(view["assets"]).items() if i in r["sceneIndices"]}
    sources = {p: r["bytes"] for p, r in audit.unique(report["rows"]).items() if i in r["sceneIndices"]}
    if not sizes or {p: n for p, n in sizes.items() if p.startswith("Assets/")} != sources:
        raise ValueError("Saved scene input sizes differ from the audit")
    guid = view["sceneGuids"][i]
    if not guid:
        raise ValueError("Cannot reconcile a scene without its GUID")
    return name, guid, sizes


def compare(before, after, scene):
    root, old = load_report(before, current=False)
    project, new = load_report(after)
    name, guid, left = scene_files(before, old, scene)
    new_name, new_guid, right = scene_files(after, new, scene)
    if (root, name, guid, old["target"]) != (project, new_name, new_guid, new["target"]):
        raise ValueError("Compare the same project, target and scene identity")
    delta = [{"path": p, "before": left.get(p), "after": right.get(p)}
             for p in sorted(left.keys() | right.keys()) if left.get(p) != right.get(p)]
    def total(items, png=False):
        return sum(v for k, v in items.items() if not png or k.lower().endswith(".png"))
    return dict(scene=name, target=new["target"], beforeBytes=total(left), afterBytes=total(right),
                sourceBytesSaved=total(left) - total(right), pngBytesSaved=total(left, True) - total(right, True),
                beforePaths=len(left), afterPaths=len(right), changes=delta)


def triage(row):
    # Keep source routes, sampled pixels and a completed replacement distinct.
    info = row.get("textureReview", {})
    if info.get("action") in ("resized", "shared", "preserve", "development"):
        return info["action"], info["proof"]
    if info.get("editor"):
        return "authoring", "Check the runtime derivative independently."
    if row["decision"] in ("retire", "exclude"):
        return row["decision"], row["reason"]
    if row.get("observedMaxPixels"):
        return "measure-peak", "Sampled a draw. Check zoom, coverage and uncropped size."
    if info.get("group"):
        return "check-duplicate", "Compare import settings, use and lifetimes before merging."
    if not row.get("incoming") and not row.get("literalHints"):
        return "trace-owner", "Check dynamic loads, retained sources and fallback consumers."
    return "trace-draw", "Resolve the winning binding and visibility on each reachable page."


def plan(report, scene=None, template=False, packed=False):
    if packed and (report.get("playerStatus") != "current" or not report.get("player")):
        raise ValueError("Use a current whole-project Player review for --packed")
    index = scene_index(report["player"], scene)[0] if scene else None
    rows = []
    for row in report["rows"]:
        if packed and not row["packedBy"]:
            continue
        if "width" not in row["image"] or index is not None and index not in row["sceneIndices"]:
            continue
        review = row.get("textureReview", {})
        budget = review.get("budget", {})
        if template:
            rows.append(dict(path=row["path"], guid=row["guid"], role="review", complete=False,
                             coverage="", uses=[], sampledPixels=row.get("observedMaxPixels"),
                             incoming=row.get("incoming", []), literalHints=row.get("literalHints", [])))
            continue
        action, reason = triage(row)
        rows.append(dict(path=row["path"], guid=row["guid"], bytes=row["bytes"],
                         size=[row["image"]["width"], row["image"]["height"]],
                         decision=budget.get("decision", action), target=budget.get("target"),
                         reason=budget.get("reason", reason), dependency=row["decision"],
                         alphaBounds=row["image"].get("alphaBounds"), sampledPixels=row.get("observedMaxPixels"),
                         imported=[row["unity"].get(k) for k in ("width", "height")],
                         references=row.get("incoming", []), literalHints=row.get("literalHints", []),
                         packedBy=row["packedBy"], sceneIndices=row["sceneIndices"], duplicateGroup=review.get("group"),
                         peakCell=budget.get("peakCell"), unresolved=budget.get("unresolved", [])))
    if template:
        return dict(schema="unity-texture-bounds/1", target=report["target"],
                    sourceInputsFingerprint=report["sourceInputsFingerprint"], rows=rows)
    rows.sort(key=lambda x: (-x["bytes"], x["path"]))
    return dict(sourceInputsFingerprint=report["sourceInputsFingerprint"], target=report["target"],
                counts=Counter(r["decision"] for r in rows), rows=rows,
                sourceBytes=sum(r["bytes"] for r in rows), shared=sum(len(r["sceneIndices"]) > 1 for r in rows),
                withoutScene=sum(not r["sceneIndices"] for r in rows))


def plain_art(file, row, bounds):
    """Defer geometry, data maps, custom imports and authored source masters to the game owner."""
    parts = Path(row["path"])
    if (parts.suffix.lower() != ".png" or parts.parts[0] != "Assets"
            or set(p.casefold() for p in parts.parts) & audit.PROTECTED):
        raise ValueError(f"Require a game-owned runtime PNG: {parts}")
    meta = file.with_suffix(file.suffix + ".meta")
    body = meta.read_text("utf-8-sig")
    if (not re.search(r"^guid: " + re.escape(row["guid"]) + "$", body, re.M)
            or not re.search(r"^TextureImporter:$", body, re.M)):
        raise ValueError(f"Texture importer or GUID changed: {parts}")
    required = {"textureType": 0, "spriteMode": 0, "isReadable": 0, "nPOTScale": 0, "sRGBTexture": 1}
    for key, value in required.items():
        if not re.search(rf"^ +{key}: {value}$", body, re.M):
            raise ValueError(f"Use the project importer workflow for {parts} ({key})")
    if re.search(r"^ +(?:enableMipMap|convertToNormalMap|grayScaleToAlpha): 1$|^ +textureShape: (?!1$)", body, re.M):
        raise ValueError(f"Review custom sampling before resizing {parts}")
    if bounds.get("role") != ("illustration" if bounds.get("grid", [1, 1]) == [1, 1] else "flipbook"):
        raise ValueError("Confirm a runtime illustration or a regular independent-cell flipbook")
    return audit.digest(meta)


def encode(file, target, grid, rgb_error=0):
    """Resize independent frames separately. Leave specialized PNG chunks with their authoring tool."""
    raw = file.read_bytes()
    if raw[:8] != b"\x89PNG\r\n\x1a\n" or raw[24:26] not in (b"\x08\x02", b"\x08\x06"):
        raise ValueError(f"Require an 8-bit RGB or RGBA PNG: {file.name}")
    offset = 8
    while offset < len(raw):
        if raw[offset + 4:offset + 8] not in (b"IHDR", b"IDAT", b"IEND"):
            raise ValueError(f"Use a metadata-preserving encoder for {file.name}")
        offset += int.from_bytes(raw[offset:offset + 4], "big") + 12
    with Image.open(BytesIO(raw)) as src:
        if offset != len(raw) or src.width * src.height > 32_000_000 or src.n_frames != 1:
            raise ValueError(f"Unsupported PNG layout for {file.name}")
        if any(n % count or t % count for n, t, count in zip(src.size, target, grid)):
            raise ValueError("The source and target must contain whole cells")
        if any(a > b for a, b in zip(target, src.size)):
            raise ValueError("Never enlarge a source")
        if list(src.size) == target:
            result = src
        else:
            result = Image.new(src.mode, tuple(target))
            w, h = src.width // grid[0], src.height // grid[1]
            tw, th = target[0] // grid[0], target[1] // grid[1]
            for y in range(grid[1]):
                for x in range(grid[0]):
                    frame = src.crop((x*w, y*h, (x+1)*w, (y+1)*h))
                    scaled = frame.resize((tw, th), Image.Resampling.LANCZOS)
                    if frame.mode == "RGBA" and bool(frame.getbbox()) != bool(scaled.getbbox()):
                        raise ValueError(f"Frame coverage changed at {x},{y}")
                    result.paste(scaled, (x*tw, y*th))
        if rgb_error:
            if rgb_error not in (1, 2):
                raise ValueError("Use at most two RGB levels")
            step = 2 * rgb_error + 1
            table = [min(255, (n + rgb_error) // step * step) for n in range(256)]
            rounded = result.point(table * 3 + (list(range(256)) if result.mode == "RGBA" else []))
            errors = ImageChops.difference(result, rounded).getextrema()
            if any(hi > (rgb_error if i < 3 else 0) for i, (_, hi) in enumerate(errors)):
                raise ValueError("Exceeded the declared RGB or alpha budget")
            result = rounded
        output = BytesIO()
        result.save(output, format="PNG", optimize=True)
        with Image.open(BytesIO(output.getvalue())) as decoded:
            if decoded.mode != src.mode or ImageChops.difference(result, decoded).getbbox(alpha_only=False):
                raise ValueError("The encoded PNG changed samples")
    return output.getvalue()


def safe_run(project, work):
    run = work.absolute()
    if (run.parent != project / "Cache" or not run.name.startswith("temp-") or not run.is_dir()
            or run.resolve() != run or subprocess.run(["git", "-C", str(project), "check-ignore", "-q", "--", str(run)],
                                                       **audit.hidden_process_options()).returncode != 0
            or audit.git(project, "ls-files", "--", "Cache")):
        raise ValueError("Use a fresh ignored project Cache/temp-* run")
    return run


def apply(project, report, records, paths, work, lossless=False, rgb_error=0):
    """Recompute every bound before writing. No paths or dimensions are taken from a saved plan."""
    run = safe_run(project, work)
    if lossless and rgb_error:
        raise ValueError("Lossless mode must preserve every sample")
    if not paths or len(set(paths)) != len(paths):
        raise ValueError("List each exact path to replace once")
    audit_rows = audit.unique(report["rows"])
    receipt = dict(schema="unity-texture-delivery/1", project=str(project), target=report["target"],
                   sourceInputsFingerprint=report["sourceInputsFingerprint"], rows=[], unchanged=[])
    with tempfile.TemporaryDirectory(dir=run) as folder:
        staged = {}
        for path in paths:
            row = audit_rows[path]
            record = records[path]
            result = row["textureReview"]["budget"]
            if result["decision"] != "resize" and not (lossless and result["decision"] == "preserve"):
                raise ValueError(f"Unresolved or ineligible resize for {path}")
            audit.preflight(project, row, None, pair_only=True)
            file = project / path
            meta = plain_art(file, row, record)
            original = [row["image"][k] for k in ("width", "height")]
            with Image.open(file) as check:
                if list(check.size) != original or file.stat().st_size != row["bytes"]:
                    raise ValueError(f"Audit dimensions or file size differ from disk: {path}")
            target = original if lossless else result["target"]
            data = encode(file, target, result["grid"], rgb_error)
            if len(data) >= row["bytes"]:
                receipt["unchanged"].append(path)
                continue
            candidate = Path(folder) / str(len(staged))
            candidate.write_bytes(data)
            candidate.chmod(stat.S_IMODE(file.stat().st_mode))
            staged[path] = candidate
            receipt["rows"].append(dict(path=path, guid=row["guid"], meta=meta, beforeSha256=row["sha256"],
                                        sha256=sha256(data).hexdigest(), before=original + [row["bytes"]],
                                        size=target, bytes=len(data), rgbErrorLimit=rgb_error, grid=result["grid"], peakCell=result["peakCell"]))
        if report["sourceInputsFingerprint"] != player_assets.source_fingerprint(project, direct=True):
            raise ValueError("Unity inputs changed while preparing PNGs")
        installed = []
        try:
            for change in receipt["rows"]:
                path = change["path"]
                file = project / path
                audit.preflight(project, audit_rows[path], None, pair_only=True)
                if plain_art(file, audit_rows[path], records[path]) != change["meta"]:
                    raise ValueError(f"Importer changed for {path}")
                os.replace(staged[path], file)
                installed.append(change)
                if audit.digest(file) != change["sha256"]:
                    raise ValueError(f"Replacement readback failed for {path}")
        except BaseException:
            for change in reversed(installed):
                path = change["path"]
                candidate = staged[path]
                source = audit.git(project, "cat-file", "blob", "HEAD:./" + path)
                if (sha256(source).hexdigest() == change["beforeSha256"]
                        and audit.digest(project / path) == change["sha256"]):
                    candidate.write_bytes(source)
                    candidate.chmod(stat.S_IMODE((project / path).stat().st_mode))
                    os.replace(candidate, project / path)
            raise
    return receipt


def verify(project, report, receipt, probe):
    """File replacement alone does not establish native import size or visual acceptance."""
    if (receipt["schema"] != "unity-texture-delivery/1" or receipt["project"] != str(project)
            or receipt["target"] != report["target"] or not receipt["rows"]
            or receipt["sourceInputsFingerprint"] == report["sourceInputsFingerprint"]
            or probe["schema"] != "unity-asset-probe/1" or probe["project"] != str(project)
            or probe["target"] != report["target"]
            or probe["sourceInputsFingerprint"] != report["sourceInputsFingerprint"]):
        raise ValueError("Require a new same-target review and matching native import probe")
    rows = audit.unique(report["rows"])
    native = audit.unique(probe["rows"])
    verified = []
    for path, change in audit.unique(receipt["rows"]).items():
        item, imported = rows[path], native[path]
        grid = pair(change["grid"], "grid", integral=True)
        peak = pair(change["peakCell"], "frame peak", integral=True)
        size = [imported["width"], imported["height"]]
        resized = change["size"] != change["before"][:2]
        if (change["guid"] != item["guid"] or change["guid"] != imported["guid"]
                or audit.digest(project / (path + ".meta")) != change["meta"]
                or change["sha256"] != item["sha256"] or audit.digest(project / path) != change["sha256"]
                or item["bytes"] != change["bytes"] or item["bytes"] >= change["before"][2]
                or change["size"] != [item["image"]["width"], item["image"]["height"]]
                or any(n <= 0 or n % count or (resized and n // count < need) for n, count, need in zip(size, grid, peak))):
            raise ValueError(f"Check current import, pixel budget, identity and delivery for {path}")
        verified.append(dict(path=path, native=size, savedBytes=change["before"][2]-item["bytes"]))
    return dict(verifiedImports=verified, sourceBytesSaved=sum(r["savedBytes"] for r in verified),
                remaining="Replay the same visual states, transitions and largest zoom.")


def verify_native(project, report, probe, before=None):
    """Prove exact PNG-to-import equality for the entire selected set, including transparent pixels."""
    if (probe.get("schema") != "unity-asset-probe/1" or probe["project"] != str(project)
            or not probe["target"] or probe["target"] != report["target"]
            or report.get("player", {}).get("editorVersion", probe["version"]) != probe["version"]
            or probe["sourceInputsFingerprint"] != report["sourceInputsFingerprint"] or not probe["rows"]):
        raise ValueError("Require a current native probe for this project and target")
    native = audit.unique(probe["rows"])
    rows = audit.unique(report["rows"])
    if before is not None:
        baseline = audit.unique(before["rows"])
        if (any(before[k] != probe[k] for k in ("schema", "project", "target", "version"))
                or not before["sourceInputsFingerprint"] or baseline.keys() != native.keys()):
            raise ValueError("Use matching baseline and current probes for the same paths and Editor")
    verified = []
    for path, imported in native.items():
        source = project / audit.exact_path(path)
        item = rows[path]
        size = [imported["width"], imported["height"]]
        digest = imported.get("nativeRgbaSha256")
        if (not path.startswith("Assets/") or source.suffix.lower() != ".png"
                or source.resolve(strict=True) != source or not item["guid"] or item["guid"] != imported["guid"]
                or imported["format"] != "RGBA32" or imported["mips"] != 1 or not digest
                or size != [item["image"]["width"], item["image"]["height"]]
                or audit.digest(source) != item["sha256"]):
            raise ValueError(f"Require matching PNG identity, size and single-mip RGBA32 evidence for {path}")
        if before is not None and any(baseline[path][k] != imported[k] for k in
                                      ("guid", "format", "mips", "width", "height", "nativeRgbaSha256")):
            raise ValueError(f"Baseline import differs for {path}")
        with Image.open(source) as png:
            if png.format != "PNG" or getattr(png, "n_frames", 1) != 1 or list(png.size) != size:
                raise ValueError(f"Expected one matching PNG canvas for {path}")
            raw = png.convert("RGBA").tobytes("raw", "RGBA", 0, -1)
            if sha256(raw).hexdigest() != digest:
                raise ValueError(f"Unity RGBA pixels differ for {path}")
        verified.append(dict(path=path, guid=item["guid"], size=size, nativeRgbaSha256=digest))
    if player_assets.source_fingerprint(project, direct=True) != report["sourceInputsFingerprint"]:
        raise ValueError("Inputs changed during the native comparison.")
    return dict(target=probe["target"], verified=len(verified), comparedBaseline=before is not None, rows=verified)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for mode in ("plan", "apply", "verify", "verify-native", "compare"):
        cmd = sub.add_parser(mode)
        cmd.add_argument("--audit", type=Path, required=True, help="Current audit.json")
        if mode in ("plan", "apply"):
            cmd.add_argument("--bounds", type=Path, required=mode == "apply")
        if mode == "plan":
            cmd.add_argument("--packed", action="store_true", help="All Player images, including those with no scene")
            cmd.add_argument("--template", action="store_true", help="Seed the measurements file from the inventory")
        if mode in ("plan", "compare"):
            cmd.add_argument("--scene", required=mode == "compare")
        if mode == "apply":
            cmd.add_argument("--project", type=Path, required=True)
            cmd.add_argument("--work", type=Path, required=True)
            cmd.add_argument("--path", action="append", required=True)
            quality = cmd.add_mutually_exclusive_group()
            quality.add_argument("--rgb-error", choices=(1, 2), type=int, default=0,
                                 help="Explicitly permit bounded RGB rounding after resampling")
            quality.add_argument("--lossless", action="store_true", help="Keep dimensions and all decoded samples")
        if mode == "verify":
            cmd.add_argument("--receipt", type=Path, required=True)
            cmd.add_argument("--probe", type=Path, required=True)
        if mode == "verify-native":
            cmd.add_argument("--probe", type=Path, required=True)
            cmd.add_argument("--before", type=Path, help="Optional baseline probe for native pixel equality")
        if mode == "compare":
            cmd.add_argument("--before", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.action == "compare":
            result = compare(args.before, args.audit, args.scene)
        else:
            project, report = load_report(args.audit)
            if args.action == "verify-native":
                result = verify_native(project, report, audit.read(args.probe), audit.read(args.before))
            elif args.action == "verify":
                result = verify(project, report, audit.read(args.receipt), audit.read(args.probe))
            else:
                records = attach(report, audit.read(args.bounds)) if args.bounds else {}
                if args.action == "plan":
                    result = plan(report, args.scene, args.template, args.packed)
                else:
                    if args.project.resolve(strict=True) != project:
                        raise ValueError("The review belongs to a different Unity project")
                    result = apply(project, report, records, args.path, args.work, args.lossless, args.rgb_error)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, TypeError, ValueError, KeyError, IndexError, OverflowError, subprocess.SubprocessError) as exc:
        parser.exit(2, f"Texture optimization stopped: {exc}\n")


if __name__ == "__main__":
    main()
