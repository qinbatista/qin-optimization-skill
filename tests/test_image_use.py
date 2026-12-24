"""Read-only game artwork questions must be answerable without a Player inventory."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT
SCRIPTS = PACK / "unity-game-assets-list-skill/scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(PACK / "unity-code-skill/scripts"))
from hidden_process import hidden_process_options
from player_assets import source_fingerprint
import review_usage
import ui_sharing

ART = "Assets/Art/Icon.png"
OTHER = "Assets/Shared.png"


class ImageUseTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name).resolve()
        self.game = self.work / "Game"
        for folder in ("Assets/Art", "Assets/Resources", "ProjectSettings", "Packages"):
            (self.game / folder).mkdir(parents=True)
        self.ids = {}
        self.image(ART)
        self.image(OTHER, wrap=1)

    def asset(self, name, body="", settings=""):
        guid = f"{len(self.ids) + 1:032x}"
        self.ids[name] = guid
        if body:
            (self.game / name).write_text(body)
        (self.game / (name + ".meta")).write_text(f"guid: {guid}\n" + settings)
        return guid

    def image(self, path, wrap=0, size=64, color="red", level=6):
        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        img.paste(color, (size // 8, size // 8, 7 * size // 8, 7 * size // 8))
        img.save(self.game / path, compress_level=level)
        return self.asset(path, settings=f"TextureImporter:\n  textureType: 8\n  textureSettings:\n    wrapU: {wrap}\n"
                                        "  platformSettings:\n  - serializedVersion: 4\n    buildTarget: WebGL\n"
                                        "    overridden: 1\n    maxTextureSize: 32\n    textureFormat: 48\n")

    def trace(self, *args, fail=False):
        command = [sys.executable, "-B", str(SCRIPTS / "review_usage.py"), "--project", str(self.game), *args]
        result = subprocess.run(command, capture_output=True, encoding="utf-8", timeout=30, **hidden_process_options())
        if fail:
            self.assertNotEqual(result.returncode, 0)
            return result.stderr
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def evidence(self, name, schema, rows, **fields):
        path = self.work / name
        data = dict(schema=schema, sourceInputsFingerprint=source_fingerprint(self.game, direct=True), **fields)
        if rows is not None:
            data["rows"] = rows
        path.write_text(json.dumps(data))
        return str(path)

    def test_cli_never_launches_builds_encoders_or_writes_inputs(self):
        before = source_fingerprint(self.game, direct=True)
        with patch.object(sys, "argv", ["review_usage.py", "--project", str(self.game), "--path", ART]), \
                patch("subprocess.Popen", side_effect=AssertionError("no external commands")), \
                patch("PIL.Image.Image.save", side_effect=AssertionError("no encoding")), patch("builtins.print") as out:
            review_usage.main()
        report = json.loads(out.call_args.args[0])
        self.assertEqual(before, source_fingerprint(self.game, direct=True))
        self.assertEqual({p.name for p in self.game.iterdir()}, {"Assets", "ProjectSettings", "Packages"})
        self.assertEqual([r["path"] for r in report["rows"]], [ART])
        row = report["rows"][0]
        self.assertEqual(report["comparedSources"], 2)
        self.assertEqual(row["alternatives"][0]["match"], "bytes")
        self.assertEqual(row["alternatives"][0]["differences"], ["wrapU"])
        self.assertEqual(row["retention"], "unresolved-no-reference")
        self.assertEqual(row["sizeCheck"], "measure-peak")
        self.assertEqual(row["formatCheck"], "verify-native-format")
        self.assertEqual(row["importer"]["overrides"], {"WebGL": 32})
        self.assertNotIn("textureReview", row)
        self.assertNotIn("packedBytes", report)

    def test_prefab_bindings_stretched_layout_and_sprite_ids(self):
        def graphic(i, field, local, anchor):
            return f"""--- !u!1 &{i}
GameObject:
  m_Name: Icon{i}
--- !u!224 &{i+10}
RectTransform:
  m_GameObject: {{fileID: {i}}}
  m_AnchorMin: {{x: 0, y: 0}}
  m_AnchorMax: {{x: {anchor}, y: 0}}
  m_SizeDelta: {{x: 28, y: 22}}
