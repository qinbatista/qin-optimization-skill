"""Exercise installed procedural generation, saved effect tracing and lossless take comparison."""

import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT
SKILL = PACK / "unity-procedural-art-skill"
sys.path.insert(0, str(SKILL / "scripts"))
from compare_motion import compare
from generate_surfaces import generate, subjects, SHADER_GUID
from trace_effect import trace
from hidden_process import hidden_process_options


class ProceduralTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name).resolve()
        self.recipe = json.loads((SKILL / "assets/aurora.json").read_bytes())

    def test_stable_prefabs_share_one_runtime_and_only_use_custom_shader_for_tint(self):
        first, second = self.root / "One", self.root / "Two"
        result = generate(self.recipe, first)
        generate(self.recipe, second)
        self.assertEqual(result["textureInputs"], 0)
        self.assertEqual(len(result["prefabs"]), 2)
        self.assertFalse(list(first.glob("*.png")))
        ids = set()
        for asset in first.iterdir():
            self.assertEqual(asset.read_bytes(), (second / asset.name).read_bytes())
            if asset.suffix == ".meta":
                guid = re.search(r"^guid: (\w+)", asset.read_text(), re.M)[1]
                self.assertNotIn(guid, ids)
                ids.add(guid)
        for variant in ("Curtains", "Dusk"):
            stem = "NorthernSky_" + variant
            material = (first / (stem + ".mat")).read_text()
            self.assertEqual(SHADER_GUID in material, variant == "Dusk")
            prefab = (first / (stem + ".prefab")).read_text()
            self.assertIn("subject: 11\n", prefab)
            self.assertIn(re.search("guid: (\\w+)", (first / (stem + ".mat.meta")).read_text())[1], prefab)
        family = dict(family="Another", surfaces=[dict(name="Cast", subject="StarLance", seconds=3)])
        generate(family, self.root / "Extra", shared=first)
        self.assertEqual(len(list((self.root / "Extra").iterdir())), 4)
        self.assertIn("castSeconds: 3", (self.root / "Extra/Another_Cast.prefab").read_text())
        with self.assertRaises(FileExistsError):
            generate(self.recipe, first)
        (first / "FlowSky2D.cginc").write_text("modified")
        with self.assertRaisesRegex(ValueError, "Different shared"):
            generate(family, self.root / "Never", shared=first)
        self.assertFalse((self.root / "Never").exists())

    def test_24_subjects_neutral_runtime_and_first_custom_family(self):
        all_subjects = subjects()
        self.assertEqual(len(all_subjects), 24)
        runtime = self.root / "Runtime"
        recipe = dict(family="Test", surfaces=[dict(subject=s, name=s) for s in all_subjects])
        generated = generate(recipe, runtime)
        self.assertEqual(len(generated["prefabs"]), 24)
        self.assertFalse((runtime / "ProceduralSurface.shader").exists())
        for i, subject in enumerate(all_subjects):
            self.assertIn(f"subject: {i}\n", (runtime / f"Test_{subject}.prefab").read_text())
        generate(self.recipe, self.root / "Additional", shared=runtime)
        self.assertIn('"../Runtime/FlowSky2D.cginc"', (self.root / "Additional/ProceduralSurface.shader").read_text())

    def test_later_colors_reuse_the_first_sibling_shader_and_reject_edited_dependencies(self):
        runtime = self.root / "Runtime"
        generate(dict(family="Base", surfaces=[self.recipe["surfaces"][0]]), runtime)
        generate(self.recipe, self.root / "First", shared=runtime)
        second = dict(family="Day", surfaces=[dict(name="Glow", subject="Aurora", exposure=1)])
        generate(second, self.root / "Second", shared=runtime)
        self.assertEqual(len(list(self.root.glob("*/ProceduralSurface.shader"))), 1)
        self.assertIn(SHADER_GUID, (self.root / "Second/Day_Glow.mat").read_text())
        (self.root / "First/ProceduralSurface.shader").write_text("edited")
        with self.assertRaisesRegex(ValueError, "Incompatible shared"):
            generate(dict(second, family="Third"), self.root / "Third", shared=runtime)
        self.assertFalse((self.root / "Third").exists())

    def test_reject_invalid_settings_before_writing(self):
        for change in (dict(subject="Missing"), dict(name="../Undo"), dict(seconds=0), dict(seconds=float("nan")),
                       dict(mirror="yes"), dict(exposure=5), dict(tint=[2, 0, 0, 1]), dict(extra=True)):
            entry = dict(self.recipe["surfaces"][0], **change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                generate(dict(family="Test", surfaces=[entry]), self.root / "Bad")
        self.assertFalse((self.root / "Bad").exists())
        self.recipe["surfaces"][1]["name"] = "curtains"
        with self.assertRaises(ValueError):
            generate(self.recipe, self.root / "Bad")

    def test_trace_surface_without_image_and_mixed_particle_without_unity(self):
        for folder in ("ProjectSettings", "Assets", "Packages"):
            (self.root / folder).mkdir()
        assets = self.root / "Assets"
        generate(self.recipe, assets / "Generated")
        hud = "Assets/Generated/NorthernSky_Curtains.prefab"
        guid = "1" * 32
        (assets / "Mask.png.meta").write_text(f"guid: {guid}\n")
        (assets / "Mask.png").write_bytes(b"reference only")
        (assets / "Jet.prefab").write_text("ParticleSystem:\n  mask: {guid: " + guid + "}\n")
        with patch("subprocess.Popen", side_effect=AssertionError("No builds or external processes")):
            rows = trace(self.root, [hud, "Assets/Jet.prefab"])["owners"]
            all_owners = trace(self.root, None)["owners"]
        self.assertEqual(rows[hud]["route"], "inspect-surface")
        self.assertFalse(rows[hud]["images"])
        self.assertIn("Assets/Generated/FlowSky2D.cginc", rows[hud]["shaders"])
        self.assertIn("Assets/Generated/FlowSky2DPlayer.cs", rows[hud]["clockHints"])
        self.assertEqual(rows["Assets/Jet.prefab"]["route"], "inspect-particle-output")
        self.assertEqual(rows["Assets/Jet.prefab"]["images"], ["Assets/Mask.png"])
        self.assertIn("Assets/Generated/NorthernSky_Curtains.mat", all_owners)
        self.assertIn("Assets/Jet.prefab", all_owners)
        with self.assertRaises(ValueError):
            trace(self.root, ["Assets/../Mask.png"])

    def capture(self, name, **changes):
        folder = self.root / name
        folder.mkdir()
        manifest = dict(schema="qin-procedural-capture/1", subject="Wisp", camera="world", backdrop="day",
                        source=name, revision="abc", editor="6000", api="Metal", platform="OSX",
                        colorSpace="Linear", width=8, height=8, fps=30, frames=7, loopStart=1,
                        loopFrames=3, stopFrame=5)
        manifest.update(changes)
        (folder / "take.json").write_text(json.dumps(manifest))
        empty = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
        empty.save(folder / "empty.png")
        for i, x in enumerate((None, 1, 3, 4, 1, 5, None)):
            frame = empty.copy()
            if x is not None:
                frame.putpixel((x, 2), (18, 244, 107, 255))
            frame.save(folder / f"{i:04d}.png")
        return folder

    def test_native_comparison_detects_one_channel_one_pixel_and_missed_exit(self):
        a, b = self.capture("source"), self.capture("generated")
        self.assertEqual(compare(a, b)["status"], "review-in-context")
        with Image.open(b / "0003.png") as opened:
            frame = opened.copy()
        frame.putpixel((4, 2), (18, 244, 108, 255))
        frame.save(b / "0003.png")
        result = compare(a, b)
        self.assertEqual(result["status"], "keep-original")
        self.assertEqual(result["maxChannelDelta"], 1)
        self.assertEqual(result["worst"]["bounds"], (4, 2, 5, 3))
        self.assertEqual(result["changedFrames"], 1)
        for folder in (a, b):
            (folder / "0006.png").write_bytes((folder / "0002.png").read_bytes())
        self.assertIn("Original does not retire", compare(a, b)["failures"])

    def test_frozen_time_loop_jump_and_alpha_fail_even_in_small_regions(self):
        a, b = self.capture("source"), self.capture("candidate")
        for folder in (a, b):
            (folder / "0004.png").write_bytes((folder / "0002.png").read_bytes())
        self.assertIn("loop", compare(a, b)["failures"][0])
        for folder in (a, b):
            for i in range(2, 5):
                (folder / f"{i:04d}.png").write_bytes((folder / "0001.png").read_bytes())
        self.assertIn("movement", compare(a, b)["failures"][0])
        with Image.open(a / "0001.png") as opened:
            frame = opened.copy()
        frame.putpixel((1, 2), (18, 244, 107, 5))
        frame.save(b / "0001.png")
        self.assertEqual(compare(a, b)["maxChannelDelta"], 250)

    def test_no_match_for_same_source_wrong_clock_missing_frame_or_changed_backdrop(self):
        a = self.capture("source")
        with self.assertRaises(ValueError):
            compare(a, a)
        for index, change in enumerate((dict(camera="UI"), dict(source="source"), dict(fps=24),
                                        dict(loopFrames=4), dict(platform="Android"), dict(stopFrame=7))):
            with self.subTest(change=change), self.assertRaises(ValueError):
                compare(a, self.capture(str(index), **change))
        b = self.capture("missing")
        (b / "0002.png").unlink()
        with self.assertRaises(ValueError):
            compare(a, b)
        c = self.capture("backdrop")
        (c / "empty.png").write_bytes((c / "0002.png").read_bytes())
        with self.assertRaises(ValueError):
            compare(a, c)

    def test_installed_command_exit_codes(self):
        a, b = self.capture("original"), self.capture("candidate")
        cmd = [sys.executable, "-B", SKILL / "scripts/compare_motion.py", "--original", a, "--candidate", b]
        for expected in range(3):
            if expected == 1:
                (b / "0002.png").write_bytes((b / "0001.png").read_bytes())
            if expected == 2:
                (b / "0001.png").unlink()
            result = subprocess.run(cmd, capture_output=True, timeout=30, **hidden_process_options())
            self.assertEqual(result.returncode, expected, result.stderr)
