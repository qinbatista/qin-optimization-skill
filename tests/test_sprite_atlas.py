"""Verify the automatic plan, recorded WebGL example and one-change acceptance gate."""
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
from statistics import median
import sys
from tempfile import TemporaryDirectory
import unittest

from PIL import Image, ImageChops, ImageStat

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples/draw-calls/sprites"
sys.path.insert(0, str(ROOT / "unity-performance-skill/scripts"))
from atlas_check import compare


class AtlasAcceptance(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.current = self.rounds("current", [60, 62, 59], 14, 1024, 400)
        self.trial = self.rounds("trial", [62, 61, 68], 4, 912, 350)

    def rounds(self, role, fps, draws, memory, download):
        folders = []
        for index, rate in enumerate(fps):
            folder = self.base / f"{role}-{index}"
            folder.mkdir()
            folders.append(folder)
            row = dict(key="hud", draws=draws, textures=4, textureBytes=memory, heap=65536,
                       fps=rate, frameMs=1000 / rate, samples=123, unknown=[], width=5, height=6)
            sample = dict(download=download, unpacked=1250, results=[row],
                          sha256=hashlib.sha256(role.encode()).hexdigest())
            (folder / "sample.json").write_text(json.dumps(sample))
            Image.new("RGB", (5, 6), "white").save(folder / "hud.png")
        return folders

    def change(self, index=0, **edits):
        path = self.trial[index] / "sample.json"
        obj = json.loads(path.read_text())
        for k, v in edits.items():
            (obj if k in obj else obj["results"][0])[k] = v
        path.write_text(json.dumps(obj))

    def check(self):
        return compare(self.current, self.trial, visual=True, clicks=True, layouts=True)

    def test_noise_and_missing_review(self):
        result = compare(self.current, self.trial, layouts=True)
        self.assertEqual(result["verdict"], "review")
        self.assertEqual(result["pending"], ["visual", "clicks"])
        self.assertEqual(result["candidate"]["states"]["hud"]["timing"], "看不出差别")
        self.assertEqual(result["candidate"]["states"]["hud"]["fps"], 62)
        self.assertEqual(self.check()["verdict"], "keep")

    def test_reject_download_texture_peak_and_no_gain(self):
        self.change(textureBytes=1025)
        self.assertIn("hud.peakTextureBytes", self.check()["regressions"])
        for i in range(3):
            self.change(i, textureBytes=900, download=410, draws=14)
        self.assertEqual(self.check()["regressions"], ["download", "no draw reduction"])
        self.assertEqual(self.check()["verdict"], "revert")

    def test_missing_throttled_or_mixed_evidence(self):
        for change in (dict(width=6), dict(fps=1, frameMs=1000), dict(sha256="0"*64),
                       dict(unknown=[1]), dict(samples=1), dict(frameMs=float("nan")), dict(key="other")):
            with self.subTest(change=change):
                p = self.trial[0] / "sample.json"
                before = p.read_bytes()
                self.change(**change)
                with self.assertRaises((ValueError, FileNotFoundError)):
                    self.check()
                p.write_bytes(before)
        for left, right in ((self.current, self.current), (self.current, self.trial[:2]),
                            (self.current, [self.trial[0]] * 3)):
            with self.assertRaises(ValueError):
                compare(left, right)


class PublicReplay(unittest.TestCase):
    def test_player_size_includes_release_metadata(self):
        spec = importlib.util.spec_from_file_location("atlas_replay", EXAMPLE / "replay.py")
        replay = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(replay)
        with TemporaryDirectory() as root:
            player = Path(root)
            build = player / "Build"
            build.mkdir()
            (build / "App.loader.js").write_bytes(b"load")
            for ext in ("data", "framework.js", "wasm"):
                (build / f"App.{ext}.gz").write_bytes(gzip.compress(b"abc"))
            plain = replay.artifact(player)
            self.assertEqual(plain["unpacked"], 13)
            (build / "version.json").write_bytes(b"{}")
            versioned = replay.artifact(player)
            for key in ("download", "unpacked"):
                self.assertEqual(versioned[key], plain[key] + 2)
            self.assertNotEqual(versioned["sha256"], plain["sha256"])
            (build / "App.wasm.gz").unlink()
            with self.assertRaises(ValueError):
                replay.artifact(player)

    def test_inventory_and_negative_controls(self):
        plan = json.loads((EXAMPLE / "plan.json").read_text())
        self.assertEqual(plan["action"], "plan")
        self.assertEqual(plan["atlases"], [])
        groups = {g["screen"]: g for g in plan["groups"]}
        members = groups["board"]["members"]
        self.assertCountEqual(members, [f"Assets/Badge{i:02}.png" for i in range(15)])
        items = {Path(i["path"]).stem: i for i in plan["inventory"]}
        for name, reason in (("Hairline", "thin strip"), ("Tile", "tiled or repeating"),
                             ("Solid", "solid"), ("Shared", "material or raw texture")):
            self.assertEqual(items[name]["reason"], reason)
        self.assertEqual(groups["archive"]["members"], ["Assets/Other.png"])
        first = items["Badge00"]
        self.assertEqual([first[k] for k in ("sourceWidth", "width", "peakWidth", "suggestedMax")], [240,240,60,64])
        self.assertEqual(sum(len(items[Path(m).stem]["uses"]) for m in members), 120)

    def test_split_page_assignment_and_total(self):
        data = json.loads((EXAMPLE / "evidence.json").read_text())
        pages = data["limitTrial"]["pages"]
        self.assertEqual([p["sprites"] for p in pages], [1, 14])
        self.assertEqual(sum(p["bytes"] for p in pages), data["players"]["ordinary"]["page"]["bytes"])
        for page, area in zip(pages, (240**2, 14 * 60**2)):
            self.assertEqual(page["format"], "ASTC_4x4")
            self.assertAlmostEqual(page["fill"], area / 256**2)
            with Image.open(EXAMPLE / page["preview"]) as image:
                self.assertEqual(image.size, (256, 256))

    def test_magnified_edges_retain_clamped_texels(self):
        sample = json.loads((EXAMPLE / "evidence.json").read_text())["edgeTrial"]
        frame = Image.open(EXAMPLE / "edges.png").convert("RGB")
        self.assertEqual(frame.size, (1280, 720))
        reference, ordinary, restored = [frame.crop(box) for box in sample["rectangles"]]
        self.assertEqual(reference.size, (320, 160))
        diff = ImageChops.difference(ordinary, reference)
        self.assertGreater(sum(ImageStat.Stat(diff).mean), 0)
        self.assertAlmostEqual(sum(ImageStat.Stat(diff).mean) / 3, sample["meanRGB"][1])
        self.assertIsNone(ImageChops.difference(restored, reference).getbbox())

    def test_player_samples_and_click(self):
        evidence = json.loads((EXAMPLE / "evidence.json").read_text())
        for file, digest in evidence["files"].items():
            self.assertEqual(hashlib.sha256((EXAMPLE / file).read_bytes()).hexdigest(), digest)
        records = evidence["players"]
        self.assertEqual(len(set(p["sha256"] for p in records.values())), 3)
        original = records["current"]
        self.assertGreater(records["ordinary"]["download"], original["download"])
        for role, result in records.items():
            board = Image.open(EXAMPLE / (role + ".png")).convert("RGB")
            tapped = Image.open(EXAMPLE / (role + "-selected.png")).convert("RGB")
            self.assertEqual(board.size, (1280, 720))
            bounds = ImageChops.difference(board, tapped).getbbox()
            self.assertIsNotNone(bounds)
            self.assertTrue(78 <= bounds[0] < bounds[2] <= 138 and 78 <= bounds[1] < bounds[3] <= 138)
            ref = Image.open(EXAMPLE / "current.png").convert("RGB")
            self.assertAlmostEqual(sum(ImageStat.Stat(ImageChops.difference(board, ref)).mean) / 3,
                                   result["meanRGB"], places=5)
            self.assertGreaterEqual(len(result["rounds"]), 3)
            self.assertEqual(result["fps"], median(r["fps"] for r in result["rounds"]))
            self.assertAlmostEqual(result["frameMs"], median(r["frameMs"] for r in result["rounds"]), places=5)
            self.assertEqual(set(r["draws"] for r in result["rounds"]), {result["draws"]})
            if role == "current":
                continue
            self.assertLess(result["draws"], original["draws"])
            page = result["page"]
            with Image.open(EXAMPLE / page["preview"]) as png:
                self.assertEqual(png.size, (page["width"], page["height"]))
            block = int(page["format"].split("_")[1].split("x")[0])
            self.assertEqual(page["bytes"], 16*((page["width"]+block-1)//block)*((page["height"]+block-1)//block))
            self.assertEqual(result["textureBytes"] - original["textureBytes"], page["bytes"] - 108000)
