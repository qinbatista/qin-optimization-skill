"""Discover reuse across a copied Unity game. Never write to a receiving asset."""

import argparse
from copy import deepcopy
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from PIL import Image, ImageChops, ImageColor, ImageOps, ImageStat

from compact_ui import compact, gradient_strip, read_png
from replay import HERE, digest, layer

LIST = HERE.parents[1] / "unity-game-assets-list-skill" / "scripts"
sys.path.insert(0, str(LIST))
from player_assets import capture, copy_project_inputs, embed_resolved_packages, publish_complete_report, source_fingerprint


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def workspace():
    run = Path(os.environ["UNITY_TASK_RUN"]).resolve(strict=True)
    tag = os.environ["UNITY_TEST_ASSET_TAG"]
    if not tag.startswith("UnityTest_") or not tag.isidentifier():
        raise ValueError("Expected a tagged Unity run")
    folder = run / "Project/Assets" / tag
    if folder.resolve() != folder:
        raise ValueError("Linked test location")
    return run, folder


def prepare(project, run, folder, *, player=None):
    project = project.resolve(strict=True)
    before = source_fingerprint(project, direct=True)
    target = run / "Project"
    if player:
        from review_project import reconcile_serialized_sizes
        launcher, platform = player
        receipt = capture(project, run, launcher, build_target=platform)
        reconcile_serialized_sizes(project, target, receipt)
        publish_complete_report(run / "verified.json", receipt)
    else:
        copy_project_inputs(project, target)
        embed_resolved_packages(project, target / "Packages")
    if before != source_fingerprint(project, direct=True):
        raise ValueError("Saved project changed during copying")
    folder.mkdir()
    (folder / "Editor").mkdir()
    shutil.copyfile(HERE / "UiArtInventory.cs", folder / "Editor/UiArtInventory.cs")
    write(run / "origin.json", dict(project=str(project), fingerprint=before))


def origin(run):
    data = json.loads((run / "origin.json").read_bytes())
    project = Path(data["project"])
    if source_fingerprint(project, direct=True) != data["fingerprint"]:
        raise ValueError("Saved inputs changed. Repeat the audit in a fresh run.")
    return project


def source_path(project, path):
    full = project / path
    if not path.startswith("Assets/") or "\\" in path or full.resolve() != full or not full.is_file():
        raise ValueError(f"Invalid source {path}")
    return full


def fingerprint(image):
    return hashlib.sha256(image.tobytes()).hexdigest()


def signature(image):
    # Compare shapes at a common size, keeping luminance structure on opaque art.
    thumb = image.resize((24, 24), Image.Resampling.LANCZOS)
    alpha = thumb.getchannel("A")
    structure = ImageOps.autocontrast(ImageChops.multiply(thumb.convert("L"), alpha))
    return alpha, structure


def near_pairs(rows, thumbnails, *, selected=None):
    """A small normalized difference only nominates a pair for rendering."""
    ordered = sorted(thumbnails, key=lambda name: rows[name]["width"] / rows[name]["height"])
    for i, name in enumerate(ordered):
        a = rows[name]
        for other in ordered[i + 1:]:
            b = rows[other]
            if b["width"] * a["height"] > 1.06 * a["width"] * b["height"]:
                break
            if selected is not None and name not in selected and other not in selected:
                continue
            if a["sourceSize"] == b["sourceSize"] and (a["pixels"] == b["pixels"] or
                                                      (a["mask"] == b["mask"] and a["transparent"])):
                continue
            am, av = thumbnails[name]
            bm, bv = thumbnails[other]
            shape = ImageStat.Stat(ImageChops.difference(am, bm)).mean[0]
            if shape > 5:
                continue
            detail = ImageStat.Stat(ImageChops.difference(av, bv)).mean[0]
            if detail <= 12:
                yield name, other, [round(shape, 2), round(detail, 2)]


def fit_tint(base, target):
    """Fit a bounded RGB multiplier. Shared alpha and a fit are never a pass."""
    if base.size != target.size:
        base = base.resize(target.size, Image.Resampling.BILINEAR)
    values = []
    for left, right in zip(base.split()[:3], target.split()[:3]):
        a, b = (ImageChops.multiply(c, image.getchannel("A"))
                for c, image in ((left, base), (right, target)))
        # 2ab = a² + b² - (a - b)². Avoid a per-pixel Python loop.
        aa, bb, diff = ImageStat.Stat(Image.merge("RGB", (a, b, ImageChops.difference(a, b)))).sum2
        values.append(max(0, min(255, round(255 * (aa + bb - diff) / (2 * aa)) if aa else 255)))
    return "#%02x%02x%02x" % tuple(values)


