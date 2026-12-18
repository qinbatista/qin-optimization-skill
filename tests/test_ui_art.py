"""Exercise the shipped analyzer against exact, unsafe and native replay cases."""

from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
OWNER = "unity-ui-art-optimization-skill"
PACK = ROOT / OWNER
sys.path.insert(0, str(PACK / "scripts"))

from compact_ui import compact, extract, gradient_strip, read_png, shrink_sliced_band, split_icon
from replay import ART, align, compare, demo, digest, frame_example, from_plan, verify


class UiArtTests(unittest.TestCase):
    def test_existing_caps_keep_their_block_phase_on_both_axes(self):
        base = Image.new("RGBA", (160, 40), (61, 100, 46, 230))
        base.putpixel((19, 0), (0, 1, 0, 0))
        base.putpixel((140, 39), (42, 17, 91, 244))
        part = shrink_sliced_band(base, (20, 0, 20, 0), 4)
        self.assertEqual(part.size, (44, 40))
        self.assertEqual(part.getpixel((24, 39)), base.getpixel((140, 39)))
        flip = Image.Transpose.TRANSPOSE
        other = shrink_sliced_band(base.transpose(flip), (0, 20, 0, 20), 4)
        self.assertEqual(other.tobytes(), part.transpose(flip).tobytes())
        for caps in [(0, 0, 0, 0), (1, 1, 1, 1), (100, 0, 90, 0), (0, 0, -2, 0), (20.5, 0, 20, 0)]:
            with self.assertRaises(ValueError):
                shrink_sliced_band(base, caps)
        base.putpixel((77, 0), (61, 100, 46, 229))
        with self.assertRaisesRegex(ValueError, "nonuniform"):
            shrink_sliced_band(base, (20, 0, 20, 0), 4)

    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)

    def test_gradient_keeps_entire_varying_axis_and_repeats_only_across_it(self):
        original = read_png(ART / "gradient.png")
        line = read_png(ART / "column.png")
        for image, expected, modes in (
            (original, line, ("Repeat", "Clamp")),
            (original.transpose(Image.Transpose.TRANSPOSE),
             line.transpose(Image.Transpose.TRANSPOSE), ("Clamp", "Repeat")),
        ):
            with self.subTest(wrap=modes):
                part, info = gradient_strip(image)
                self.assertEqual(expected.size, part.size)
                self.assertEqual(expected.tobytes(), part.tobytes())
                self.assertEqual(modes, (info["wrapU"], info["wrapV"]))
                self.assertTrue(info["exactRGBA"])
                self.assertEqual(0, info["maxCompositeError"])
                self.assertEqual(image.tobytes(), part.resize(image.size, Image.Resampling.NEAREST).tobytes())

    def test_gradient_dither_is_opt_in_and_visible_detail_is_never_averaged_away(self):
        image = Image.new("RGBA", (11, 65), (20, 150, 200, 100))
        image.paste((40, 60, 80, 244), (0, 31, 11, 65))
        image.putpixel((1, 63), (41, 60, 80, 242))
        image.save(self.root / "input.png")
        with self.assertRaises(ValueError):
            gradient_strip(image)
        report = extract([self.root / "input.png"], self.root / "plan", "gradient", max_error=3)
        entry, = report["items"]
        self.assertFalse(entry["exactRGBA"])
        self.assertEqual("unverified", report["status"])
        self.assertLessEqual(entry["maxCompositeError"], 3)
        self.assertEqual((1, 65), entry["size"])
        self.assertEqual((40, 60, 80, 244), read_png(self.root / "plan" / entry["part"]).getpixel((0, 63)))
        for color in [(40, 60, 80, 230), (40, 60, 100, 244)]:
            image.putpixel((10, 64), color)
            with self.assertRaises(ValueError):
                gradient_strip(image, 3)

    def test_gradient_rejects_ambiguous_flat_invisible_and_already_narrow_art(self):
        image = Image.new("RGBA", (3, 4), "red")
        for sample in (image, Image.new("RGBA", (4, 4)), read_png(ART / "column.png"), read_png(ART / "frame.png")):
            with self.assertRaises(ValueError):
                gradient_strip(sample, 3)
        image.putpixel((0, 0), (255, 3, 0, 255))
        with self.assertRaises(ValueError):
            gradient_strip(image, 3)
        for invalid in (-1, 7, 1.5, True):
            with self.assertRaises(ValueError):
                gradient_strip(image, invalid)

    def test_gradient_requires_reproducible_part_and_correct_axis(self):
        source = self.root / "panel.png"
        source.write_bytes((ART / "gradient.png").read_bytes())
        source.with_suffix(".png.meta").write_text("source")
        report = extract([source], self.root / "out", "gradient")
        replay = self.root / "replay"
        replay.mkdir()
        data, = from_plan(replay, self.root / "out/plan.json", False)
        self.assertEqual(("Simple", "U"), (data["parts"][0]["type"], data["parts"][0]["repeatAxis"]))
        Image.new("RGBA", (1, 128), "red").save(self.root / "out" / report["items"][0]["part"])
        with self.assertRaisesRegex(ValueError, "line changed"):
            from_plan(replay, self.root / "out/plan.json", False)

    def test_one_pixel_rim_retains_guards_and_a_single_stretch_texel(self):
        sample, border = compact(read_png(ART / "frame.png"), "slice")
        self.assertEqual((5, 5), sample.size)
        self.assertEqual([2, 2, 2, 2], border)
        self.assertEqual(read_png(ART / "rim.png").tobytes(), sample.tobytes())

    def test_asymmetric_cuts_and_semitransparent_edges_are_preserved(self):
        image = Image.new("RGBA", (21, 15))
        image.paste((30, 15, 50, 128), (2, 1, 17, 12))
        sample, border = compact(image, "slice")
        self.assertEqual([3, 4, 5, 2], border)
        self.assertEqual((9, 7), sample.size)
        self.assertEqual((30, 15, 50, 128), sample.getpixel((3, 2)))

    def test_block_guards_come_from_four_corners_and_both_format_axes(self):
        cases = [
            ("rounded", (4, 4), (20, 20), [9, 9, 9, 9]),
            ("rounded", (8, 8), (24, 24), [9, 9, 9, 9]),
            ("asymmetric", (1, 1), (25, 29), [7, 11, 17, 17]),
            ("asymmetric", (6, 6), (30, 36), [7, 13, 19, 19]),
            ("asymmetric", (4, 8), (28, 40), [9, 17, 17, 17]),
            ("asymmetric", (12, 12), (48, 48), [13, 13, 25, 25]),
        ]
        for name, block, size, border in cases:
            with self.subTest(name=name, block=block):
                source = read_png(ART / f"{name}.png")
                result, cuts = compact(source, "slice", block)
                self.assertEqual((result.size, cuts), (size, border))
                left, bottom, right, top = cuts
                for x in (slice(left), slice(-right, None)):
                    for y in (slice(top), slice(-bottom, None)):
                        def corner(im):
                            return im.crop((x.indices(im.width)[0], y.indices(im.height)[0],
                                            x.indices(im.width)[1], y.indices(im.height)[1])).tobytes()
                        self.assertEqual(corner(source), corner(result))

    def test_guard_rejects_invalid_or_exhausted_bands(self):
        image = Image.new("RGBA", (12, 12))
        image.paste("white", (3, 3, 9, 9))
        for block in ((4, 4), (8, 8), (0, 1), (1, -1)):
            with self.subTest(block=block), self.assertRaises(ValueError):
                compact(image, "slice", block)

    def test_resolved_import_controls_reuse_and_cannot_be_replayed_on_changed_sources(self):
        plan = self.root / "probe.json"
        report = self.root / "imports.json"
        original = frame_example(self.root, "rounded")[0]
        plan.write_text(json.dumps(dict(frames=True, samples=[original] * 4)))
        items = [dict(original=original["original"], format=fmt, settings="bilinear",
                      blockWidth=b, blockHeight=b, sourceHash=digest(self.root / "rounded.png"))
                 for fmt, b in (("DXT5", 4), ("DXT5", 4), ("ASTC4", 4), ("ASTC6", 6))]
        report.write_text(json.dumps(dict(planHash="old", samples=items)))
        with self.assertRaisesRegex(ValueError, "fresh Unity"):
            align(self.root, self.root)
        report.write_text(json.dumps(dict(planHash=digest(plan), samples=items)))
        with redirect_stdout(io.StringIO()):
            align(self.root, self.root)
        cases = json.loads(plan.read_text())["samples"]
        self.assertEqual([s["size"] for s in cases], [[20, 20]] * 3 + [[30, 30]])
        self.assertEqual(len({s["parts"][0]["file"] for s in cases}), 3)
        self.assertEqual(cases[0]["parts"], cases[1]["parts"])
        with self.assertRaisesRegex(ValueError, "fresh Unity"):
            align(self.root, self.root)

    def test_published_caps_preserve_the_existing_border_through_alignment(self):
        source = ART / "rounded.png"
        out = self.root / "offline"
        plan = extract([source], out, "caps", caps=(16, 0, 16, 0))
        self.assertEqual(plan["items"][0]["size"], (35, 88))
        sample = frame_example(self.root, "rounded-caps")[0]
        self.assertEqual(sample["original"]["type"], "Sliced")
        probe = self.root / "probe.json"
        probe.write_text(json.dumps(dict(samples=[sample], frames=True)))
        profile = dict(original=sample["original"], sourceHash=digest(source), format="ASTC4",
                       blockWidth=4, blockHeight=4, settings="WebGL")
        (self.root / "imports.json").write_text(json.dumps(dict(planHash=digest(probe), samples=[profile])))
        with redirect_stdout(io.StringIO()):
            align(self.root, self.root)
        aligned = json.loads(probe.read_text())["samples"][0]
        self.assertEqual(aligned["size"], [36, 88])
        self.assertEqual(aligned["parts"][0]["border"], [16, 0, 16, 0])
        self.assertEqual(digest(self.root / "frame-1.png"), digest(ART / "rounded-caps.png"))

    def test_published_frame_captures_show_the_match_and_the_rejection(self):
        for name, block, differences in (("rounded", 4, 0), ("asymmetric", 6, 134)):
            part, _ = compact(read_png(ART / f"{name}.png"), "slice", (block, block))
            self.assertEqual(part.tobytes(), read_png(ART / f"{name}-slice.png").tobytes())
            before, after = (read_png(ART / "captures" / f"{name}-{s}.png") for s in ("before", "after"))
            count, peak, _ = compare(before, after)
            self.assertEqual((count, peak), (differences, int(bool(differences))))

    def test_frame_gate_rejects_a_single_seam_tint_missing_shot_and_stale_evidence(self):
        folder = self.root
        results = folder / "results"
        sample = frame_example(folder, "rounded")[0]
        part = "rounded-slice.png"
        (folder / part).write_bytes((ART / part).read_bytes())
        sample.update(parts=[dict(file=part)], sourceHash=digest(folder / "rounded.png"),
                      partHash=digest(folder / part))
        plan = folder / "probe.json"
        plan.write_text(json.dumps(dict(frames=True, aligned=True, samples=[sample])))
        for stage in ("before", "after"):
            (results / stage).mkdir(parents=True)
            (results / stage / "art").write_bytes(b"fixture")
        (results / "complete.sha256").write_text(digest(plan))
        for zoom in (50, 75, 100, 125):
            pad = 0 if zoom == 100 else 16
            size = tuple(sample[k] * zoom // 100 + pad for k in ("width", "height"))
            for bg in ("light", "dark"):
                image = Image.new("RGBA", size, "gold")
                image.putpixel((0, 0), (30, 60, 90, 255))
                for version in ("source", "before", "after"):
                    image.save(results / f"0-{zoom}-{bg}-{version}.png")
        decision = results / "comparison.json"
        with redirect_stdout(io.StringIO()):
            verify(folder, results)
            proof = json.loads(decision.read_text())
            self.assertEqual((proof["status"], len(proof["comparisons"])), ("matched", 8))
            target = results / "0-75-light-after.png"
            good = target.read_bytes()
            for fault in ("seam", "tint", "alpha"):
                bad = read_png(target)
                if fault == "seam":
                    ImageDraw.Draw(bad).line((15, 8, 15, 73), fill="black")
                elif fault == "tint":
                    bad.paste("red", (22, 21, 91, 46))
                else:
                    bad.putpixel((20, 20), (255, 215, 0, 254))
                bad.save(target)
                with self.subTest(fault=fault), self.assertRaisesRegex(SystemExit, "Keep originals"):
                    verify(folder, results)
                self.assertEqual(json.loads(decision.read_text())["status"], "keep-original")
                target.write_bytes(good)
            verify(folder, results)
            target.unlink()
            with self.assertRaises(FileNotFoundError):
                verify(folder, results)
            self.assertEqual(json.loads(decision.read_text())["status"], "keep-original")
            target.write_bytes(good)
            plan.write_text(plan.read_text() + " ")
            with self.assertRaisesRegex(ValueError, "stale"):
                verify(folder, results)

    def test_shared_samples_count_once_without_changing_originals(self):
        sources = []
        for index, size in enumerate(((47, 21), (68, 25))):
            image = Image.new("RGBA", size)
            ImageDraw.Draw(image).rectangle((0, 0, size[0] - 1, size[1] - 1), outline="white")
            path = self.root / f"{index}.png"
            image.save(path)
            sources.append(path)
        snapshots = [path.read_bytes() for path in sources]
        out = self.root / "parts"
        plan = extract(sources * 2, out, "slice")
        self.assertEqual(2, len(plan["items"]))
        self.assertEqual(1, len(list(out.glob("*.png"))))
        self.assertEqual(sum(map(len, snapshots)), plan["inputBytes"])
        self.assertEqual((out / plan["items"][0]["part"]).stat().st_size, plan["outputBytes"])
        with self.assertRaises(FileExistsError):
            extract(sources, out, "slice")
        self.assertEqual(snapshots, [path.read_bytes() for path in sources])

    def test_repeat_retains_phase_and_rejects_incomplete_or_damaged_patterns(self):
        image = read_png(ART / "back.png")
        tile, border = compact(image, "tile")
        self.assertEqual((16, 16), tile.size)
        self.assertEqual([0] * 4, border)
        self.assertEqual(read_png(ART / "tile.png").tobytes(), tile.tobytes())
        self.assertEqual((16, 21), compact(image.crop((3, 5, 67, 26)), "tile")[0].size)
        with self.assertRaises(ValueError):
            compact(image.crop((0, 0, 95, 95)), "tile")
        image.putpixel((32, 37), (255, 255, 255, 127))
        with self.assertRaises(ValueError):
            compact(image, "tile")

    def test_rejects_detail_at_the_cut_including_invisible_rgb(self):
        for color in ((0, 0, 0, 255), (0, 0, 0, 0)):
            image = read_png(ART / "frame.png")
            image.putpixel((48, 48), color)
            with self.assertRaises(ValueError):
                compact(image, "slice")

    def test_icon_separates_only_a_guarded_opaque_center_on_a_flat_plate(self):
        base = Image.new("RGBA", (24, 24), (50, 64, 80, 255))
        base.putpixel((0, 0), (50, 64, 80, 120))
        base.putpixel((12, 12), (246, 190, 75, 255))
        mask, patch, tint = split_icon(base, 12)
        self.assertEqual("#324050", tint)
        self.assertEqual((255, 255, 255, 120), mask.getpixel((0, 0)))
        self.assertEqual(base.getpixel((12, 12)), patch.getpixel((6, 6)))
        for pos in ((0, 3), (6, 6), (12, 12)):
            unsafe = base.copy()
            unsafe.putpixel(pos, (80, 40, 90, 110 if pos == (12, 12) else 255))
            with self.assertRaises(ValueError):
                split_icon(unsafe, 12)
        with self.assertRaises(ValueError):
            split_icon(base, 11)

    def test_icon_plan_groups_tints_rejects_bad_inputs_and_checks_source_hash(self):
        paths = []
        for n, color in enumerate(("teal", "blue")):
            image = Image.new("RGBA", (198, 198), color)
            image.paste("white", (55, 55, 143, 143))
            path = self.root / f"{n}.png"
            image.save(path)
            Path(str(path) + ".meta").write_text("fixture")
            paths.append(path)
        out = self.root / "parts"
        plan = extract(paths + [ART / "fox.png"], out, "icon", 94)
        self.assertEqual(1, len(plan["rejected"]))
        self.assertEqual(1, len({item["mask"] for item in plan["items"]}))
        self.assertEqual(2, len({item["part"] for item in plan["items"]}))
        staged = self.root / "staged"
        staged.mkdir()
        cases = from_plan(staged, out / "plan.json", True)
        self.assertEqual([198, 99] * 2, [case["width"] for case in cases])
        self.assertEqual(47, cases[1]["parts"][1]["side"])
        paths[0].write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "source changed"):
            from_plan(staged, out / "plan.json", True)

    def test_example_matches_the_native_capture_and_detects_one_rgb_change(self):
        cases = demo(self.root)
        self.assertEqual(18, len(cases))
        self.assertEqual(4, len({part["file"] for case in cases for part in case["parts"]}))
        for capture in (ART / "captures").glob("[0-9]*.png"):
            case = cases[int(capture.name.split("-")[0])]
            self.assertEqual(read_png(self.root / case["original"]["file"]).tobytes(), read_png(capture).tobytes())
        (self.root / "probe.json").write_text(json.dumps(dict(keepImports=False, samples=[cases[-1]])))
        for name in ("before", "after"):
            (self.root / name).mkdir()
            (self.root / name / "art").write_bytes(b"fixture")
            (self.root / f"0-{name}.png").write_bytes((ART / "captures" / f"17-{name}.png").read_bytes())
        with redirect_stdout(io.StringIO()):
            verify(self.root, self.root)
            image = read_png(self.root / "0-after.png")
            image.putpixel((0, 0), (254, 255, 255, 255))
            image.save(self.root / "0-after.png")
            with self.assertRaisesRegex(SystemExit, "1/255"):
                verify(self.root, self.root)
