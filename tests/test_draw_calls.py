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


class SourceCoverage(unittest.TestCase):
    def test_assets_distinct_from_active_usage(self):
        from frame_inventory import source_index
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "panel.prefab").write_text("Canvas:\n  guid: " + "a" * 32)
            (root / "icon.png").touch()
            (root / "icon.png.meta").write_text("guid: " + "a" * 32)
            (root / "none.png").touch()
            (root / "solid.physicMaterial").touch()
            (root / "mesh.mat").write_text("m_EnableInstancingVariants: 1")
            (root / "Water.cs").write_text("void OnGUI() {}\nGraphics.Blit(x, y);")
            data = source_index(["a=" + tmp, "b=" + tmp])
            files = {entry["path"]: entry for entry in data["a"]["files"]}
            self.assertEqual(data["a"]["counts"]["textures"], 2)
            self.assertEqual(files["icon.png"]["uses"], ["panel.prefab"])
            self.assertEqual(files["none.png"]["uses"], [])
            self.assertEqual(files["solid.physicMaterial"]["kind"], "physics")
            self.assertEqual(files["panel.prefab"]["serialized"], {"Canvas": 1})
            self.assertTrue(files["mesh.mat"]["instancingFlag"])
            self.assertEqual(files["Water.cs"]["hints"], {"IMGUI": [1], "manual rendering": [2]})
            with self.assertRaisesRegex(ValueError, "duplicate source"):
                source_index(["a=" + tmp] * 2)
            (root / "none.png.meta").write_text("guid: " + "a" * 32)
            with self.assertRaisesRegex(ValueError, "ambiguous GUID"):
                source_index(["a=" + tmp])

    def test_unstable_restore_or_missing_scene_never_earns_credit(self):
        from frame_inventory import read_audit
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            job = dict(scene="demo.unity", isolate=True)
            audit = folder / "audit"
            audit.mkdir()
            (audit / "inventory.json").write_text(json.dumps(dict(
                source=job["scene"], entries=[dict(group="particles", enabled=False)])))
            current = {k: dict(low=9, high=9) for k in ("draws", "triangles", "passes")}
            results = dict(views=[dict(current=current)], result="baseline")
            samples = [dict(group=k, draws=[v]*3, triangles=[9]*3, passes=[9]*3)
                       for k, v in (("control", 9), ("particles", 6), ("restored", 9))]

            def check():
                (audit / "isolation.json").write_text(json.dumps(dict(samples=samples)))
                return read_audit(folder, job, 3, results)

            self.assertEqual(check()["observations"][1]["drawDelta"], 3)
            self.assertEqual(check()["inactive"], {"particles": 1})
            samples[1]["passes"][2] = 3
            self.assertIsNone(check()["observations"][1]["drawDelta"])
            samples[1]["passes"][2] = 9
            samples[-1]["draws"][0] = 8
            self.assertIsNone(check()["observations"][1]["drawDelta"])
            samples.pop()
            with self.assertRaisesRegex(ValueError, "controls"):
                check()
            self.assertFalse(read_audit(folder, job, 3, dict(reason="missing-prefab"))["available"])


class CanvasProof(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "canvas"
        self.folder = self.root / "icons"
        self.folder.mkdir(parents=True)
        (self.folder / "audit").mkdir()
        plan = json.loads((DOMAIN / "assets/draw-calls/canvas.json").read_text())
        plan.update(width=8, height=6, frames=3)
        (self.root / "plan.json").write_text(json.dumps(plan))
        job = plan["jobs"][0]
        (self.folder / "audit/inventory.json").write_text(json.dumps(dict(source=job["scene"], entries=[])))
        for i, size in enumerate(((8, 6), (6, 8))):
            for role, pages in (("current", 2), ("candidate", 1)):
                stem = f"{role}-{i}"
                row = dict(role=role, source=job["scene"], width=size[0], height=size[1], image=stem+".png",
                           graphics=2, controls=["a", "b"], originalMode="ScreenSpaceCamera", device="test",
                           api="Metal", unity="6", images=2, targets=1, text=0, masks=0, sourcePages=2,
                           atlasPages=pages, draws=[pages + 1]*3, passes=[1]*3, triangles=[4]*3)
                (self.folder / (stem + ".json")).write_text(json.dumps(row))
                image = Image.new("RGB", size, "blue")
                image.putpixel((0, 0), (255, 255, 255))
                image.save(self.folder / row["image"])

    def change(self, **changes):
        path = self.folder / "candidate-1.json"
        path.write_text(json.dumps({**json.loads(path.read_text()), **changes}))

    def result(self):
        return compare(self.root)["results"][0]

    def test_pixels_and_draws_in_both_orientations(self):
        self.assertEqual(self.result()["result"], "lower-draws")
        self.change(draws=[2, 3, 2], atlasPages=2)
        self.assertEqual(self.result()["reason"], "no-page-reduction,no-separated-gain")
        Image.new("RGB", (6, 8), "blue").save(self.folder / "candidate-1.png")
        self.assertIn("pixels", self.result()["reason"])
        (self.folder / "candidate-1.json").unlink()
        with self.assertRaisesRegex(ValueError, "missing or stale"):
            self.result()

    def test_interaction_and_geometry_locked(self):
        self.change(controls=["a", "moved"])
        with self.assertRaisesRegex(ValueError, "controls"):
            self.result()
        self.change(controls=["a", "b"], targets=0)
        with self.assertRaisesRegex(ValueError, "targets"):
            self.result()


class PublishedCanvas(unittest.TestCase):
    def test_canvas_evidence_recomputes(self):
        root = ROOT / "examples/draw-calls/canvas"
        report = compare(root)
        self.assertEqual(report, json.loads((root / "comparison.json").read_text()))
        self.assertEqual([j["id"] for j in report["plan"]["jobs"]], ["icons"])
        result, = report["results"]
        self.assertEqual(result["result"], "lower-draws")
        self.assertEqual(result["audit"]["active"]["uGUI"], 24)
        self.assertEqual([(v["width"], v["height"]) for v in result["views"]], [(1280, 720), (720, 1280)])
        for view in result["views"]:
            self.assertEqual(view["pixels"], 0)
            for role, pages, calls in (("current", 24, 25), ("candidate", 1, 2)):
                row = view[role]
                self.assertEqual((row["atlasPages"], row["targets"]), (pages, 8))
                for k, v in dict(draws=calls, passes=2, triangles=50).items():
                    self.assertEqual(set(row[k].values()), {v})
