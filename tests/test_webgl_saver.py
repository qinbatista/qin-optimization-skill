"""Exercise the shipped data saver using synthetic art IDs and browser receipts."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "unity-performance-skill/scripts"))
import webgl_saver as saver


class SaverTests(unittest.TestCase):
    def setUp(self):
        self.roles = {"coin": "detail", "trim": "frame", "sky": "background"}
        self.plan = dict(target="WebGL", defaultTier="high", tiers=[dict(id="high"), dict(id="lite")])
        images = {name: dict(width=64, height=48, format=f"ASTC_{block}x{block}", bytes=256)
                  for name, block in zip(self.roles, (6, 8, 10))}
        self.trace = dict(url="/", selected="lite", noticeBeforeLoad=True, html=50,
                          assets=[["a.data.gz", 750, 900], ["code.wasm.gz", 100, 200]])
        self.reference = dict(id="high", cold=1200, images={k: dict(v) for k, v in images.items()})
        self.lite = dict(id="lite", images=images, cold=900, network=self.trace,
                         urls={"data.gz": "Build/a.data.gz", "wasm.gz": "Build/code.wasm.gz"})
        self.release = dict(defaultTier="lite", versions=[self.reference, self.lite])

    def test_single_brotli_data_response(self):
        self.lite["urls"]["data.gz"] = "Build/a.data.br"
        self.trace["assets"][0][0] = "a.data.br"
        self.assertEqual(saver.verify(self.release, self.roles)["coldBytes"], 900)
        self.lite["urls"]["extra"] = "Build/a.data.gz"
        self.trace["assets"].append(["a.data.gz", 1, 2])
        with self.assertRaises(ValueError):
            saver.verify(self.release, self.roles)

    def test_migrate_without_mutating_source(self):
        result = saver.prepare(self.plan, self.roles)
        self.assertEqual(self.plan["defaultTier"], "high")
        self.assertEqual((result["defaultTier"], result["quality"]), ("lite", 100))
        self.assertEqual({i["name"]: i["block"] for i in result["tiers"][1]["imports"]},
                         {"coin": 6, "trim": 8, "sky": 10})
        self.assertEqual(saver.verify(self.release, self.roles)["coldBytes"], 900)

    def test_no_missing_scope_or_invalid_tiers(self):
        for roles in ({}, {"missing": "unassigned"}):
            with self.assertRaises(ValueError):
                saver.prepare(self.plan, roles)
        self.plan["tiers"].append({"id": "lite"})
        with self.assertRaises(ValueError):
            saver.prepare(self.plan, self.roles)
        del self.lite["images"]["sky"]
        with self.assertRaises(ValueError):
            saver.verify(self.release, self.roles)

    def test_strongest_format_must_agree_with_the_verified_inventory(self):
        self.roles["sky"] = "compact"
        with self.assertRaises(ValueError):
            saver.verify(self.release, self.roles)
        self.lite["images"]["sky"]["format"] = "ASTC_12x12"
        self.assertEqual(saver.verify(self.release, self.roles)["textureCount"], 3)

    def test_reject_false_wins(self):
        for target, key, value in [
            (self.trace, "url", "/?quality=lite"), (self.trace, "noticeBeforeLoad", False),
            (self.trace, "selected", "high"), (self.release, "defaultTier", "high"),
            (self.trace, "assets", self.trace["assets"] + [["b.data.gz", 20, 25]]),
            (self.lite["images"]["coin"], "format", "RGBA32"),
            (self.lite["images"]["trim"], "height", 32), (self.lite["images"]["sky"], "bytes", 0),
            (self.reference, "cold", 800), (self.lite, "cold", 899),
        ]:
            with self.subTest(key=key):
                old, target[key] = target[key], value
                with self.assertRaises(ValueError):
                    saver.verify(self.release, self.roles)
                target[key] = old
