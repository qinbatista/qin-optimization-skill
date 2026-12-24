"""Keep viewer claims traceable to the published Unity examples."""

import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "unity-code-skill/scripts"))
sys.path.insert(0, str(ROOT / "scripts"))
from hidden_process import hidden_process_options
import case_library
import reference_index


class EvidenceTests(unittest.TestCase):
    def test_host_replay_inputs(self):
        inputs = json.loads((ROOT / "host-inputs.json").read_text())
        for name, digest in inputs["sha256"].items():
            with self.subTest(file=name):
                self.assertEqual(hashlib.sha256((ROOT / name).read_bytes()).hexdigest(), digest)

    def test_case_measurements_and_captures(self):
        data = (ROOT / "site/cases.js").read_text(encoding="utf-8")
        cases = json.loads(data.split("const cases = ", 1)[1].strip().removesuffix(";"))
        self.assertEqual([c["id"] for c in cases], ["texture", "slice", "ripple", "atlas", "gradient", "caps", "draws", "canvas", "lighting", "sprites"])
        for case in cases:
            with self.subTest(case=case["id"]):
                self.assertNotIn("只读", case["prompt"])
                self.assertIn("优化", case["prompt"])
                self.assertIn("复审", case["prompt"])
                doc = (ROOT / case["source"].split("#")[0]).read_text(encoding="utf-8")
                frames = []
                for file in case["captures"]:
                    path = ROOT / file
                    self.assertIn(path.name, doc)
                    with Image.open(path) as img:
                        frames.append((img.size, img.convert("RGBA").tobytes()))
                self.assertEqual(frames[0][0], frames[1][0])
                if case["id"] == "lighting":
                    self.assertNotEqual(frames[0],frames[1])
                    self.assertEqual(frames[0][0], (1280,720))
                    self.assertEqual(case["unit"], " ms")
                    windows = next(line for line in doc.splitlines() if line.startswith("| 480-frame windows"))
                    means = [sum(map(float, cell.split(","))) / 1440 for cell in windows.split("|")[2:4]]
                    self.assertEqual(case["values"], [round(ms,3) for ms in means])
                    self.assertEqual(case["rows"][0][1], " → ".join(f"{1000/ms:.1f}" for ms in means))
                elif case["id"] == "sprites":
                    self.assertNotEqual(frames[0], frames[1])
                    evidence = json.loads((path.parent / "evidence.json").read_text())["players"]
                    pair = [evidence[k] for k in ("current", "tuned")]
                    self.assertEqual(case["unit"], " 次")
                    self.assertEqual(case["values"], [s["draws"] for s in pair])
                    self.assertEqual(case["rows"][0][1], " → ".join(str(s["textures"]) for s in pair))
                    self.assertEqual(case["rows"][1][1], " → ".join(f"{s['download']:,}" for s in pair) + " B")
                elif case["id"] == "texture":
                    result = json.loads((path.parent / "ImportAtlas.json").read_text())
                    self.assertEqual(case["values"], [result[k]["textureObjectBytes"] for k in ("before", "after")])
                    self.assertEqual(case["rows"][1][1], f"{result['visibleAlphaOverlap']:.3%}")
                    self.assertNotEqual(frames[0], frames[1])
                else:
                    self.assertEqual(frames[0], frames[1])
                    for count in case["values"]:
                        self.assertIn(f"{count:,}", doc)
                    if case["id"] in ("draws", "canvas"):
                        report = json.loads((path.parent.parent / "comparison.json").read_text())
                        view = report["results"][0]["views"][0]
                        self.assertEqual(case["unit"], " 次")
                        self.assertEqual(case["values"], [view[r]["draws"]["median"] for r in ("current", "candidate")])
                    elif case["id"] == "gradient":
                        self.assertIn("All eight comparisons matched", doc)
                        sizes = []
                        for name in ("gradient.png", "column.png"):
                            with Image.open(path.parent.parent / name) as source:
                                sizes.append(source.width * source.height * 4)
                        self.assertEqual(sizes, case["values"])
                    elif case["id"] == "caps":
                        self.assertIn("both surfaces used 12 vertices", doc)
                        sizes = []
                        for name in ("rounded.png", "rounded-caps.png"):
                            with Image.open(path.parent.parent / name) as source:
                                sizes.append(((source.width + 3) // 4) * ((source.height + 3) // 4) * 16)
                        self.assertEqual(sizes, case["values"])
                    elif case["id"] == "slice":
                        self.assertIn("all eight views identical", doc)
                    else:
                        self.assertIn("0 / 130 | {:,} to {:,}".format(*case["values"]), doc)

    def test_lighting_lab(self):
        entry = ROOT / "examples/car-lighting/index.html"
        self.assertIn(str(entry.relative_to(ROOT).as_posix()), (ROOT / "index.html").read_text(encoding="utf-8"))
        page = entry.read_text(encoding="utf-8")
        scripts = [entry.parent / src for src in re.findall(r'<script defer src="([^"]+/lighting/[^"]+)"', page)]
        self.assertEqual([p.name for p in scripts], ["data.js", "lessons.js", "player.js", "app.js"])
        source = "\n".join(p.read_text(encoding="utf-8") for p in scripts[:2])
        probe = """
const assert = require('node:assert/strict');
assert.equal(chapters.length, 6);
assert.equal(order.length, 46);
assert.equal(new Set(order).size, 46);
const covered = new Set();
for (const id of order) {
  const {candidate, reference, a, b, title, look, calculation, formula, decision} = lessonFor(id);
  assert.ok([a, b, title, look, b.input, calculation, formula, decision].every(Boolean), id);
  assert.notEqual(reference, candidate);
  if (id === 'grade') {
    assert.deepEqual([reference, candidate], ['balanced', 'showroom']);
    for (const field of ['scale', 'path', 'ao', 'probe']) assert.equal(a.state[field], b.state[field]);
  } else {
    assert.deepEqual([reference, candidate], [b.ref, id]);
  }
  covered.add(reference).add(candidate);
}
assert.equal(covered.size, 46);
assert.deepEqual(covered, new Set(Object.keys(recordings)));
console.log(JSON.stringify(recordings));
"""
        replay = subprocess.run(["node", "-"], input=source + probe, stdout=subprocess.PIPE, encoding="utf-8",
                                check=True, timeout=15, **hidden_process_options())
        for key, record in json.loads(replay.stdout).items():
            with self.subTest(preset=key):
                self.assertEqual(len(record["ms"]), 3)
                elapsed = sum(record["ms"])
                self.assertAlmostEqual(record["fps"], 1440000 / elapsed, delta=0.00051)
                self.assertAlmostEqual(record["meanMs"], elapsed / 1440, delta=0.00051)
                self.assertAlmostEqual(record["cpuPct"], sum(record["cpu"]) * 100 / elapsed, delta=0.00051)
                for metric, total, count in (("gpuMs", "gpuTotal", "gpuFrames"), ("gpuPct", "loadTotal", "gpuSamples"),
                                             ("rss", "rssTotal", "rssSamples")):
                    self.assertAlmostEqual(record[metric], record[total] / record[count], delta=0.00051)

    def test_case_library(self):
        data = reference_index.compile_index()
        published = (ROOT / "site/catalog/data.js").read_text(encoding="utf-8")
        self.assertEqual(json.loads(published.removeprefix("const library = ").strip().removesuffix(";")), data)
        for demo in data["demos"]:
            if not demo["cover"].startswith("https://"):
                with Image.open(ROOT / demo["cover"]) as image:
                    image.verify()
        routes = case_library.catalog()
        for name, repo, suffix in (("grade", "UnityLightingSystem", "#case=grade"),
                                   ("normal", "Unity2DLightingLab", "?case=normal"),
                                   ("mask", "Unity2DLightingLab", "?case=mask"),
                                   ("hdr", "Unity2DLightingLab", "?case=hdr")):
            demo, owner, view = routes[name]
            self.assertEqual((owner["repo"], view), ("qinbatista/" + repo, suffix))
            self.assertNotIn("site", demo)
            self.assertTrue(demo["pack_entry"].endswith("/index.html"))
            self.assertTrue(any(row[2:] == ["library", demo["pack_entry"]] for row in data["paths"]))
        for owner, source, receiver, consumer in data["paths"]:
            self.assertIn(owner, data["owners"])
            if receiver is not None:
                self.assertIn(receiver, data["owners"])
            else:
                self.assertTrue(consumer.startswith("https://"))
        for path in ("../outside", "docs/..", "/x", "C:/win", "docs/.git/config"):
            with self.assertRaises(ValueError):
                case_library.relative(path)
        with tempfile.TemporaryDirectory() as run:
            demo, owner, _ = routes["mask"]
            folder = Path(run).resolve() / (demo["id"] + "-" + owner["ref"][:12])
            folder.mkdir()
            page = folder / demo["entry"]
            page.write_bytes(b"first")
            fixture = {**demo, "sha256": case_library.snapshot(folder)[0]}
            self.assertEqual(case_library.resolve(Path(run), fixture, owner)[0], folder)
            page.write_bytes(b"edited")
            with self.assertRaises(ValueError):
                case_library.resolve(Path(run), fixture, owner)
            self.assertEqual(page.read_bytes(), b"edited")

    def test_static_viewer_and_guides(self):
        for name in ("index.html", "site/style.css", "site/app.js", "site/cases.js",
                     "references/index.html", "site/shell.css", "site/shell.js", "site/catalog/style.css",
                     *(ROOT / "site/catalog").glob("*.js"),
                     "examples/car-lighting/index.html", *(ROOT / "site/lighting").glob("*.*")):
            text = (ROOT / name).read_text(encoding="utf-8")
            self.assertNotRegex(text, r"fetch\(|XMLHttpRequest|localhost|/Users/|<input[^>]+type=.file")
            if ROOT / name == reference_index.TARGET:
                # Each catalog path is relative to its own repository. compile_index checks local endpoints.
                continue
            for relative in re.findall(r'''["']((?:site|unity-[a-z-]+-skill)/[^"'#]+\.md|site/[\w.]+)["']''', text):
                self.assertTrue((ROOT / relative).is_file(), relative)

    def test_domain_docs_have_resolvable_paths(self):
        docs = [*ROOT.glob("unity-*-skill/**/*.md"), *ROOT.glob("tests/**/*.md"),
                *ROOT.glob("examples/**/*.md"), *ROOT.glob("references/**/*.md"), ROOT / "README.md", ROOT / "SKILL.md"]
        for md in docs:
            for href in re.findall(r"\]\(([^)#]+)", md.read_text(encoding="utf-8")):
                if "://" not in href:
                    self.assertTrue((md.parent / href).exists(), f"{md.name} -> {href}")
