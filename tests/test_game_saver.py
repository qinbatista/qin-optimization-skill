"""Exercise the installed cross-platform delivery planner without simulating device results."""

from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "unity-performance-skill"
sys.path.insert(0, str(SKILL / "scripts"))
import game_saver as saver


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        self.art = {"Assets/a.png": {"surface": "detail"}, "Assets/b.png": {"surface": "frame"},
                    "Assets/c.jpg": {"surface": "background", "alpha": False},
                    "Assets/d.png": {"surface": "data", "preserve": "Exact lookup"}}

    def test_every_target_including_future_builds(self):
        self.assertTrue((SKILL / "assets/Editor/QinGameSaver.cs").is_file())
        for target in [*saver.DESKTOP, *saver.MOBILE, "WebGL", "FutureTarget"]:
            with self.subTest(target=target):
                plan = saver.plan(target, self.art)
                self.assertEqual(plan["defaultTier"], "lite")
                self.assertEqual([i["path"] for i in plan["imports"]], list(self.art))
                self.assertEqual(plan["imports"][-1]["format"], "Preserve")
                formats = [i["format"] for i in plan["imports"][:3]]
                if target in saver.DESKTOP:
                    self.assertEqual(formats, ["DXT5Crunched", "DXT5Crunched", "DXT1Crunched"])
                elif target == "Android":
                    self.assertEqual(formats, ["ETC2_RGBA8Crunched", "ETC2_RGBA8Crunched", "ETC_RGB4Crunched"])
                elif target in saver.MOBILE:
                    self.assertEqual(formats, ["ASTC_6x6", "ASTC_8x8", "ASTC_10x10"])
                else:
                    self.assertEqual(formats, ["Automatic"] * 3)

    def test_minimum_candidate_respects_backend_and_preserved_data(self):
        trial = {"Assets/x.png": {"surface": "compact"}, "Assets/y.png": {"surface": "data", "preserve": "Lookup"}}
        for target in ("iOS", "Android", "WebGL"):
            x, y = saver.plan(target, trial, astc=True)["imports"]
            self.assertEqual(x["format"], "ASTC_12x12")
            self.assertEqual(y["format"], "Preserve")
        for target in [*saver.DESKTOP, "Android"]:
            x, y = saver.plan(target, trial)["imports"]
            self.assertTrue(x["format"].endswith("Crunched"))
            self.assertEqual(x["quality"], 25)

    def test_target_constraints(self):
        self.assertEqual(saver.plan("iOS", self.art)["platform"], "iPhone")
        for target in ["Android", "WebGL"]:
            self.assertEqual(saver.plan(target, self.art, astc=True)["imports"][2]["format"], "ASTC_10x10")
        with self.assertRaises(ValueError):
            saver.plan("Android", {"Assets/m.png": {"surface": "data"}})
        with self.assertRaises(ValueError):
            saver.plan("iOS", {"Assets/../m.png": {"surface": "detail"}})

    def test_minimum_complete_delivery_with_remote_content(self):
        base = dict(target="iOS", packageBytes=1100, remoteBytes=0, assets=list(self.art), passed=True)
        broken = dict(base, packageBytes=200, passed=False)
        missing = dict(base, packageBytes=300, assets=list(self.art)[1:])
        larger = dict(base, packageBytes=500, remoteBytes=700)
        self.assertEqual(base, saver.smallest([broken, missing, larger, base], self.art))
        with self.assertRaises(ValueError):
            saver.smallest([broken, missing], self.art)
        with self.assertRaises(ValueError):
            saver.smallest([larger, dict(base, target="Android")], self.art)