--- !u!114 &{i+20}
MonoBehaviour:
  m_GameObject: {{fileID: {i}}}
  {field}: {{fileID: {local}, guid: {self.ids[ART]}, type: 3}}
"""
        owner = self.asset("Assets/Card.prefab", graphic(1, "m_Sprite", -71, 0) + graphic(2, "m_Sprite", -71, 1)
                           + graphic(3, "m_PressedSprite", 10, 0))
        self.asset("Assets/Main.unity", f"guid: {owner}")
        folder = self.asset("Assets/Art")
        self.asset("Assets/UI.spriteatlasv2", f"packable: {{fileID: 0, guid: {folder}}}")
        self.asset("Assets/Locale.asset", "m_Localized: " + self.ids[ART])
        result = self.trace("--path", ART)
        row = result["rows"][0]
        self.assertEqual(row["sharedControls"], {"-71": 2})
        self.assertEqual(row["atlases"], ["Assets/UI.spriteatlasv2"])
        self.assertEqual(result["owners"]["Assets/Card.prefab"]["incoming"], ["Assets/Main.unity"])
        sites = {s.get("gameObject"): s for s in row["sites"]}
        self.assertEqual(sites["Icon1"]["savedSizeDelta"], [28, 22])
        self.assertNotIn("savedSizeDelta", sites["Icon2"])
        self.assertEqual(sites["Icon3"]["localId"], "10")
        self.assertEqual(sites["Icon3"]["field"], "m_PressedSprite")
        self.assertEqual(sites[None]["field"], "m_Localized")
        self.assertEqual(row["sizeCheck"], "measure-peak")

    def test_ui_sharing_counts_unique_controls_and_keeps_other_evidence_separate(self):
        def graphic(i, label, parent, *fields):
            uses = "".join(f"  {key}: {{fileID: {local}, guid: {self.ids[ART]}, type: 3}}\n"
                           for key, local in fields)
            return f"""--- !u!1 &{i}
GameObject:
  m_Name: {label}
--- !u!224 &{i+10}
RectTransform:
  m_GameObject: {{fileID: {i}}}
  m_Father: {{fileID: {parent}}}
