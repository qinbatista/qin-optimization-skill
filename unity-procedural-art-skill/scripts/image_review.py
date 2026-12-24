"""Prepare private contact sheets and account for every image in a saved Unity sweep."""

import argparse
from collections import Counter
import json
import os
from pathlib import Path

from PIL import Image, ImageDraw

from sweep_effects import source_fingerprint, sweep
from audit_assets import digest, physical, unique
from review_methods import METHODS, git_images, importer_hash, method_issues, overview_issues, page_records, review_scope

COLUMNS, ROWS = 5, 4
WIDTH, HEIGHT = 224, 196
PER_PAGE = COLUMNS * ROWS


def save(file, data):
    with file.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def inspection_hints(row):
    """Surface leads even when a page is small, unnamed or already compressed."""
    info = row.get("image", {})
    if row.get("manual") or info.get("limitation") or row.get("previewNote"):
        yield "native inspection"
    if row.get("importer", {}).get("sRGBTexture") == "0":
        yield "check data channels and sampler"
    if row["spinePageHints"] or row["frameHosts"] or row["effectHosts"]:
        yield "trace motion, poses and masks"
    if row.get("sharedControls"):
        yield "report existing UI sharing by Sprite ID, files and controls before nominating new pairs"
    if row.get("sharedSpineRegions"):
        yield "compare repeated Spine regions, page residency, PMA, offsets, blend materials and motion"
        yield "force source reimport in scratch and recheck every live atlas, material binding and shipped page"
    if info.get("gradient"):
        line = info["gradient"]
        mode = "exact" if line["exactRGBA"] else "dither trial"
        yield f"test {mode} {line['size']} gradient with U {line['wrapU']} and V {line['wrapV']}"
    if info.get("singleAxisTrial"):
        yield "trial a one-axis slice in isolation. Check fixed edge placement, repeated row vertices and clipping"
    if info.get("slicedBand"):
        yield "test an existing Sliced control with unchanged caps and block-aligned center"
    if info.get("line"):
        yield "verify existing one-pixel line, wrap axes, peak size and seam"
    if row.get("alternatives") or info.get("period") or info.get("stretchBands") or info.get("solid"):
        yield "test sharing, tint, tiling or slicing"
    if info.get("alphaRange", [255])[0] == 0:
        yield "inspect transparent blocks and hidden channels"
    if len(row["packedBy"]) > 1 or len(row["packedByLocation"]) > 1:
        yield "check physical copies, locale and fallback"
    yield "measure peak use and verify retention"


def thumbnail(project, row, sheet, index):
    """Source pixels are discovery hints. Never treat a preview as an in-game capture."""
    x, y = index % COLUMNS * WIDTH, index // COLUMNS * HEIGHT
    draw = ImageDraw.Draw(sheet)
    size = row["packedBytes"]
    label = str(size) + " B" if size is not None else "unmeasured"
    draw.text((x + 6, y + 3), f'{row["number"]:04}   {label}', fill="#a1f7d6")
    name = Path(row["path"]).name.encode("ascii", "replace").decode("ascii")
    draw.text((x + 6, y + 176), name[:32], fill="white")
    try:
        path = physical(project, row["path"])
        if path.resolve(strict=True) != path or not path.is_file():
            raise ValueError("Obtain the original through its owner")
        row["sourceBytes"] = path.stat().st_size
        row["sourceSHA256"] = digest(path)
        with Image.open(path) as picture:
            if picture.width * picture.height > 16_000_000:
                raise ValueError("Inspect large image with the native importer")
            if getattr(picture, "n_frames", 1) > 1:
                row["previewNote"] = "First frame only. Check playback."
            picture.thumbnail((WIDTH - 12, 144), Image.Resampling.LANCZOS)
            sprite = picture.convert("RGBA")
        left, top = x + (WIDTH - sprite.width) // 2, y + 96 - sprite.height // 2
        for i in range(0, sprite.width, 16):
            for j in range(0, sprite.height, 16):
                fill = "#b4bcc4" if (i + j) % 32 else "#47505b"
                draw.rectangle((left + i, top + j, left + min(i + 15, sprite.width - 1),
                                top + min(j + 15, sprite.height - 1)), fill)
        sheet.paste(sprite, (left, top), sprite)
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as error:
        row["previewNote"] = str(error)
        draw.text((x + 12, y + 90), "Inspect in Unity", fill="#ffd285")


