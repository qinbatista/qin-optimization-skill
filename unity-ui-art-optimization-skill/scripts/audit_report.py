"""Verify current Unity evidence per family and publish a self-contained local review."""

from base64 import b64encode
from collections import Counter
import json
from pathlib import Path

from audit_ui import HERE, origin, source_path, write
from replay import compare, digest, read_png


def packed_checks(run, manifest, plan):
    """Recheck the project's measured atlas and load groups. These checks can veto only."""
    def file(record):
        path = run / record["path"]
        if (path.resolve() != path or run not in path.parents or not path.is_file()
                or not path.stat().st_size or record["sha256"] != digest(path)):
            raise ValueError("Missing or changed packed evidence")
        return path

    def total(group):
        paths = {file(record) for record in group}
        if not paths:
            raise ValueError("Missing bundle group")
        return sum(p.stat().st_size for p in paths)

    receipt = json.loads(manifest.read_bytes())
    if receipt["plan"] != plan or not receipt["loads"]:
        raise ValueError("Wrong case or no load evidence")
    loads = []
    for group in receipt["loads"]:
        loads.append(dict(label=group["label"], before=total(group["before"]), after=total(group["after"])))
    captures = []
    for pair in receipt["pairs"]:
        paths = [file(pair[k]) for k in ("before", "after")]
        images = [read_png(p) for p in paths]
        if any(im.getcolors(1) is not None for im in images):
            raise ValueError("Blank packed capture")
        count, peak, bounds = compare(*images)
        captures.append(dict(label=pair["label"], differingPixels=count, maxDelta=peak, bounds=bounds,
                             paths=[str(p.relative_to(run)) for p in paths]))
    if len(captures) != receipt["expected"] or len(set(c["label"] for c in captures)) != len(captures):
        raise ValueError("Incomplete or repeated packed views")
    return dict(loads=loads, comparisons=captures, failed=sum(bool(c["differingPixels"]) for c in captures))