def shared(bindings):
    by_id = defaultdict(list)
    for item in bindings:
        if item["id"] and item["field"] in ("Image.m_Sprite", "RawImage.m_Texture", "Button.targetGraphic"):
            by_id[item["id"]].append(item)
    for key, group in sorted(by_id.items()):
        images = [r for r in group if not r["button"]]
        buttons = [r for r in group if r["button"]]
        if max(len(images), len(buttons)) > 1:
            yield dict(asset=group[0]["asset"], id=key, graphics=len(images), buttons=len(buttons),
                       sizes=sorted({(r["width"], r["height"]) for r in group}),
                       tints=sorted({r["tint"] for r in group}))


def compatible(row):
    return tuple(row[key] for key in ("mode", "format", "filter", "wrap", "ppu", "mips", "bordered"))


def discover(project, inventory, extra=()):
    rows = {r["path"]: dict(r) for r in inventory["sheets"]}
    if len(rows) != len(inventory["sheets"]) or set(extra) - rows.keys():
        raise ValueError("Duplicate sheet or unknown extra texture")
    bindings = defaultdict(list)
    for binding in inventory["bindings"]:
        bindings[binding["asset"]].append(binding)
    pixels, masks, slices, thumbnails, families = defaultdict(list), defaultdict(list), defaultdict(list), {}, []

    def suggest(kind, names, **info):
        group = [rows[name] for name in names]
        holds = sorted({reason for row in group for reason in row["hold"]})
        if len({compatible(row) for row in group}) != 1:
            holds.append("incompatible-imports")
        if len({tuple(row["atlases"]) for row in group}) != 1:
            holds.append("different-atlases")
        if kind in ("strip", "repeat") and len(group) == 1 and group[0].get("depth") == 16:
            # Diagnose the 8-bit projection only. Never infer a source period
            # from a decoder which discards the low byte of a 16-bit channel.
            info["diagnostic"] = "16-bit source, 8-bit trial only"
            holds = [reason for reason in holds if reason != "preview-only-format"]
        families.append(dict(kind=kind, paths=names, hold=holds, status="keep-original" if holds else "unverified",
                             atlasReview=any(row["atlases"] for row in group), **info))

    for name, row in rows.items():
        path = source_path(project, name)
        meta = Path(str(path) + ".meta")
        hold = []
        row.update(hold=hold, bytes=path.stat().st_size, sha256=digest(path), bindings=len(bindings[name]),
                   metaHash=digest(meta) if meta.is_file() else "")
        if not row["metaHash"]:
            hold.append("no-importer")
        if not row["roots"] and not bindings[name] and name not in extra:
            hold.append("no-known-consumer")
        if (not row["full"] or row["ppu"] != 100 or row["bordered"] or row["mips"] != 1
                or row["mode"] != "Sprite" or row["format"] == "None"):
            hold.append("needs-matched-renderer")
        try:
            with Image.open(path) as opened:
                if getattr(opened, "n_frames", 1) != 1:
                    raise ValueError("Multiple frames")
                image = opened.convert("RGBA")
                with path.open("rb") as stream:
                    row["depth"] = stream.read(25)[24] if opened.format == "PNG" else 0
                    if opened.format != "PNG" or (opened.mode != "P" and
                                                   (opened.mode not in ("RGB", "RGBA") or row["depth"] != 8)):
                        hold.append("preview-only-format")
        except (OSError, ValueError, Image.DecompressionBombError) as error:
            hold.append("unreadable")
            row["issue"] = str(error)
            continue
        if image.size != (row["width"], row["height"]):
            hold.append("rescaled-import")
        alpha = image.getchannel("A")
        row.update(sourceSize=list(image.size), pixels=fingerprint(image), mask=fingerprint(alpha),
                   transparent=alpha.getextrema()[0] < 255)
        if alpha.getbbox() is None:
            hold.append("invisible")
            continue
        pixels[image.size, row["pixels"]].append(name)
        flat = image.getcolors(1) is not None
        if not flat and row["transparent"]:
            masks[image.size, row["mask"]].append(name)
        if not flat and (row["roots"] or bindings[name] or name in extra):
            thumbnails[name] = signature(image)
        if flat:
            row["fill"] = list(image.getpixel((0, 0)))
            continue
        # Preserve exact tile detection. A noisy line can only be a diagnostic.
        if row["depth"] == 8 and "preview-only-format" not in hold:
            try:
                line, info = gradient_strip(image, 3)
            except ValueError:
                pass
            else:
                row["gradient"] = dict(size=list(line.size), **info)
                if not info["exactRGBA"]:
                    suggest("gradient", [name], diagnostic="Dithered gradient requires a mounted comparison",
                            **info)
        for kind in ("tile", "slice"):
            try:
                part, border = compact(image, kind, (row["blockX"], row["blockY"]))
            except ValueError:
                continue
            row[kind] = dict(size=list(part.size), border=border, sha256=fingerprint(part))
            if kind == "tile":
                suggest("repeat", [name])
                if (part.width == 1 and part.height == image.height) or (part.height == 1 and part.width == image.width):
                    suggest("strip", [name], repeatAxis="U" if part.width == 1 else "V")
            else:
                slices[part.size, tuple(border), fingerprint(part)].append(name)
    for paths in pixels.values():
        if len(paths) > 1:
            suggest("identical", paths)
    for paths in masks.values():
        if len({rows[p]["pixels"] for p in paths}) > 1:
            suggest("tint", paths)
    for paths in slices.values():
        suggest("slice", paths)
    for left, right, error in near_pairs(rows, thumbnails):
        suggest("similar", [left, right], thumbnailError=error)
    solids = [p for p, r in rows.items() if "fill" in r]
    if solids:
        # A flat surface is a tint/stretch opportunity, never an enormous tile mesh.
        for name in solids:
            suggest("fill", [name])
    return dict(inventory=inventory, rows=rows, families=families, shared=list(shared(inventory["bindings"])))


