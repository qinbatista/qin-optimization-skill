"""Prepare a tagged uGUI replay or check the native captures and matched bundles."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil

from PIL import Image, ImageChops, ImageColor

from compact_ui import compact, gradient_strip, read_png, shrink_sliced_band

HERE = Path(__file__).resolve().parent
ART = HERE.parent / "assets"
SIZES = (80, 96, 110)
TINTS = ("#108778", "#5854b0", "#a34266")
FACES = ("fox.png", "owl.png")


def layer(name, kind="Simple", tint="#ffffff", side=0, border=(0, 0, 0, 0)):
    return dict(file=name, type=kind, tint=tint, side=side, border=border)


def demo(folder):
    """Bake independent full-size references and supply uGUI with only the four parts."""
    frame = read_png(ART / "frame.png")
    back = read_png(ART / "back.png")
    rim, border = compact(frame, "slice")
    tile, _ = compact(back, "tile")
    rim.save(folder / "rim.png", optimize=True)
    tile.save(folder / "tile.png", optimize=True)
    for face in FACES:
        shutil.copyfile(ART / face, folder / face)
    samples = []
    for side in SIZES:
        for tint in TINTS:
            for face in FACES:
                # Tiled Image starts at bottom left. Match its phase at a partial last row.
                base = Image.new("RGBA", (side, side), "white")
                dye = ImageColor.getrgb(tint)
                for y in range(1, side - 1):
                    for x in range(1, side - 1):
                        value = back.getpixel((x % back.width, (y - side) % back.height))[0]
                        base.putpixel((x, y), tuple(round(c * value / 255) for c in dye) + (255,))
                offset = (side - 64) // 2
                base.alpha_composite(read_png(ART / face), (offset, offset))
                name = f"flat-{len(samples)}.png"
                base.save(folder / name, optimize=True)
                parts = [layer("tile.png", "Tiled", tint), layer(face, side=64),
                         layer("rim.png", "Sliced", border=border)]
                samples.append(dict(width=side, height=side, original=layer(name), parts=parts))
    return samples


def gradient_sample(folder, name, part, max_error=0):
    source, proposed = read_png(folder / name), read_png(folder / part)
    line, info = gradient_strip(source, max_error)
    if line.size != proposed.size or line.tobytes() != proposed.tobytes():
        raise ValueError("gradient line changed since extraction")
    width, height = source.size
    target = layer(part)
    target["repeatAxis"] = "U" if line.width == 1 else "V"
    return dict(width=width, height=height, original=layer(name), parts=[target],
                sourceHash=digest(folder / name), partHash=digest(folder / part), **info)


def gradient_example(folder):
    name = "gradient.png"
    shutil.copyfile(ART / name, folder / name)
    line, _ = gradient_strip(read_png(folder / name))
    line.save(folder / "column.png", optimize=True)
    return [gradient_sample(folder, name, "column.png")]


def from_plan(folder, plan, halves):
    """Use copies of full, single-sprite PNGs and their own importer metadata."""
    report = json.loads(plan.read_text(encoding="utf-8"))
    mode = report["mode"]
    if mode not in {"slice", "caps", "icon", "tile", "gradient"}:
        raise ValueError("unknown plan mode")
    if halves and mode != "icon":
        raise ValueError("only fixed-aspect icons support this half-size comparison")
    samples = []
    for index, item in enumerate(report["items"]):
        source = Path(item["source"])
        if digest(source) != item["sha256"]:
            raise ValueError("source changed since extraction")
        name = f"original-{index}.png"
        shutil.copyfile(source, folder / name)
        shutil.copyfile(str(source) + ".meta", folder / (name + ".meta"))
        if mode in ("slice", "caps"):
            width, height = item["original"]
            original = layer(name, "Sliced", border=item["border"]) if mode == "caps" else layer(name)
            samples.append(dict(width=width, height=height, original=original, parts=[],
                                source=str(source), sourceHash=item["sha256"],
                                metaHash=digest(folder / (name + ".meta"))))
            continue
        for key in ("part", "mask"):
            if key in item:
                part = Path(item[key])
                if part.name != str(part) or part.suffix != ".png":
                    raise ValueError("expected a local part filename")
                shutil.copyfile(plan.parent / part, folder / part)
        if mode == "gradient":
            sample = gradient_sample(folder, name, item["part"], 0 if item["exactRGBA"] else item["maxCompositeError"])
            sample.update(source=str(source), metaHash=digest(folder / (name + ".meta")))
            samples.append(sample)
            continue
        width, height = item["original"]
        for scale in ((1, 2) if halves else (1,)):
            if mode == "icon":
                side = item["size"][0]
                if width % scale or side % scale:
                    raise ValueError("fractional icon size")
                parts = [layer(item["mask"], tint=item["tint"]), layer(item["part"], side=side // scale)]
            else:
                parts = [layer(item["part"], "Tiled", border=item["border"])]
            samples.append(dict(width=width // scale, height=height // scale, original=layer(name), parts=parts))
    if not samples:
        raise ValueError("no accepted source images")
    return samples


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


EXAMPLES = {"rounded": "DXT5", "asymmetric": "ASTC_6x6", "rounded-caps": "ASTC_4x4"}


def frame_example(folder, example):
    file = example.removesuffix("-caps") + ".png"
    shutil.copyfile(ART / file, folder / file)
    source = read_png(folder / file)
    original = layer(file, "Sliced", border=(16, 0, 16, 0)) if example == "rounded-caps" else layer(file)
    return [dict(width=source.width, height=source.height, original=original,
                 fixtureFormat=EXAMPLES[example], parts=[])]


def align(folder, results):
    """Bind the offline cuts to the actual target import. Never guess from Auto."""
    plan = folder / "probe.json"
    group = json.loads(plan.read_text(encoding="utf-8"))
    imports = json.loads((results / "imports.json").read_text(encoding="utf-8"))
    if not group["frames"] or group.get("aligned") or imports["planHash"] != digest(plan):
        raise ValueError("expected a fresh Unity frame inspection for this plan")
    outputs = {}
    for sample, profile in zip(group["samples"], imports["samples"], strict=True):
        file = sample["original"]["file"]
        if file != profile["original"]["file"] or not profile["format"]:
            raise ValueError("wrong original or unresolved target format")
        if profile["sourceHash"] != digest(folder / file) or sample.get("sourceHash", profile["sourceHash"]) != profile["sourceHash"]:
            raise ValueError("original changed after Unity inspection")
        source = read_png(folder / file)
        block = (profile["blockWidth"], profile["blockHeight"])
        if source.size != (sample["width"], sample["height"]):
            raise ValueError("wrong source dimensions")
        if sample["original"]["type"] == "Sliced":
            border = sample["original"]["border"]
            axis = 0 if border[0] or border[2] else 1
            part = shrink_sliced_band(source, border, block[axis])
        else:
            part, border = compact(source, "slice", block)
        key = (profile["format"], profile["settings"], tuple(border), part.size,
               hashlib.sha256(part.tobytes()).digest())
        if key not in outputs:
            name = f"frame-{len(outputs) + 1}.png"
            part.save(folder / name, optimize=True)
            outputs[key] = name
        name = outputs[key]
        sample.update(parts=[layer(name, "Sliced", border=border)], size=list(part.size),
                      format=profile["format"], settings=profile["settings"], block=list(block),
                      sourceHash=digest(folder / file), partHash=digest(folder / name))
        print(f"{file} {profile['format']} blocks={block} -> {name} {part.size} border={border}")
    group["aligned"] = True
    plan.write_text(json.dumps(group, indent=2), encoding="utf-8")


def compare(before, after):
    if before.size != after.size:
        raise ValueError("capture dimensions differ")
    r, g, b, a = ImageChops.difference(before, after).split()
    maximum = ImageChops.lighter(ImageChops.lighter(r, g), ImageChops.lighter(b, a))
    count = after.width * after.height - maximum.histogram()[0]
    return count, maximum.getextrema()[1], maximum.getbbox()


def verify_frames(folder, results, group):
    """Only an exact, complete matrix may proceed to a mounted-control review."""
    decision = results / "comparison.json"
    report = {"status": "keep-original", "comparisons": []}
    if (group.get("frames") and not group.get("aligned")) or not group["samples"]:
        raise ValueError("no aligned Unity frame plan")
    if (results / "complete.sha256").read_text().strip() != digest(folder / "probe.json"):
        raise ValueError("stale Unity comparison")
    for i, sample in enumerate(group["samples"]):
        original, part = sample["original"]["file"], sample["parts"][0]["file"]
        if "source" in sample:
            live = Path(sample["source"])
            if digest(live) != sample["sourceHash"] or digest(Path(str(live) + ".meta")) != sample["metaHash"]:
                raise ValueError("receiving artwork or importer changed. Repeat the comparison")
        if digest(folder / original) != sample["sourceHash"] or digest(folder / part) != sample["partHash"]:
            raise ValueError("source or proposed frame changed after alignment")
        for zoom in (50, 75, 100, 125):
            # Extra background exposes subpixel outer edges during scaled captures.
            margin = 0 if zoom == 100 else 16
            size = tuple((sample[axis] * zoom + 99) // 100 + margin for axis in ("width", "height"))
            for surface in ("dark", "light"):
                prefix = f"{i}-{zoom}-{surface}-"
                before, after, raw = (read_png(results / (prefix + label + ".png"))
                                      for label in ("before", "after", "source"))
                if after.size != size or any(image.getcolors(1) is not None for image in (before, after, raw)):
                    raise ValueError(f"missing or blank native content at {prefix}")
                count, peak, bounds = compare(before, after)
                raw_count, raw_peak, _ = compare(raw, after)
                report["comparisons"].append({
                    "original": original, "candidate": part, "scale": zoom, "background": surface,
                    "differingPixels": count, "maxDelta": peak, "bounds": bounds,
                    "rawDifferingPixels": raw_count, "rawMaxDelta": raw_peak,
                })
                if count:
                    print(f"{prefix} changedPixels={count} maxDelta={peak} bounds={bounds}")
    failures = sum(row["differingPixels"] > 0 for row in report["comparisons"])
    if not failures:
        report["status"] = "matched"
    decision.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Unity frame comparisons={len(report['comparisons'])} failures={failures}")
    if failures:
        raise SystemExit("Keep originals. Imported appearance changed at one or more scales or backgrounds.")


def verify(folder, results):
    # A previous pass must not survive a missing bundle, capture or changed plan.
    (results / "comparison.json").unlink(missing_ok=True)
    group = json.loads((folder / "probe.json").read_text(encoding="utf-8"))
    samples = group["samples"]
    matrix = group.get("frames") or group.get("gradients")
    if matrix:
        (results / "comparison.json").write_text(json.dumps({"status": "keep-original"}), encoding="utf-8")
    for label, names in (("before", {sample["original"]["file"] for sample in samples}),
                         ("after", {p["file"] for sample in samples for p in sample["parts"]})):
        size = sum((folder / name).stat().st_size for name in names)
        bundle = (results / label / "art").stat().st_size
        if not bundle:
            raise ValueError("empty art bundle")
        print(f"{label} textures={len(names)} pngBytes={size} bundleBytes={bundle}")
    if matrix:
        return verify_frames(folder, results, group)
    worst = 0
    for i, sample in enumerate(samples):
        after = read_png(results / f"{i}-after.png")
        if after.size != (sample["width"], sample["height"]) or after.getcolors(1) is not None:
            raise ValueError(f"missing content at sample {i}")
        for label in (("before", "source") if group["keepImports"] else ("before",)):
            before = read_png(results / f"{i}-{label}.png")
            count, peak, _ = compare(before, after)
            print(f"sample={i} reference={label} differingPixels={count} maxDelta={peak}")
            if label == "before":
                worst = max(worst, peak)
    if not samples:
        raise ValueError("no samples verified")
    if worst:
        raise SystemExit(f"Imported appearance changed by up to {worst}/255. Review before use.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("prepare", "align", "verify"))
    inputs = parser.add_mutually_exclusive_group()
    inputs.add_argument("--gradient-example", action="store_true", help="Replay a one-column UI gradient")
    inputs.add_argument("--frame-example", choices=EXAMPLES, help="Replay a compressed frame")
    inputs.add_argument("--plan", type=Path, help="Local plan.json from compact_ui.py")
    parser.add_argument("--half", action="store_true", help="Also test icons at half size")
    parser.add_argument("--astc", action="store_true", help="Use ASTC 4x4 for the proposed parts")
    args = parser.parse_args()
    run = Path(os.environ["UNITY_TASK_RUN"]).resolve()
    tag = os.environ["UNITY_TEST_ASSET_TAG"]
    if not tag.startswith("UnityTest_") or not tag.isidentifier():
        parser.error("use a tagged scratch run")
    root = run / "Project" / "Assets" / tag
    folder = root / "art"
    if args.operation != "prepare":
        if args.plan or args.frame_example or args.gradient_example or args.astc or args.half:
            parser.error("select the inputs only during prepare")
        return (align if args.operation == "align" else verify)(folder, run / "results" / "art")
    if not args.plan and (args.half or args.astc):
        parser.error("supply a local plan for non-demo options")
    gradients = bool(args.gradient_example or (args.plan and json.loads(args.plan.read_text())["mode"] == "gradient"))
    frames = bool(args.frame_example) or bool(args.plan and json.loads(args.plan.read_text())["mode"] in ("slice", "caps"))
    if frames and (args.half or args.astc):
        parser.error("slices use their original target format and the complete scale matrix")
    folder.mkdir(parents=True, exist_ok=False)
    if args.plan:
        samples = from_plan(folder, args.plan, args.half)
    elif gradients:
        samples = gradient_example(folder)
    else:
        samples = frame_example(folder, args.frame_example) if frames else demo(folder)
    data = dict(samples=samples, frames=frames, gradients=gradients, keepImports=bool(args.plan or frames), compressParts=args.astc)
    (folder / "probe.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    editor = root / "Editor"
    editor.mkdir(exist_ok=True)
    with (editor / "UiArtProbe.cs").open("xb") as target:
        target.write((HERE / "UiArtProbe.cs").read_bytes())


if __name__ == "__main__":
    main()