def check_family(run, folder, project, report, family):
    directory = folder / "Cases" / family["case"]
    results = run / "comparisons" / family["case"]
    proof = json.loads((results / "proof.json").read_bytes())
    native = report["inventory"]
    if proof.get("error"):
        raise ValueError(proof["error"])
    if (proof["plan"] != family["plan"] or proof["plan"] != digest(directory / "case.json")
            or proof["inventory"] != report["inventoryHash"] or proof["target"] != native["target"]
            or proof["colorSpace"] != native["colorSpace"]):
        raise ValueError("Different source, recipe or target")
    samples = json.loads((directory / "case.json").read_bytes())["samples"]
    if not samples or family["samples"] != samples or family["paths"] != list(dict.fromkeys(s["original"]["file"] for s in samples)):
        raise ValueError("Incomplete or mismatched family")
    captures, files, sources, parts, importers = [], [], set(), set(), []
    for index, sample in enumerate(samples):
        name = sample["original"]["file"]
        source = source_path(project, name)
        staged = source_path(run / "Project", name)
        if (digest(source) != sample["sourceHash"] or digest(staged) != sample["sourceHash"]
                or digest(Path(str(source) + ".meta")) != report["rows"][name]["metaHash"]):
            raise ValueError("Changed texture or importer")
        part = sample["parts"][0]["file"]
        candidate = source_path(run / "Project", part) if part.startswith("Assets/") else directory / part
        importers.extend(digest(Path(str(p) + ".meta")) for p in (staged, candidate))
        if digest(candidate) != sample["partHash"]:
            raise ValueError("Changed proposal")
        sources.add(source)
        parts.add(candidate)
        for zoom in (50, 75, 100, 125):
            size = tuple((v * zoom + 99) // 100 + 16 for v in sample["renderSize"])
            for surface in ("dark", "light"):
                prefix = f"{index}-{zoom}-{surface}"
                pair = [results / f"{prefix}-{state}.png" for state in ("before", "after")]
                files.extend(pair)
                before, after = map(read_png, pair)
                if before.size != size or any(image.getcolors(1) is not None for image in (before, after)):
                    raise ValueError("Blank or invalid capture " + prefix)
                count, maximum, bounds = compare(before, after)
                captures.append(dict(source=name, sample=index, prefix=prefix, differingPixels=count, maxDelta=maximum, bounds=bounds))
    bundles = [results / label / "art" for label in ("before", "after")]
    if proof["importers"] != importers or proof["hashes"] != [digest(f) for f in files + bundles] or any(not f.stat().st_size for f in bundles):
        raise ValueError("Missing, stale or altered capture or bundle")
    vertices = proof["vertices"]
    if len(vertices) != len(files) or min(vertices) < 1:
        raise ValueError("No geometry for a capture")
    failed = sum(bool(item["differingPixels"]) for item in captures)
    reasons = []
    if failed:
        reasons.append("pixel-difference")
    if family.get("diagnostic"):
        reasons.append("diagnostic-only")
    lengths = [file.stat().st_size for file in bundles]
    if lengths[0] <= lengths[1]:
        reasons.append("no-bundle-reduction")
    if any(not report["rows"][name]["roots"] for name in family["paths"]):
        reasons.append("verify-runtime-use")
    if family["atlasReview"]:
        reasons.append("repack-atlas")
    if family.get("deferredBindings"):
        reasons.append("resolve-layout")
    collapsed = family["kind"] == "slice" and any(v != 36 for v in vertices[1::2])
    if collapsed:
        reasons.append("collapsed-slice")
    if len({tuple(report["rows"][n]["roots"]) for n in family["paths"]}) > 1:
        reasons.append("different-load-groups")
    matched = not failed
    status = "review-only" if matched and not collapsed and lengths[1] < lengths[0] and not family.get("diagnostic") else "keep-original"
    packed = results / "packed.json"
    if packed.exists():
        detail = packed_checks(run, packed, family["plan"])
        if family["atlasReview"] and not detail["comparisons"]:
            raise ValueError("Missing neighboring atlas views")
        if detail["failed"]:
            reasons.append("atlas-difference")
            status = "keep-original"
        if any(load["after"] >= load["before"] for load in detail["loads"]):
            reasons.append("loading-regression")
            status = "keep-original"
        family["packed"] = detail
    return dict(status=status, matched=matched, failed=failed, comparisons=captures, reasons=reasons,
                bundleBytes=lengths, sourceBytes=[sum(p.stat().st_size for p in group) for group in (sources, parts)],
                vertices=[max(vertices[::2]), max(vertices[1::2])])


def evaluate(run, folder):
    project = origin(run)
    report = json.loads((run / "ui-plan.json").read_bytes())
    if report["inventoryHash"] != digest(run / "ui-inventory.json"):
        raise ValueError("Inventory changed")
    inventory = json.loads((run / "ui-inventory.json").read_bytes())
    if inventory != report["inventory"]:
        raise ValueError("Scan and plan do not match")
    # A separate local Player inventory can establish active target membership.
    # Remote group membership remains visible independently of the local plan.
    saved = run / "verified.json"
    if saved.exists():
        player = json.loads(saved.read_bytes())
        if (player.get("schema") != "unity-player-assets/1" or player.get("sourceChangedDuringCapture") is not False
                or player.get("issues") != [] or player.get("target") != inventory["target"]
                or player.get("sourceInputsFingerprint") != json.loads((run / "origin.json").read_bytes())["fingerprint"]):
            raise ValueError("Stale or incomplete Player input inventory")
        members = {row["path"]: row["includedBy"] for row in player["assets"]}
        for name, row in report["rows"].items():
            row["localPlayer"] = members.get(name, [])
        report["player"] = dict(evidence=player["addressablesEvidence"], inputs=len(members),
                                textures=len(set(members) & report["rows"].keys()))
    for family in report["families"]:
        if "case" not in family:
            continue
        try:
            result = check_family(run, folder, project, report, family)
        except (OSError, KeyError, TypeError, ValueError, IndexError) as error:
            result = dict(status="keep-original", reasons=["incomplete-proof"], problem=str(error))
        family.update(result)
    tested = [f for f in report["families"] if "comparisons" in f]
    owners = [o for o in inventory["owners"] if o["roots"]]
    report["summary"] = dict(
        textures=len(report["rows"]), reachable=sum(bool(r["roots"]) for r in report["rows"].values()),
        scenes=len(inventory["scenes"]), prefabs=len(inventory["prefabs"]), groups=inventory["groups"],
        buttons=sum(o["buttons"] for o in owners), images=sum(o["images"] for o in owners),
        shared=len(report["shared"]), families=dict(Counter(f["kind"] for f in report["families"])),
        planned=sum("case" in f for f in report["families"]), tested=len(tested),
        matched=sum(f["matched"] for f in tested), review=sum(f["status"] == "review-only" for f in tested),
        comparisons=sum(len(f["comparisons"]) for f in tested), failures=sum(f["failed"] for f in tested),
        packed=sum(len(f["packed"]["comparisons"]) for f in tested if "packed" in f),
        packedFailures=sum(f["packed"]["failed"] for f in tested if "packed" in f))
    if origin(run) != project:
        raise ValueError("Project changed during verification")
    return report


def publish(run, folder, output, language="en"):
    report = evaluate(run, folder)
    output.mkdir(parents=True, exist_ok=False)
    write(output / "reuse.json", report)
    for family in report["families"]:
        if "comparisons" not in family:
            continue
        # Embed the actual most divergent pair for each source, without resampling.
        family["views"] = []
        if family.get("packed", {}).get("comparisons"):
            peak = max(family["packed"]["comparisons"], key=lambda c: c["maxDelta"])
            family["packed"]["view"] = dict(**peak, images=[
                b64encode((run / path).read_bytes()).decode("ascii") for path in peak["paths"]])
        for name in family["paths"]:
            view = max((c for c in family["comparisons"] if c["source"] == name),
                       key=lambda c: (c["maxDelta"], c["differingPixels"], "-100-dark" in c["prefix"]))
            base = run / "comparisons" / family["case"]
            images = [b64encode((base / (view["prefix"] + "-" + state + ".png")).read_bytes()).decode("ascii")
                      for state in ("before", "after")]
            family["views"].append(dict(**view, images=images))
    page = (HERE / "audit.html").read_text(encoding="utf-8")
    if language == "zh":
        page = page.replace('<html lang="en">', '<html lang="zh">')
    encoded = json.dumps(report, ensure_ascii=False).replace("<", "\\u003c")
    (output / "reuse.html").write_text(page.replace("__REPORT__", encoded), encoding="utf-8")
    print(json.dumps(report["summary"]))
    if report["summary"]["planned"] != report["summary"]["tested"]:
        raise SystemExit("Incomplete comparisons. Preserve the affected sources.")