def decoded(path):
    with Image.open(path) as image:
        return image.convert("RGBA")


def layouts(sample, bindings, deferred):
    """Test source scale plus every resolved positive Simple Image size and tint."""
    name = sample["original"]["file"]
    sample["renderSize"] = [sample["width"], sample["height"]]
    yield sample
    seen = {(sample["width"], sample["height"], "FFFFFFFF")}
    for record in bindings:
        if record["asset"] != name:
            continue
        w, h, tint = (record[k] for k in ("width", "height", "tint"))
        if (record["display"] != "Simple" or record["material"] != "Default UI Material"
                or min(w, h) <= 0 or int(w) != w or int(h) != h or len(tint) != 8):
            deferred.append(dict(owner=record["owner"], node=record["node"], field=record["field"]))
            continue
        if (w, h, tint) in seen:
            continue
        seen.add((w, h, tint))
        variant = deepcopy(sample)
        variant["renderSize"] = [int(w), int(h)]
        variant["original"]["tint"] = "#" + tint
        proposal = variant["parts"][0]
        a, b = (ImageColor.getcolor(code, "RGBA") for code in (proposal["tint"], "#" + tint))
        proposal["tint"] = "#" + "".join(f"{(x * y + 127) // 255:02x}" for x, y in zip(a, b))
        yield variant


def stage_case(project, family, rows, folder, bindings=()):
    """Render one family in isolation, including the donor in both byte totals."""
    folder.mkdir()
    kind = family["kind"]
    names = family["paths"]
    if kind in ("tint", "similar", "identical"):
        def brightness(name):
            im = decoded(project / name)
            return sum(ImageStat.Stat(im, im.getchannel("A")).mean[:3]), im.width * im.height
        donor = max(names, key=brightness)
        base = decoded(project / donor)
    samples = []
    for name in names:
        row = rows[name]
        image = decoded(project / name)
        if kind in ("slice", "repeat", "fill", "strip", "gradient"):
            mode = {"slice": "Sliced", "repeat": "Tiled", "fill": "Simple", "strip": "Simple", "gradient": "Simple"}[kind]
            if kind == "fill":
                part = Image.new("RGBA", (row["blockX"], row["blockY"]), image.getpixel((0, 0)))
                if part.width * part.height >= image.width * image.height:
                    raise ValueError("A full block saves no area")
                border = [0] * 4
            elif kind == "gradient":
                part, info = gradient_strip(image, 3)
                if info["exactRGBA"] or not family.get("diagnostic"):
                    raise ValueError("Missing gradient review or changed input")
                border = [0] * 4
            else:
                part, border = compact(image, "tile" if kind in ("repeat", "strip") else kind, (row["blockX"], row["blockY"]))
            candidate = folder / "candidate.png"
            if not candidate.exists():
                part.save(candidate, optimize=True)
            elif fingerprint(read_png(candidate)) != fingerprint(part):
                raise ValueError("Conflicting shared samples")
            proposal = layer(candidate.name, mode, border=border)
            if kind in ("strip", "gradient"):
                proposal["repeatAxis"] = "U" if part.width == 1 else "V"
            size = part.size
        else:
            candidate = project / donor
            proposal = layer(donor, tint=fit_tint(base, image) if name != donor else "#ffffff")
            size = base.size
        samples.append(dict(original=layer(name), parts=[proposal], sourceHash=row["sha256"],
                            partHash=digest(candidate), size=size, width=image.width, height=image.height,
                            format=row["format"]))
    family["deferredBindings"] = []
    samples = [v for s in samples for v in layouts(s, bindings, family["deferredBindings"])]
    write(folder / "case.json", dict(samples=samples))
    family.update(case=folder.name, plan=digest(folder / "case.json"), samples=samples)


