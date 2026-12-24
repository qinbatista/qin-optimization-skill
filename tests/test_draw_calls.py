"""Proof boundaries for the static URP probe."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
DOMAIN = ROOT / "unity-performance-skill"
sys.path.insert(0, str(DOMAIN / "scripts"))
from draw_calls import compare, LOCKED


class DrawCalls(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "sample"
        self.folder = self.root / "cubes"
        self.folder.mkdir(parents=True)
        self.plan = json.loads((DOMAIN / "assets/draw-calls/draw-calls.json").read_text())
        self.plan.update(id="sample", frames=3, width=5, height=4)
        self.write_plan()
        for i, yaw in enumerate(self.plan["jobs"][0]["yaw"]):
            for role in ("current", "candidate"):
                key = f"{role}-{i}"
                values = [4, 5, 4] if role == "current" else [2] * 3
                row = dict.fromkeys(LOCKED, 1)
                row.update(role=role, image=key + ".png", yaw=yaw, draws=values, passes=[3] * 3,
                           casters=[0] * 3, triangles=[12] * 3, combined=0 if role == "current" else 35,
                           stopped=0, lights=0, bloomSteps=0)
                (self.folder / f"{key}.json").write_text(json.dumps(row))
                Image.new("RGB", (5, 4), "red").save(self.folder / row["image"])

    def write_plan(self):
        (self.root / "plan.json").write_text(json.dumps(self.plan))

    def change(self, **fields):
        path = self.folder / "candidate-1.json"
        path.write_text(json.dumps({**json.loads(path.read_text()), **fields}))

    def result(self):
        return compare(self.root)["results"][0]

    def test_both_views_and_median(self):
        item = self.result()
        self.assertEqual(item["result"], "lower-draws")
        self.assertEqual([view["fraction"] for view in item["views"]], [.5, .5])

    def test_turned_shadow_vetoes_a_win(self):
        image = Image.new("RGB", (5, 4), "red")
        image.putpixel((1, 1), (254, 0, 0))
        image.save(self.folder / "candidate-1.png")
        item = self.result()
        self.assertEqual((item["result"], item["reason"]), ("review", "pixels"))
        self.assertEqual([view["pixels"] for view in item["views"]], [0, 1])

    def test_missing_baseline(self):
        (self.folder / "current-0.json").unlink()
        with self.assertRaisesRegex(ValueError, "incomplete"):
            self.result()

    def test_uncontrolled_input(self):
        for key, value in dict(view=2, scale=2, graphics=2, draws=[0] * 3, passes=[1], combined=0,
                               image="../current.png", role="current", bloomSteps=3).items():
            with self.subTest(key=key):
                path = self.folder / "candidate-1.json"
                original = path.read_bytes()
                self.change(**{key: value})
                with self.assertRaises(ValueError):
                    self.result()
                path.write_bytes(original)

    def test_unstable_cost_or_tradeoff(self):
        self.change(triangles=[13] * 3, draws=[2, 2, 4], passes=[4] * 3)
        self.assertEqual(self.result()["reason"], "more-passes,more-triangles,overlap")
        self.change(draws=[5] * 3)
        self.assertIn("no-reduction", self.result()["reason"])

    def test_skip_requires_scan(self):
        for path in self.folder.iterdir():
            path.unlink()
        (self.folder / "skip.txt").write_text("camera-count-2")
        with self.assertRaisesRegex(ValueError, "baseline"):
            self.result()
        self.plan["jobs"][0]["scan"] = True
        self.write_plan()
        self.assertEqual(self.result()["result"], "excluded")

    def test_matching_magenta_images_still_need_inspection(self):
        for role in ("current", "candidate"):
            Image.new("RGB", (5, 4), "magenta").save(self.folder / f"{role}-0.png")
        self.assertEqual(self.result()["reason"], "check-magenta")

    def test_black_capture_is_unusable(self):
        Image.new("RGB", (5, 4)).save(self.folder / "current-0.png")
        self.assertIn("black", self.result()["reason"])


class PublishedGrid(unittest.TestCase):
    def test_native_evidence_recomputes(self):
        root = ROOT / "examples/draw-calls/grid"
        report = compare(root)
        self.assertEqual(report, json.loads((root / "comparison.json").read_text()))
        self.assertEqual(len(report["plan"]["jobs"]), 1)
        self.assertTrue(report["plan"]["jobs"][0]["fixture"])
        job = report["results"][0]
        self.assertEqual(job["result"], "lower-draws")
        self.assertEqual([v["yaw"] for v in job["views"]], [0, 25])
        for view in job["views"]:
            for role, calls, memory in (("current", 36, 5912), ("candidate", 2, 103976)):
                row = view[role]
                self.assertEqual(row["meshBytes"], memory)
                for key, value in dict(draws=calls, passes=2, triangles=422, casters=0).items():
                    self.assertEqual(set(row[key].values()), {value})