--- !u!114 &{i+20}
MonoBehaviour:
  m_GameObject: {{fileID: {i}}}
  m_Color: {{r: 1, g: 0, b: 1, a: 1}}
{uses}  m_Type: 1
"""
        direct = ("m_Sprite", -71)
        body = graphic(1, "Root", 0) + graphic(2, "Same", 11, direct, direct, ("m_PressedSprite", -71))
        self.asset("Assets/Wide.prefab", body + graphic(3, "Same", 11, ("m_Texture", -71),
                                                        ("m_Sprite", 99), ("bonusIcon", 99)))
        self.asset("Assets/Tall.prefab", body)
        self.asset("Assets/Main.unity", "m_Sprite: {fileID: -71, guid: " + self.ids[ART] + "}")
        self.asset("Assets/Page.uss", "x { background-image: url('Art/Icon.png'); }")
        self.asset("Assets/Icons.spriteatlasv2", "packable: {fileID: -71, guid: " + self.ids[ART] + "}")
        report = self.trace("--all-images")
        sharing = report["uiSharing"]
        self.assertEqual(sharing["counts"], dict(images=1, shared=1, acrossFiles=1,
                                                  controls=3, pairs=1, indirect=4))
        by_id = {item["localId"]: item for item in sharing["groups"]}
        group = by_id["-71"]
        self.assertEqual((group["controls"], group["owners"]), (3, 2))
        self.assertEqual(by_id["99"]["controls"], 1)
        self.assertEqual(by_id[None]["uses"][0]["kind"], "style")
        use = group["uses"][0]
        self.assertEqual(use["control"], "Root/Same")
        self.assertEqual(use["component"]["m_Type"], "1")
        self.assertIn("g: 0", use["component"]["m_Color"])
        self.assertEqual(sharing["pairs"], [dict(left=ART, right=OTHER, match="bytes", differences=["wrapU", "atlas"])])
        admitted = ui_sharing.for_gallery(self.game, dict(assets=[dict(path=ART)], target="WebGL"))
        self.assertEqual(admitted["groups"], sharing["groups"])
        self.assertFalse(admitted["pairs"])
        self.assertFalse(ui_sharing.for_gallery(self.game, dict(assets=[], target="WebGL"))["groups"])

    def test_matching_nine_slice_requires_identical_protected_samples(self):
        def panel(name, height, corner):
            image = Image.new("RGBA", (60, height), (42, 23, 0, 255))
            image.putpixel((0, 0), (42, 23, 0, corner))
            image.putpixel((59, height - 1), (42, 23, 0, 97))
            image.save(self.game / name)
        panel(ART, 22, 96)
        panel(OTHER, 32, 96)
        self.asset("Assets/Panel.uss", "a { background-image: url('Art/Icon.png'); }\n"
                                      "b { background-image: url('Shared.png'); }")
        result = self.trace("--all-images")["uiSharing"]
        self.assertEqual(result["counts"]["shared"], 0)
        pair, = result["pairs"]
        self.assertEqual(pair["match"], "slice")
        self.assertEqual(pair["sample"], dict(size=[5, 5], border=[2, 2, 2, 2]))
        panel(OTHER, 32, 95)
        changed = self.trace("--all-images")["uiSharing"]
        self.assertFalse(any(p["match"] == "slice" for p in changed["pairs"]))

    def test_routes_keep_fallback_and_authoring_and_missing_hits_never_mean_delete(self):
        self.image("Assets/Resources/Loose.png")
        self.image("Assets/Unbound.png")
        mat = self.asset("Assets/Thing.mat", "guid: " + self.ids[ART])
        self.asset("Assets/Widget.prefab", "guid: " + mat)
        self.asset("Assets/Preview.cs", '#if UNITY_EDITOR\nShow("Shared");\n#endif')
        roots = dict(live=[], remote=[], saved=[], fallback=["item"], test=[], authoring=["tool"])
        nodes = [dict(id="item", assets=["Assets/Widget.prefab"]), dict(id="tool", assets=[OTHER])]
        routes = self.evidence("routes.json", "unity-asset-routes/1", None, roots=roots, nodes=nodes, unresolved=[])
        rows = {r["path"]: r for r in self.trace("--all-images", "--routes", routes)["rows"]}
        self.assertEqual(rows[ART]["routes"]["fallback"], ["item", "Assets/Widget.prefab", "Assets/Thing.mat", ART])
        self.assertEqual(rows[ART]["retention"], "keep-live-route")
        self.assertEqual(rows[OTHER]["literalHints"], ["Assets/Preview.cs"])
        self.assertEqual(rows[OTHER]["literalSites"], [dict(file="Assets/Preview.cs", line=2)])
        self.assertEqual(rows[OTHER]["retention"], "preserve-authoring-or-test")
        self.assertEqual(rows["Assets/Resources/Loose.png"]["retention"], "check-owner-and-loader")
        self.assertEqual(rows["Assets/Unbound.png"]["retention"], "unresolved-no-reference")

    def test_sliced_center_and_indexed_fill_are_checked_independently(self):
        self.asset("Assets/Caps.png", settings="TextureImporter:\n  spriteMode: 1\n  spriteBorder: {x: 4, y: 0, z: 4, w: 0}\n")
        bar = Image.new("RGBA", (88, 12), "red")
        bar.putpixel((3, 1), (0, 0, 0, 0))
        bar.putpixel((85, 9), (1, 0, 0, 0))
        bar.save(self.game / "Assets/Caps.png")
        self.asset("Assets/Fill.png")
        fill = Image.new("P", (16, 16))
        fill.putpalette([12, 34, 56, 0, 0, 0])
        fill.save(self.game / "Assets/Fill.png", bits=1)
        report = self.trace("--path", "Assets/Caps.png", "--path", "Assets/Fill.png")
        frame, solid = report["rows"]
        self.assertEqual(frame["image"]["slicedBand"], {"border": [4, 0, 4, 0], "provisionalSize": [11, 12]})
        self.assertEqual(solid["image"]["solid"], [12, 34, 56, 255])
        self.assertIn("Assets/Fill.png", report["limitedComparisons"])

    def test_decorated_edges_are_trial_only_and_require_an_exact_flat_center(self):
        def check(name, image):
            path = f"Assets/{name}.png"
            self.asset(path, settings="TextureImporter:\n  spriteMode: 1\n  spriteBorder: {x: 0, y: 0, z: 0, w: 0}\n")
            image.save(self.game / path)
            return self.trace("--path", path)["rows"][0]["image"]

        strip = Image.new("RGBA", (48, 32), (8, 9, 10, 120))
        for x in range(strip.width):
            strip.putpixel((x, 0), (5 * x, 80, 200, 255))
        top = check("Top", strip)
        self.assertNotIn("slicedBand", top)
        self.assertEqual(top["singleAxisTrial"], {"border": [0, 0, 0, 2], "provisionalSize": [48, 5]})
        right = check("Right", strip.transpose(Image.Transpose.ROTATE_270))
        self.assertEqual(right["singleAxisTrial"], {"border": [0, 0, 2, 0], "provisionalSize": [5, 48]})
        strip.putpixel((7, 16), (8, 9, 10, 121))
        self.assertNotIn("singleAxisTrial", check("Broken", strip))

    def test_similarity_period_and_channels_only_nominate_candidates(self):
        self.image("Assets/Blue.png", color="blue")
        self.image("Assets/Large.png", size=128)
        self.image("Assets/Export.png", level=0)
        self.asset("Assets/Tile.png")
        tile = Image.new("RGB", (12, 4), "red")
        for x in range(0, 12, 3):
            tile.paste("green", (x, 0, x + 1, 4))
        tile.save(self.game / "Assets/Tile.png")
        self.asset("Assets/Mask.png")
        Image.new("I;16", (4, 4), 2049).save(self.game / "Assets/Mask.png")
        report = self.trace("--path", ART, "--path", "Assets/Tile.png")
        row, tile = report["rows"]
        matches = {m["path"]: m["match"] for m in row["alternatives"]}
        self.assertEqual(matches["Assets/Export.png"], "rgba")
        self.assertEqual(matches["Assets/Blue.png"], "alpha")
        self.assertEqual(matches["Assets/Large.png"], "similar")
        self.assertTrue(row["image"]["stretchBands"])
        self.assertEqual(tile["image"]["period"], [3, 1])
        self.assertIn("Assets/Mask.png", report["limitedComparisons"])

    def test_probe_and_peak_contract_are_independent_of_inventory(self):
        native = dict(path=ART, guid=self.ids[ART], incoming=[], width=32, height=32, format="ASTC_4x4",
                      observations=[dict(width=12, height=12, node="Avatar", u=1, v=1)])
        probe = self.evidence("probe.json", "unity-asset-probe/1", [native], project=str(self.game),
                              sampledFrames=15, target="WebGL", version="6000.3", resolvedOverflowAvailable=False)
        state = dict(state="detail", proof="Mounted detail camera", kind="draw", box=[16, 16], zoom=2, fit="stretch")
        record = dict(path=ART, guid=self.ids[ART], complete=True, coverage="Detail and list", uses=[state])

        def check():
            bounds = self.evidence("bounds.json", "unity-texture-bounds/1", [record], target="WebGL")
            return self.trace("--path", ART, "--probe", probe, "--bounds", bounds)["rows"][0]

        row = check()
        self.assertEqual(row["sizeCheck"], "import-already-limited")
        self.assertEqual(row["retention"], "keep-observed-binding")
        self.assertEqual(row["formatCheck"], "verify-alpha-and-shader-channels")
        self.assertEqual(row["textureReview"]["budget"]["peakCell"], [32, 32])
        state["zoom"] = 3
        self.assertEqual(check()["sizeCheck"], "import-below-peak")
        state["zoom"] = 1
        self.assertEqual(check()["sizeCheck"], "review-surviving-uses")
        record["complete"] = False
        self.assertEqual(check()["sizeCheck"], "measure-peak")
        self.assertIn("target", self.trace("--path", ART, "--probe", probe, "--target", "Android", fail=True))
        (self.game / "Assets/New.cs").write_text("changed")
        self.assertIn("match", self.trace("--path", ART, "--probe", probe, fail=True))

    def test_scope_is_explicit_and_never_accepts_mutation_flags(self):
        for args in ([], ["--path", "Assets/../A.png"], ["--path", "Assets/Missing.png"],
                     ["--all-images", "--path", ART], ["--path", ART, "--apply"], ["--path", ART, "--inventory", "old"]):
            with self.subTest(args=args):
                self.trace(*args, fail=True)
