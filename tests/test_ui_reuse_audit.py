"""Test the installed whole-project art audit, including conservative failure paths."""

import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "unity-ui-art-optimization-skill/scripts"
sys.path.insert(0, str(SCRIPTS))
from audit_example import create
from audit_report import check_family, packed_checks
from audit_ui import discover, fit_tint, layouts, shared, stage_case, write
from player_assets import embed_resolved_packages
from replay import ART, compare, digest, layer, read_png


def sheet(project, name, **overrides):
    with Image.open(project / name) as image:
        w, h = image.size
    return dict(dict(path=name, width=w, height=h, ppu=100, full=True, bordered=False, mips=1,
                     mode="Sprite", format="RGBA8", filter="Bilinear", wrap="Clamp/Clamp", blockX=1, blockY=1,
                     roots=["Main"], atlases=[]), **overrides)


class AuditTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.project = self.root / "source"
        create(self.project)
        self.images = self.project / "Assets/Resources"
        self.folder = self.root / "Project/Assets/UnityTest_A"
        self.folder.mkdir(parents=True)
        self.pattern = "Assets/Resources/pattern.png"

    def inventory(self):
        return dict(sheets=[sheet(self.project, p.relative_to(self.project).as_posix())
                            for p in sorted(self.images.glob("*.png"))],
                    bindings=[], target="WebGL", colorSpace="Gamma")

    def test_replay_inputs_and_native_capture_regression(self):
        result = discover(self.project, self.inventory())
        by_kind = {f["kind"]: f for f in result["families"]}
        self.assertEqual(7, len(result["rows"]))
        self.assertEqual(3, len(by_kind["tint"]["paths"]))
        self.assertEqual(2, len(by_kind["identical"]["paths"]))
        self.assertEqual([16, 16], result["rows"][self.pattern]["tile"]["size"])
        self.assertEqual(digest(ART / "pattern.png"), digest(self.project / self.pattern))
        for name, changed in (("pattern", False), ("highlight", True)):
            a, b = [read_png(ART / f"captures/{name}-{state}.png") for state in ("before", "after")]
            self.assertEqual(changed, compare(a, b)[0] > 0)
        self.assertEqual("#3487be", fit_tint(read_png(ART / "frame.png"), read_png(self.images / "blue.png")))

    def test_size_and_color_variants_without_matching_filenames(self):
        source = Image.new("RGBA", (120, 80), "#ffffff")
        source.paste("#444444", (20, 20, 100, 60))
        source.save(self.images / "one.png")
        other = Image.new("RGBA", (240, 160), "#ffaaaa")
        other.paste("#552222", (40, 40, 200, 120))
        other.save(self.images / "other.png")
        families = discover(self.project, self.inventory())["families"]
        self.assertTrue(any(f["kind"] == "similar" and {Path(n).name for n in f["paths"]} == {"one.png", "other.png"}
                            and "no-importer" in f["hold"] for f in families))

    def test_matching_rgba_cannot_override_wrap_atlas_or_import_scale(self):
        data = self.inventory()
        duplicate = next(r for r in data["sheets"] if "duplicate" in r["path"])
        duplicate.update(wrap="Repeat/Clamp", atlases=["Hud"], width=80)
        family = next(f for f in discover(self.project, data)["families"] if f["kind"] == "identical")
        self.assertEqual({"incompatible-imports", "different-atlases", "rescaled-import"}, set(family["hold"]))

    def test_repeat_is_separate_from_flat_one_axis_or_inexact_content(self):
        stripe = Image.new("RGBA", (100, 20), "blue")
        stripe.paste("orange", (0, 7, 100, 20))
        stripe.save(self.images / "stripe.png")
        stripe.putpixel((88, 5), (1, 0, 255, 255))
        stripe.save(self.images / "unique.png")
        Image.new("RGBA", (24, 24), "red").save(self.images / "solid.png")
        families = discover(self.project, self.inventory())["families"]
        kinds = lambda stem: {f["kind"] for f in families if "Assets/Resources/" + stem + ".png" in f["paths"]}
        self.assertTrue({"repeat", "strip"} <= kinds("stripe"))
        self.assertNotIn("repeat", kinds("unique"))
        noisy, = (f for f in families if f["kind"] == "gradient" and f["paths"][0].endswith("/unique.png"))
        self.assertIn("diagnostic", noisy)
        self.assertFalse(noisy["exactRGBA"])
        self.assertEqual(("Repeat", "Clamp"), (noisy["wrapU"], noisy["wrapV"]))
        exact, = (f for f in families if f["kind"] == "strip" and f["paths"][0].endswith("/stripe.png"))
        self.assertEqual("U", exact["repeatAxis"])
        self.assertEqual({"fill"}, kinds("solid"))

    def test_existing_reuse_respects_sub_sprite_identity_and_does_not_double_count_buttons(self):
        item = dict(asset=self.pattern, id="guid:1", width=20, height=20, tint="FFFFFFFF",
                    field="Image.m_Sprite", button="")
        button = dict(item, button="Button", field="Button.targetGraphic")
        other = dict(item, id="guid:2")
        self.assertFalse(list(shared([item, button, other])))
        group, = shared([item, button, dict(item, width=32, tint="123456FF"), other])
        self.assertEqual((2, 1, 2, 2), (group["graphics"], group["buttons"], len(group["sizes"]), len(group["tints"])))

    def test_replay_uses_control_size_and_composes_state_tint_once(self):
        sample = dict(original=layer("a"), width=56, height=56, parts=[layer("b", tint="#804020")])
        binding = dict(asset="a", owner="Hud", node="Go", field="Button.m_SpriteState.m_PressedSprite",
                       display="Simple", material="Default UI Material", tint="80FFFFAA", width=20, height=20)
        deferred = []
        original, control = list(layouts(sample, [binding, binding, dict(binding, height=0)], deferred))
        self.assertEqual([56, 56], original["renderSize"])
        self.assertEqual([20, 20], control["renderSize"])
        self.assertEqual("#80FFFFAA", control["original"]["tint"])
        self.assertEqual("#404020aa", control["parts"][0]["tint"])
        self.assertEqual(1, len(deferred))

    def test_native_pass_is_revoked_on_stale_capture_or_import_change(self):
        report = discover(self.project, self.inventory())
        report.update(inventoryHash="inventory")
        family = next(f for f in report["families"] if f["kind"] == "repeat" and self.pattern in f["paths"])
        case = self.folder / "Cases" / "pattern"
        case.parent.mkdir()
        stage_case(self.project, family, report["rows"], case)
        family = json.loads(json.dumps(family))  # The verifier consumes the saved plan.
        result = self.root / "comparisons/pattern"
        result.mkdir(parents=True)
        shutil.copytree(self.images, self.root / "Project/Assets/Resources")
        meta = self.root / "Project" / (self.pattern + ".meta")
        candidate = case / "candidate.png.meta"
        candidate.write_bytes(b"staged")
        paths = []
        for zoom in (50, 75, 100, 125):
            side = 128 * zoom // 100 + 16
            for surface in ("dark", "light"):
                for state in ("before", "after"):
                    path = result / f"0-{zoom}-{surface}-{state}.png"
                    read_png(ART / "captures/pattern-before.png").resize((side, side)).save(path)
                    paths.append(path)
        for label, content in (("before", b"large"), ("after", b"x")):
            path = result / label / "art"
            path.parent.mkdir()
            path.write_bytes(content)
            paths.append(path)
        proof = dict(plan=family["plan"], inventory="inventory", target="WebGL", colorSpace="Gamma",
                     vertices=[4] * 16, hashes=list(map(digest, paths)), importers=list(map(digest, (meta, candidate))))
        write(result / "proof.json", proof)
        def check():
            return check_family(self.root, self.folder, self.project, report, family)
        self.assertEqual("review-only", check()["status"])
        meta.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            check()
        shutil.copyfile(self.project / (self.pattern + ".meta"), meta)
        changed = read_png(paths[1])
        changed.putpixel((2, 2), (1, 2, 3, 255))
        changed.save(paths[1])
        with self.assertRaises(ValueError):
            check()
        proof["hashes"] = list(map(digest, paths))
        write(result / "proof.json", proof)
        self.assertEqual(("keep-original", 1), (check()["status"], check()["failed"]))
        paths[1].unlink()
        with self.assertRaises(OSError):
            check()

    def test_packed_neighbor_and_per_load_regressions_are_not_hidden_by_totals(self):
        def record(name, data):
            path = self.root / name
            path.write_bytes(data)
            return dict(path=name, sha256=digest(path))
        a, b = (record(label, (ART / f"captures/highlight-{label}.png").read_bytes()) for label in ("before", "after"))
        old, new, common = record("old", b"1234"), record("new", b"12"), record("both", b"123")
        manifest = self.root / "packed.json"
        receipt = dict(expected=1, plan="case", loads=[dict(label="single", before=[old], after=[new, common, common])],
                       pairs=[dict(label="neighbor", before=a, after=b)])
        write(manifest, receipt)
        check = packed_checks(self.root, manifest, "case")
        self.assertEqual(1, check["failed"])
        self.assertEqual((4, 5), (check["loads"][0]["before"], check["loads"][0]["after"]))
        with self.assertRaises(ValueError):
            packed_checks(self.root, manifest, "stale")
        write(manifest, dict(receipt, expected=2))
        with self.assertRaises(ValueError):
            packed_checks(self.root, manifest, "case")

    def test_cached_dependency_tests_follow_game_opt_in(self):
        package = "com.example.plugin"
        cached = self.project / "Library/PackageCache" / (package + "@abc")
        tests = cached / "Tests"
        tests.mkdir(parents=True)
        write(tests / "Sample.asmdef", dict(defineConstraints=["UNITY_INCLUDE_TESTS"]))
        write(cached / "package.json", dict(name=package, version="1.0"))
        write(self.project / "Packages/packages-lock.json", dict(dependencies={package: dict(source="registry", version="1.0")}))
        for enabled in (False, True):
            write(self.project / "Packages/manifest.json", dict(testables=[package] if enabled else []))
            output = self.root / str(enabled)
            output.mkdir()
            embed_resolved_packages(self.project, output)
            self.assertTrue((output / package / ("Tests" if enabled else "Tests~") / "Sample.asmdef").exists())
            self.assertTrue((tests / "Sample.asmdef").exists())


if __name__ == "__main__":
    unittest.main()