def review_paths(report):
    """Include independent emitters and players with no mapped texture."""
    images = unique(report["images"]["rows"])
    linked = {owner for row in images.values() for key in ("effectHosts", "frameHosts", "spinePageHints")
              for owner in row[key]}
    independent = set(report["frames"]["owners"]) | set(report["effects"]["owners"])
    return images, sorted(independent - linked - images.keys())


def load_review(directory):
    file = directory / "sweep.json"
    decisions = json.loads((directory / "decisions.json").read_text("utf-8"))
    if decisions["sweepSHA256"] != digest(file):
        raise ValueError("Decisions belong to another sweep")
    return json.loads(file.read_text("utf-8")), decisions


def prepare(project, output, audit=None, before=None, *, assets=()):
    project = project.resolve(strict=True)
    run = Path(os.environ["UNITY_TASK_RUN"]).resolve(strict=True)
    if output.absolute().parent != run or output.name in ("", ".", ".."):
        raise ValueError("Use a new directory directly under UNITY_TASK_RUN")
    report = sweep(project, audit)
    report["project"] = str(project)
    images, independent = review_paths(report)
    previous, initial = {}, None
    if before:
        initial, _ = load_review(before)
        if initial["project"] != str(project):
            raise ValueError("Baseline belongs to a different project")
        if "baseline" in initial:
            raise ValueError("Retain the original --before directory across all passes")
        previous, prior_hosts = review_paths(initial)
        report["baseline"] = dict(fingerprint=initial["sourceInputsFingerprint"], delivery=initial["delivery"])
        report["removed"] = sorted((set(previous) | set(prior_hosts)) - images.keys() - set(independent))
    output.mkdir()
    rows = report["images"]["rows"]
    for start in range(0, len(rows), PER_PAGE):
        page = Image.new("RGB", (WIDTH * COLUMNS, HEIGHT * ROWS), "#17212c")
        name = f"images-{start // PER_PAGE + 1:03}.png"
        for slot, row in enumerate(rows[start:start + PER_PAGE]):
            row.update(number=start + slot + 1, sheet=name)
            thumbnail(project, row, page, slot)
            row["metaSHA256"] = importer_hash(project, row["path"])
            row["inspect"] = list(inspection_hints(row))
            if before:
                old = previous.get(row["path"])
                if not old:
                    row["change"] = "added"
                elif (row.get("sourceSHA256") != old.get("sourceSHA256") or row.get("importer") != old.get("importer")
                      or ("metaSHA256" in old and row["metaSHA256"] != old["metaSHA256"])):
                    row["change"] = "modified"
        page.save(output / name)
    if source_fingerprint(project, direct=True) != report["sourceInputsFingerprint"]:
        raise ValueError("Saved inputs changed during preview. Discard this directory and repeat.")
    report["focus"], queue = review_scope(images, independent, report, assets, initial)
    report["pages"] = page_records(output, images)
    save(output / "sweep.json", report)
    entries = []
    for path in queue:
        row = images.get(path, {})
        kind = row.get("change", "image") if row else ("host" if path in independent else "removed")
        entries.append(dict(path=path, number=row.get("number"), kind=kind, decision="pending",
                            consumer="", finding="", evidence="", before="", after="", cost=""))
        if row:
            entries[-1].update(methods=dict.fromkeys(METHODS, ""), recheck="")
    save(output / "decisions.json", dict(sweepSHA256=digest(output / "sweep.json"),
                                          overview=dict.fromkeys(report["pages"], ""), rows=entries))
    return dict(images=len(images), independentHosts=len(independent), removed=len(report.get("removed", [])),
                uiSharing=report["images"].get("uiSharing", {}).get("counts"),
                sheets=list(report["pages"]), focus=report["focus"], methods=METHODS,
                previewNotes=sum("previewNote" in row for row in rows), pending=len(entries),
                delivery=report["delivery"], directory=str(output))


