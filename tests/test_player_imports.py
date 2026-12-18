import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"unity-performance-skill/scripts"))
import canvas_trim
import player_imports
import subset_fonts


class PlayerInputs(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()

    def test_scene_review_and_stripping_are_separate(self):
        r = self.root
        for directory in ("Assets/Effects", "ProjectSettings", "Packages"):
            (r/directory).mkdir(parents=True)
        settings = r/"ProjectSettings/GraphicsSettings.asset"
        settings.write_text("  m_AlwaysIncludedShaders:\n  - {fileID: 1}\n")
        quality = settings.with_name("QualitySettings.asset")
        quality.write_text("quality")
        scene = r/"Assets/Main.unity"
        scene.write_text("  m_SkyboxMaterial: {fileID: 2}\n")
        (r/"Packages/manifest.json").write_text('{"dependencies":{}}')
        (r/"Assets/Camera.cs").write_text("camera.clearFlags = CameraClearFlags.SolidColor; RenderMode.ScreenSpaceCamera")
        spec = dict(scene="Assets/Main.unity", effects="Assets/Effects", scenes=[canvas_trim.digest(scene)],
                    quality=canvas_trim.digest(quality), graphics=canvas_trim.digest(settings))
        plan = dict(player=dict(trimCanvas3D=True))
        with self.assertRaises(ValueError):
            canvas_trim.stage(r, plan, spec, lambda _: [])
        self.assertEqual(canvas_trim.review(r, dict(spec, effects="../elsewhere")), "path")
        (r/"isolated-web-build").touch()
        canvas_trim.stage(r, plan, spec, lambda _: [])
        self.assertIn("{fileID: 0}", scene.read_text())
        self.assertIn("Shaders: []", settings.read_text())
        self.assertEqual(canvas_trim.review(r, spec), "scene")

    def test_imports_and_actual_receipt(self):
        meta = "guid: demo\nmaxTextureSize: 1024\nalphaIsTransparency: 0\n"
        data = player_imports.texture_meta(meta, "a"*32, 256)
        self.assertIn(b"maxTextureSize: 256", data)
        self.assertIn(b"alphaIsTransparency: 1", data)
        with self.assertRaises(ValueError):
            player_imports.texture_meta(meta, "invalid", 133)
        proof = self.root/"data-saver.json"
        proof.write_text(json.dumps(dict(imports=[dict(path="Assets/Orb.png", format="BC7")])))
        line = "[Data Saver] Assets/Orb.png 256x256 BC7"
        with self.assertRaises(ValueError):
            player_imports.verify_log(line+"\n"+line, self.root)
        player_imports.verify_log(line, self.root)
        self.assertEqual(json.loads(proof.read_text())["results"], [line])

    @unittest.skipUnless(importlib.util.find_spec("fontTools"), "optional fontTools")
    def test_font_subset_rejects_missing_text_and_preserves_originals(self):
        from fontTools.fontBuilder import FontBuilder
        from fontTools.pens.ttGlyphPen import TTGlyphPen
        r = self.root
        source = r/"Example.ttf"
        notice = r/"LICENSE.txt"
        notice.write_text("Test license")
        fb = FontBuilder(1024, isTTF=True)
        cmap = {i:f"glyph{i}" for i in range(32,512)}
        names = [".notdef", *cmap.values()]
        fb.setupGlyphOrder(names)
        fb.setupCharacterMap(cmap)
        fb.setupGlyf({n: TTGlyphPen(None).glyph() for n in names})
        fb.setupHorizontalMetrics({n:(500,0) for n in names})
        fb.setupHorizontalHeader(ascent=750, descent=-250)
        fb.setupNameTable(dict(familyName="Example", styleName="Regular"))
        fb.setupOS2()
        fb.setupPost()
        fb.save(source)
        data = source.read_bytes()
        with self.assertRaisesRegex(ValueError, "U\\+4E2D"):
            subset_fonts.subset_fonts([source], r/"player", "中", [notice])
        self.assertFalse((r/"player").exists())
        proof = subset_fonts.subset_fonts([source], r/"player", "Score", [notice])
        self.assertEqual(source.read_bytes(), data)
        self.assertEqual(proof["requested"], 95)
        self.assertEqual((r/"player"/notice.name).read_bytes(), notice.read_bytes())
        with self.assertRaises(FileExistsError):
            subset_fonts.subset_fonts([source], r/"player", "Score", [notice])
