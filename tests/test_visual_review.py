"""Portable fixtures. All names, pixels and bindings are synthetic."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "unity-game-assets-list-skill/scripts"))
sys.path.insert(0, str(ROOT / "unity-code-skill/scripts"))
from hidden_process import hidden_process_options
import visual_review
from visual_regions import extract, sprites


class VisualReviewTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        (self.root / "Assets").mkdir()
        self.rows = []
        self.view = dict(assets=[])

    def add(self, name, image, packed=True):
        path = "Assets/" + name
        image.save(self.root / path)
        self.rows.append(dict(path=path))
        if packed:
            self.view["assets"].append(dict(path=path))
        return path

    def review(self, **kw):
        before = {f: f.read_bytes() for f in self.root.rglob("*") if f.is_file()}
        data = visual_review.build(self.root, self.rows, self.view, **kw)
        self.assertEqual(before, {f: f.read_bytes() for f in self.root.rglob("*") if f.is_file()})
        self.assertEqual(data["counts"]["images"], len(data["sources"]))
        return json.loads(json.dumps(data))

    def test_frames_change_size_and_buttons_change_glyph_without_names_or_bindings(self):
        for i, size in enumerate(((400, 100), (380, 250), (200, 370))):
            image = Image.new("RGBA", size)
            draw = ImageDraw.Draw(image)
            draw.rounded_rectangle((0, 0, size[0]-1, size[1]-1), radius=18,
                                   fill="#392210", outline="gold", width=5)
            self.add(f"p{i}.png", image, i != 2)
        for i in range(4):
            image = Image.new("RGBA", (100, 100))
            draw = ImageDraw.Draw(image)
            draw.polygon([(50, 0), (99, 50), (50, 99), (0, 50)], fill="navy" if i else "yellow")
            draw.rectangle((34 + i*4, 32, 66, 69), fill="white" if i else "black")
            self.add(f"x{i}.png", image)
        result = self.review(project_wide=True)
        self.assertEqual(result["counts"]["packed"], 6)
        self.assertEqual(len(self.view["assets"]), 6)
        self.assertEqual({r["kind"]:len(r["members"]) for r in result["proposals"]
                          if r["kind"] in ("corners", "plate")}, {"corners": 3, "plate": 4})
        self.assertNotIn("Assets/p2.png", json.dumps(self.review()))

    def test_final_package_groups_exclude_loose_identical_pixels_before_ranking(self):
        picture = Image.new("RGBA", (140, 180), "tomato")
        a, b, draft = (self.add(name + ".png", picture) for name in ("local", "remote", "draft"))
        loose = self.add("copy.png", picture, False)
        self.view.update(target="WebGL", webgl=dict(byLocation=dict(site={a: 90000}, remote={a: 0, b: 81000})))
        result = self.review()
        self.assertEqual({s["path"] for s in result["sources"]}, {a, b})
        self.assertNotIn(loose, json.dumps(result))
        self.assertNotIn(draft, json.dumps(result))
        group, = (p for p in result["proposals"] if p["kind"] == "exact")
        self.assertEqual(len(group["members"]), 2)
        self.assertEqual(group["cost"]["packedBytes"], 171000)
        self.assertEqual(result["counts"]["cleanup"], 0)
        self.view["webgl"]["byLocation"]["remote"].pop(b)
        self.assertFalse(any(p["kind"] == "exact" for p in self.review()["proposals"]))
        self.view.pop("webgl")
        with self.assertRaisesRegex(ValueError, "final WebGL"):
            self.review()

    def test_repeated_strip_preserves_icons_and_ignores_single_sprite_alias(self):
        image = Image.new("RGBA", (500, 80))
        draw = ImageDraw.Draw(image)
        for i in range(5):
            x = 100*i
            draw.rectangle((x, 0, x+88, 79), fill="#400000", outline="gold", width=6)
            draw.ellipse((x+29, 27, x+40+i*4, 54), fill="gold")
        name = self.add("sheet.png", image)
        (self.root / (name + ".meta")).write_text(
            "  spriteMode: 1\n    sprites:\n    - name: stale\n      name: whole\n"
            "      rect:\n        x: 0\n        y: 0\n        width: 500\n        height: 80\n")
        data = self.review()
        self.assertEqual(data["counts"]["regions"], 0)
        self.assertEqual([(p["kind"], len(p["members"])) for p in data["proposals"]], [("tiles", 5)])

    def test_rotated_spine_page_matches_across_atlases_but_not_similar_names(self):
        banner = Image.new("RGBA", (72, 16), "orange")
        banner.putpixel((4, 9), (0, 73, 255, 255))
        for i in range(4):
            source = banner.copy()
            if i == 3:
                source.putpixel((4, 9), (0, 73, 254, 255))
            if i == 1:
                source = source.transpose(Image.Transpose.ROTATE_90)
            canvas = Image.new("RGBA", (96, 100+i))
            canvas.paste(source, (2, 3))
            self.add(f"page{i}.png", canvas)
            desc = f"Assets/s{i}.atlas.txt"
            (self.root / desc).write_text("other.png\nsize:1,1\n\n" + f"page{i}.png\nsize:96,{100+i}\n"
                                         + f"name{i}\nbounds:2,3,72,16\nrotate:{90 if i==1 else 0}\n"
                                         + "broken\nbounds:-1,0,500,10\n")
            self.rows.append({"path": desc})
        data = self.review()
        self.assertEqual(data["counts"]["regions"], 4)
        group, = (p for p in data["proposals"] if p["kind"] == "banner")
        self.assertEqual([m["region"] for m in group["members"]], ["name0", "name1", "name2"])
        self.assertEqual(len({m["preview"] for m in group["members"]}), 1)
        self.assertEqual(group["score"], 100)

    def test_unity_rectangles_use_bottom_left_and_reject_out_of_bounds(self):
        text = ("\n    sprites:\n    - serializedVersion: 2\n      name: lower right\n"
                "      rect:\n        serializedVersion: 2\n        x: 10\n        y: 2\n"
                "        width: 5\n        height: 4\n    outline: []")
        image = Image.new("RGBA", (16, 10))
        image.putpixel((10, 4), (3, 4, 5, 6))
        name, part, coords = next(extract(image, sprites(text, 10)))
        self.assertEqual((name, coords, part.getpixel((0, 0))), ("lower right", [10, 4, 5, 4, 0], (3, 4, 5, 6)))
        self.assertFalse(list(extract(image, sprites(text, 99))))

    def test_shader_and_vfx_need_distinct_evidence_and_corrupt_files_stay_visible(self):
        self.add("g.png", Image.linear_gradient("L").convert("RGBA"))
        image = Image.new("RGBA", (90, 90))
        ImageDraw.Draw(image).polygon([(8, 0), (12, 28), (69, 45)], fill="orange")
        self.add("spark.png", image)
        self.add("spark_blank.png", Image.new("RGBA", (90, 90)))
        (self.root / "Assets/bad.png").write_bytes(b"incomplete")
        self.rows.append({"path": "Assets/bad.png"})
        self.view["assets"].append({"path": "Assets/bad.png"})
        result = self.review()
        self.assertEqual(result["counts"]["skipped"], 1)
        self.assertEqual({p["method"] for p in result["proposals"]}, {"shader", "vfx"})
        self.assertFalse(any("blank" in str(p) for p in result["proposals"]))

    def test_opaque_rectangles_without_matching_content_are_not_a_cluster(self):
        self.add("a.png", Image.new("RGBA", (64, 64), "red"))
        self.add("b.png", Image.new("RGBA", (64, 64), "blue"))
        self.assertEqual(self.review()["counts"]["clusters"], 0)
        self.assertEqual(visual_review.build(self.root, [], {"assets":[]})["proposals"], [])

    @unittest.skipUnless(shutil.which("node"), "Node is required for the private gallery")
    def test_navigation_search_method_filters_and_preview(self):
        subprocess.run(["node", str(ROOT / "tests/visual_review_fixture.cjs"),
                        str(ROOT / "unity-game-assets-list-skill/assets")],
                       cwd=self.root, check=True, timeout=15, **hidden_process_options())

    def test_file_equality_is_distinct_from_identical_pixels_and_similar_designs(self):
        a = Image.new("RGBA", (56, 56), "tomato")
        self.add("a.png", a)
        self.add("b.png", a)
        b = Image.new("RGBA", (64, 64), "orange")
        self.add("c.png", b)
        path = self.add("d.png", b)
        b.save(self.root / path, compress_level=0)
        groups = self.review()["proposals"]
        exact = [row for row in groups if row["kind"] == "exact"]
        self.assertEqual({row["members"][0]["path"]: row["sameBytes"] for row in exact},
                         {"Assets/a.png": True, "Assets/c.png": False})
        self.assertTrue(all(row["score"] == 100 for row in exact))
        self.assertFalse(any("sameBytes" in row for row in groups if row["kind"] != "exact"))

    @unittest.skipUnless(sys.platform == "darwin" and shutil.which("clang"), "Requires macOS WebKit and clang")
    def test_dense_suggestion_grid_keeps_every_caption_below_its_images(self):
        from player_gallery import page_template

        probe = self.root / "measure"
        env = dict(os.environ, TMPDIR=str(self.root), TEMP=str(self.root), TMP=str(self.root))
        subprocess.run(["clang", "-fobjc-arc", "-fblocks", "-framework", "Cocoa", "-framework", "WebKit",
                        str(ROOT / "tests/visual_review_layout.m"), "-o", str(probe)],
                       cwd=self.root, env=env, check=True, timeout=60)
        icon = visual_review.thumb(Image.new("RGBA", (48, 48), "orange"))
        members = [dict(path=f"Assets/button{i}.png", dimensions=[48, 48], preview=icon) for i in range(4)]
        group = dict(kind="plate", method="ui", members=members, score=99, frames=[], priority=True,
                     cost=dict(files=4, sourceBytes=90000000, packedBytes=400000), reason="commonPart")
        art = dict(schema=visual_review.SCHEMA, counts=dict(images=4), sources=members, proposals=[group] * 36)
        for locale, width, height in (("zh", 1280, 800), ("zh", 950, 968), ("en", 768, 1024), ("zh", 390, 844), ("en", 320, 568)):
            with self.subTest(locale=locale, width=width):
                assets = [dict(m, bytes=17_692_500, includedBy=["resources"]) for m in members]
                build = dict(byLocation=dict(site={m["path"]: 100000 for m in members}, remote={}),
                             files=[dict(name="local", location="site", bytes=10_340_000),
                                    dict(name="remote", location="remote", bytes=12_290_000)])
                view = dict(platformReview=True, assets=assets, scenes=[], visualReview=art, title="Fixture",
                            target="WebGL", locale=locale, webgl=build)
                html = page_template(view).replace("<script>", '<script>location.hash="plan";', 1)
                page = self.root / "fixture.html"
                page.write_text(html, encoding="utf-8")
                subprocess.run([str(probe), str(page), str(width), str(height)],
                               cwd=self.root, env=env, check=True, timeout=20)

    def test_advice_covers_all_detectors(self):
        ui = (ROOT / "unity-game-assets-list-skill/assets/visual-review.js").read_text(encoding="utf-8")
        for kind in visual_review.PRIORITY:
            self.assertIn("    " + kind + ": [", ui)