def filled(entry, field):
    return isinstance(entry.get(field), str) and bool(entry[field].strip())


def capture_issue(directory, item):
    before, after = (directory / item[key].strip() for key in ("before", "after"))
    try:
        if before == after or (before.is_file() and after.is_file() and before.samefile(after)):
            return "use distinct A/B references"
        if all(path.is_file() and path.stat().st_size for path in (before, after)):
            return None
    except (OSError, ValueError):
        pass
    return "supply two nonempty capture files"


def check(project, directory):
    """Check review coverage only. Evidence still needs inspection in the receiving project."""
    report, decisions = load_review(directory)
    project = project.resolve(strict=True)
    if report["project"] != str(project) or source_fingerprint(project, direct=True) != report["sourceInputsFingerprint"]:
        raise ValueError("Stale review. Repeat against current inputs and retain the baseline.")
    images, independent = review_paths(report)
    missing_pages = overview_issues(directory, images, report, decisions)
    expected = set(report.get("focus") or [*images, *independent, *report.get("removed", [])])
    methods = {}
    actual = unique(decisions["rows"])
    if expected != actual.keys():
        missing, extra = sorted(expected - actual.keys()), sorted(actual.keys() - expected)
        raise ValueError(f"Missing paths {missing}, unexpected paths {extra}")
    counts, outstanding = Counter(), {}
    for path, item in actual.items():
        if item["number"] != images.get(path, {}).get("number"):
            raise ValueError(f"Wrong preview number for {path}")
        kind = images[path].get("change", "image") if path in images else ("host" if path in independent else "removed")
        if item.get("kind") != kind:
            raise ValueError(f"Wrong review kind for {path}")
        status = item["decision"]
        if status not in ("pending", "candidate", "kept", "optimized", "reverted", "blocked"):
            raise ValueError(f"Unknown decision for {path}")
        counts[status] += 1
        reasons = [key for key in ("consumer", "finding", "evidence") if not filled(item, key)]
        if path in images:
            reasons.extend(method_issues(item, methods))
        if status in ("pending", "candidate", "blocked"):
            reasons.append(status)
        if status in ("optimized", "reverted"):
            reasons.extend(key for key in ("before", "after", "cost") if not filled(item, key))
            if filled(item, "before") and filled(item, "after"):
                issue = capture_issue(directory, item)
                if issue:
                    reasons.append(issue)
        if status == "kept" and (path in report.get("removed", []) or images.get(path, {}).get("change")):
            reasons.append("explain the changed input with A/B evidence")
        if reasons:
            outstanding[path] = reasons
    return dict(scope="focused" if report.get("focus") else "whole", images=len(images),
                sheets=len(report["pages"]), reviewed=len(expected) - len(outstanding),
                total=len(expected), decisions=counts, uiSharing=report["images"].get("uiSharing", {}).get("counts"),
                overviewMissing=missing_pages, methods=methods, complete=not missing_pages and not outstanding,
                outstanding=outstanding, scanLimitations=report["images"]["coverageGaps"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--out", type=Path, help="New review folder under the tagged run")
    mode.add_argument("--check", type=Path, help="Check an existing review and list all outstanding paths")
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--asset", action="append", help="Recheck this exact image and its consumers. Repeat for a set.")
    selection.add_argument("--changed", action="store_true", help="Recheck changed Git art, including new files and .meta edits")
    parser.add_argument("--before", type=Path, help="Include changed and retired inputs from a baseline directory")
    parser.add_argument("--audit", type=Path, help="Matching WebGL audit.json for packed size and routes")
    args = parser.parse_args()
    if args.check and (args.before or args.audit or args.changed or args.asset):
        parser.error("Supply the baseline and audit when preparing the review")
    try:
        assets = git_images(args.project.resolve(strict=True)) if args.changed else args.asset or ()
        data = (check(args.project, args.check) if args.check else
                prepare(args.project, args.out, args.audit, args.before, assets=assets))
        print(json.dumps(data, ensure_ascii=False, indent=2))
        if data.get("complete") is False:
            parser.exit(1)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError) as error:
        parser.exit(2, f"Image review stopped: {error}\n")


if __name__ == "__main__":
    main()