def plan(run, folder, extra):
    project = origin(run)
    native = run / "ui-inventory.json"
    report = discover(project, json.loads(native.read_bytes()), extra)
    report["inventoryHash"] = digest(native)
    cases = folder / "Cases"
    cases.mkdir()
    for index, family in enumerate(report["families"]):
        if family["hold"]:
            continue
        try:
            stage_case(project, family, report["rows"], cases / f"{index:04}-{family['kind']}", report["inventory"]["bindings"])
        except ValueError as error:
            family["hold"].append(str(error))
            family["status"] = "keep-original"
    for script in ("UiArtProbe.cs", "UiArtComparison.cs"):
        shutil.copyfile(HERE / script, folder / "Editor" / script)
    write(run / "ui-plan.json", report)
    print(f"{len(report['rows'])} imports, {len(report['families'])} families, "
          f"{sum('case' in f for f in report['families'])} native trials")
    return any("case" in f for f in report["families"])


def run_audit(args, run, folder):
    """One command for projects using the package's CLI or a compatible wrapper."""
    scripts = HERE.parents[1] / "unity-code-skill/scripts"
    sys.path.insert(0, str(scripts))
    from hidden_process import hidden_process_options
    from audit_report import publish
    launcher = [sys.executable, "-B", str((args.unity_policy or scripts / "unity_cli_daily.py").resolve(strict=True))]
    target = args.build_target
    prepare(args.project, run, folder, player=(launcher, target) if args.with_player else None)

    def editor(method):
        name = method.split(".")[-1]
        command = [*launcher, "run", str(run / "Project"), "--timeout", "2700", "--no-tail", "--no-pager",
                   "--non-interactive", "--log-file", str(run / (name + ".log")), "--", "-buildTarget",
                   target, "-executeMethod", method]
        with (run / (name + "-launcher.log")).open("wb") as log:
            subprocess.run(command, check=True, cwd=run, stdout=log, stderr=subprocess.STDOUT, **hidden_process_options())

    editor("UiArtInventory.Scan")
    if json.loads((run / "ui-inventory.json").read_bytes())["target"] != target:
        raise ValueError("Unity opened the wrong target")
    if plan(run, folder, args.extra):
        editor("UiArtProbe.Compare")
    publish(run, folder, run / "review", args.language)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    auto = commands.add_parser("run", help="Copy, inspect, select other asset checks, compare and report")
    auto.add_argument("--project", type=Path, required=True)
    auto.add_argument("--build-target", required=True)
    auto.add_argument("--with-player", action="store_true", help="Also collect the Game Assets List local input inventory")
    auto.add_argument("--unity-policy", type=Path, help="Project-approved Unity CLI Python wrapper")
    auto.add_argument("--extra", action="append", default=[], help="Also try an unbound Assets/... source")
    auto.add_argument("--language", choices=("en", "zh"), default="en")
    commands.add_parser("prepare").add_argument("--project", type=Path, required=True)
    commands.add_parser("plan").add_argument("--extra", action="append", default=[], help="Include an unbound Assets/... source")
    report = commands.add_parser("report")
    report.add_argument("--language", choices=("en", "zh"), default="en")
    report.add_argument("--output", type=Path, help="A fresh directory inside the tagged run")
    args = parser.parse_args()
    run, folder = workspace()
    if args.action == "run":
        run_audit(args, run, folder)
    elif args.action == "prepare":
        prepare(args.project, run, folder)
    elif args.action == "plan":
        plan(run, folder, args.extra)
    else:
        from audit_report import publish
        output = (args.output or run / "review").resolve()
        if run not in output.parents or run / "Project" in output.parents:
            parser.error("Store the report under the tagged run, outside the project copy")
        publish(run, folder, output, args.language)


if __name__ == "__main__":
    main()
