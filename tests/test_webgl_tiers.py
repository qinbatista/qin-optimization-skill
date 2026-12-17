"""Exercise the packaged comparison against an existing native rendering and tiny gzip files."""

import gzip
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "unity-performance-skill/scripts"))
import webgl_tiers


class WebTierTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        capture = str(PROJECT / "examples/image-optimization/Captures/UI.png")
        self.plan = {"regions": {"panel": [0, 0, 72, 40]}, "tiers": []}
        for name, payload in [("source", bytes(range(256))), ("trial", b"sample")]:
            files = {}
            for role in webgl_tiers.PARTS:
                files[role] = name + "." + role
                data = payload if role == "data.gz" else role.encode()
                (self.root / files[role]).write_bytes(gzip.compress(data, mtime=0))
            self.plan["tiers"].append({"id": name, "files": files, "frames": {"idle": capture}})

    def test_smaller_data_with_identical_render_and_shared_code(self):
        baseline, candidate = webgl_tiers.compare(self.root, self.plan)
        self.assertEqual(0, baseline["deltaBytes"])
        self.assertLess(candidate["deltaBytes"], 0)
        region = candidate["frames"]["idle"]["panel"]
        self.assertEqual((0, 1, None, True), (region["mae"], region["edgeRatio"], region["psnrDb"], region["identical"]))

    def test_changed_code_is_not_attributed_to_textures(self):
        (self.root / "trial.wasm.gz").write_bytes(gzip.compress(b"changed"))
        with self.assertRaisesRegex(ValueError, "Wasm"):
            webgl_tiers.compare(self.root, self.plan)

    def test_offscreen_detail_and_missing_phase_fail(self):
        self.plan["regions"]["button"] = [0, 0, 100000, 50]
        with self.assertRaisesRegex(ValueError, "outside"):
            webgl_tiers.compare(self.root, self.plan)
        del self.plan["regions"]["button"]
        self.plan["tiers"][1]["frames"] = {}
        with self.assertRaisesRegex(ValueError, "matched"):
            webgl_tiers.compare(self.root, self.plan)
