"""Check installed frame selection, VFX Graph boundaries and native capture fixtures."""

import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

PACK = Path(__file__).resolve().parents[1]
SKILL = PACK / "unity-procedural-art-skill"
sys.path.insert(0, str(SKILL / "scripts"))
from review_frames import review


class FrameAnimationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        for directory in ["Assets", "Packages", "ProjectSettings"]:
            (self.root / directory).mkdir()
        self.file = self.root / "Assets/Glow.json"
        self.skeleton = dict(
            skeleton=dict(spine="4.2.0"),
            slots=[dict(name="rim", attachment="A"), dict(name="dots")],
            skins=[dict(name="default", attachments={
                "rim": {"A": dict(path="base"), "B": dict(name="light"), "extra": dict(path="dots/6")},
                "dots": {"C": dict(path="light"), "D": dict(path="dots/5")}
            })],
            animations={"play": {"slots": {"dots": {"attachment": [
                {"name": "C"}, {"time": .25, "name": None}, {"time": .5, "name": "D"}]}}}})

    def test_setup_hide_alias_and_same_frame_in_another_skeleton(self):
        self.file.write_text(json.dumps(self.skeleton))
        self.skeleton["animations"]["late"] = {"slots": {"rim": {"attachment": [{"name": "extra"}]}}}
        (self.root / "Assets/Other.json").write_text(json.dumps(self.skeleton))
        with patch("subprocess.Popen", side_effect=AssertionError("read-only inventory")):
            owners = review(self.root)["owners"]
        glow = owners["Assets/Glow.json"][0]
        self.assertEqual(glow["setup"], {"rim": "A"})
        self.assertEqual(glow["tracks"][0]["keys"], [[0, "C"], [.25, None], [.5, "D"]])
        self.assertEqual(glow["unobservedRegions"], ["dots/6"])
        self.assertEqual(owners["Assets/Other.json"][0]["unobservedRegions"], [])
        self.assertEqual(len(review(self.root, ["Assets/Glow.json"])["owners"]), 1)
        self.assertEqual(sorted(p.name for p in self.file.parent.iterdir()), ["Glow.json", "Other.json"])

    def test_uncertain_spine_data_cannot_report_unused_regions(self):
        for change in ("sequence", "parent", "skin", "slot", "time", "deform", "malformed", "duplicate"):
            data = json.loads(json.dumps(self.skeleton))
            clip = data["animations"]["play"]
            if change in ("sequence", "parent"):
                data["skins"][0]["attachments"]["rim"]["extra"][change] = {}
            if change == "skin":
                data["skins"].append(dict(name="winter"))
            if change == "slot":
                clip["slots"]["dots"]["attachment"][0]["name"] = "A"
            if change == "time":
                clip["slots"]["dots"]["attachment"][2]["time"] = .1
            if change == "deform":
                clip["deform"] = {}
            text = json.dumps(data)
            if change == "duplicate":
                text = '{"skins": [],' + text[1:]
            if change == "malformed":
                text = text[:-1]
            self.file.write_text(text)
            with self.subTest(change=change):
                row = review(self.root)["owners"]["Assets/Glow.json"][0]
                self.assertEqual(row["kind"], "manual")
                self.assertNotIn("unobservedRegions", row)

    def test_enabled_sheet_is_separate_from_a_graph_and_sprite_keys(self):
        (self.root / "Assets/Burst.prefab").write_text("""%YAML 1.1
--- !u!198 &75
ParticleSystem:
  UVModule:
    enabled: 0
    tilesX: 8
--- !u!198 &-30
ParticleSystem:
  UVModule:
    enabled: 1
    mode: 0
    timeMode: 2
    frameOverTime:
      scalar: 0.99
    tilesX: 3
    tilesY: 4
    cycles: 1
  NoiseModule:
    enabled: 0
--- !u!198 &84
ParticleSystem:
  UVModule:
    enabled: 1
    mode: 1
--- !u!2083052967 &3
VisualEffect:
  m_Enabled: 1
""")
        (self.root / "Assets/Sparks.vfx").write_text("graph")
        (self.root / "Assets/Swap.anim").write_text("""%YAML 1.1
--- !u!74 &7400000
AnimationClip:
  m_PPtrCurves:
  - curve:
    - time: 0
      value: {fileID: 21300000, guid: abc}
    - time: 0.15
      value: {fileID: 0}
    attribute: m_Sprite
    path: Button
  - curve:
    - time: 0
      value: {fileID: 2}
    attribute: m_Material
  m_SampleRate: 30
""")
        (self.root / "Assets/binary.skel.bytes").write_bytes(b"\x00")
        (self.root / "Packages/manifest.json").write_text('{"dependencies":{"com.unity.visualeffectgraph":"17.3.0"}}')
        (self.root / "ProjectSettings/GraphicsSettings.asset").write_text("  m_CustomRenderPipeline: {fileID: 0}\n")
        scan = review(self.root)
        self.assertEqual(scan["graphInputs"]["requested"], ["com.unity.visualeffectgraph"])
        self.assertEqual(scan["graphInputs"]["GraphicsSettings"], ["{fileID: 0}"])
        rows = scan["owners"]
        sheet, sprites, visual = rows["Assets/Burst.prefab"]
        self.assertEqual((sheet["kind"], sheet["fileID"]), ("particle-sheet", "-30"))
        self.assertEqual(sheet["fields"]["tilesY"], "4")
        self.assertEqual(sprites["fields"], {"mode": "1"})
        self.assertEqual(visual["kind"], "visual-effect")
        self.assertEqual(rows["Assets/Sparks.vfx"][0]["kind"], "vfx-graph")
        self.assertEqual(rows["Assets/binary.skel.bytes"][0]["kind"], "manual")
        clip, = rows["Assets/Swap.anim"]
        self.assertEqual(clip["kind"], "sprite-curve")
        self.assertIn("time: 0.15", clip["binding"])
        self.assertNotIn("m_Material", clip["binding"])

    def test_missing_or_changed_source_stops_review(self):
        for path in ("Assets/../Glow.json", "Assets/Missing.json", "Packages/Demo.prefab"):
            with self.assertRaises(ValueError):
                review(self.root, [path])
        with patch("review_frames.source_fingerprint", side_effect=["first", "new"]):
            with self.assertRaisesRegex(ValueError, "changed"):
                review(self.root)

    def test_native_sources_and_reversal_preserve_holds_and_reject_skips(self):
        assets = SKILL / "assets/flipbook"

        def pixels(name):
            with Image.open(assets / (name + ".png")) as image:
                return image.convert("RGBA")

        full, keys = pixels("Full"), pixels("Keys")
        self.assertEqual((full.size, keys.size), ((512, 512), (512, 256)))

        def tiles(sheet):
            for i in range(sheet.height // 128 * 4):
                x, y = i % 4 * 128, sheet.height - (i // 4 + 1) * 128
                yield sheet.crop((x, y, x + 128, y + 128)).tobytes()

        poses = list(tiles(keys))
        self.assertEqual(len(set(poses)), 8)
        self.assertEqual(list(tiles(full)), poses + poses[::-1])
        self.assertEqual(len(set(tiles(pixels("Ripple")))), 16)
        for a, b in [("full-capture", "keys-capture"), ("sheet", "math")]:
            self.assertEqual(pixels(a).size, (128, 128))
            self.assertEqual(pixels(a).tobytes(), pixels(b).tobytes())
        self.assertNotEqual(pixels("sheet").tobytes(), pixels("sparse").tobytes())
        self.assertEqual(pixels("embers").size, (480, 320))
