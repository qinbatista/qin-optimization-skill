"""Exercise the installed game-wide review on small saved projects."""

import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

PACK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PACK / "unity-procedural-art-skill/scripts"))
from sweep_effects import atlas_hints, source_fingerprint, sweep
from image_review import check, prepare


class SweepTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name).resolve()
        for folder in ["Assets", "Packages", "ProjectSettings"]:
            (self.root / folder).mkdir()
        self.assets = self.root / "Assets"
        self.audit = self.root / "audit.json"

    def fixture(self):
        for name, color in [("A", "red"), ("B", "blue"), ("C", "green")]:
            Image.new("RGB", (8, 8), color).save(self.assets / f"{name}.png")
            (self.assets / f"{name}.png.meta").write_text("guid: " + name.lower()*32 + "\n")
        for name, enabled in [("Jet", 1), ("Tail", 0)]:
            (self.assets / (name + ".prefab")).write_text(
                "%YAML 1.1\n--- !u!198 &75\nParticleSystem:\n  mask: {guid: " + "b"*32 +
                "}\n  UVModule:\n    enabled: " + str(enabled) + "\n    tilesX: 2\n    tilesY: 2\n")
        stamp = source_fingerprint(self.root, direct=True)
        files = [dict(location="site", role=r, name=f"Build/app.{r}.gz", bytes=10, sha256="0"*64)
                 for r in ("data", "framework.js", "wasm")]
        files.append(dict(location="remote", role="bundle", name="fx.bundle", bytes=20))
        web = dict(profile="Release", target="WebGL", sourceInputsFingerprint=stamp, files=files,
                   packed={"Assets/A.png": 6, "Assets/B.png": 15},
                   byLocation={"site": {"Assets/A.png": 6, "Assets/B.png": 4}, "remote": {"Assets/B.png": 11}})
        return dict(project=str(self.root), sourceInputsFingerprint=stamp, target="WebGL", playerStatus="current",
                    rows=[dict(path=path) for path in web["packed"]],
                    player=dict(webgl=web, target="WebGL", coreBytes=30, deliveryBytes=50))

    def test_shared_texture_and_non_sheet_particle(self):
        self.audit.write_text(json.dumps(self.fixture()))
        with patch("subprocess.Popen", side_effect=AssertionError("No builds")):
            report = sweep(self.root, self.audit)
        b, a, unknown = report["images"]["rows"]
        self.assertEqual(b["effectHosts"], ["Assets/Jet.prefab", "Assets/Tail.prefab"])
        self.assertEqual(b["frameHosts"], ["Assets/Jet.prefab"])
        self.assertEqual(report["frames"]["owners"]["Assets/Jet.prefab"][0]["fileID"], "75")
        self.assertEqual([b["packedBytes"], a["packedBytes"], unknown["packedBytes"]], [15, 6, None])
        self.assertEqual(b["packedByLocation"], {"site": 4, "remote": 11})
        self.assertEqual(report["delivery"]["fileBytes"], {"site": 30, "remote": 20})

    def test_numbered_review_preserves_unknowns_and_never_auto_approves(self):
        (self.assets / "Unknown.exr").write_bytes(b"native importer required")
        (self.assets / "Emitter.prefab").write_text("ParticleSystem:\n  lengthInSec: 1\n")
        icons = self.root / "Packages" / "tools" / "Editor"
        icons.mkdir(parents=True)
        Image.new("RGB", (5, 8), "white").save(icons / "A.png")
        report = self.fixture()
        report["rows"][1]["packedBy"] = ["resources", "remote-addressables"]
        report["rows"].append(dict(path="Packages/game/OnlyInBuild.png", image={"width": 20}))
        self.audit.write_text(json.dumps(report))
        out = self.root / "review"
        with patch.dict("os.environ", UNITY_TASK_RUN=str(self.root)), patch(
                "subprocess.Popen", side_effect=AssertionError("No builds")):
            result = prepare(self.root, out, self.audit)
            with self.assertRaises(FileExistsError):
                prepare(self.root, out, self.audit)
        self.assertEqual(result["images"], 6)
        self.assertEqual(result["independentHosts"], 1)
        self.assertEqual(result["previewNotes"], 2)
        data = json.loads((out / "sweep.json").read_text())
        rows = data["images"]["rows"]
        self.assertEqual([row["number"] for row in rows], list(range(1, 7)))
        self.assertEqual(rows[0]["packedBytes"], 15)
        self.assertEqual(rows[0]["packedBy"], ["resources", "remote-addressables"])
        self.assertIn("check physical copies, locale and fallback", rows[0]["inspect"])
        self.assertTrue((out / rows[0]["sheet"]).is_file())
        self.assertEqual(check(self.root, out)["reviewed"], 0)
        self.assertEqual(check(self.root, out)["total"], 7)
        (self.assets / "Changed.png").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "Stale review"):
            check(self.root, out)

    def test_coverage_requires_exact_paths_and_records_for_trials(self):
        self.fixture()
        out = self.root / "review"
        with patch.dict("os.environ", UNITY_TASK_RUN=str(self.root)):
            with self.assertRaisesRegex(ValueError, "under UNITY_TASK_RUN"):
                prepare(self.root, self.assets / "review")
            prepare(self.root, out)
        path = out / "decisions.json"
        decisions = json.loads(path.read_text())
        rows = decisions["rows"]
        for item in rows:
            item.update(consumer="Menu", decision="kept", finding="Unique state", evidence="capture 1")
        for changed, error in [(rows[1:], "Missing paths"), (rows + rows[:1], "Duplicate input")]:
            path.write_text(json.dumps(dict(decisions, rows=changed)))
            with self.assertRaisesRegex(ValueError, error):
                check(self.root, out)
        for state in ("blocked", "candidate", "pending", "optimized", "reverted"):
            rows[0].update(decision=state)
            path.write_text(json.dumps(decisions))
            self.assertEqual(check(self.root, out)["reviewed"], 2)
        rows[0].update(before="old", after="old ", cost="larger")
        path.write_text(json.dumps(decisions))
        self.assertIn("use distinct A/B references", check(self.root, out)["outstanding"][rows[0]["path"]])
        rows[0].update(after="trial")
        path.write_text(json.dumps(decisions))
        self.assertIn("supply two nonempty capture files", check(self.root, out)["outstanding"][rows[0]["path"]])
        (out / "old").write_bytes((self.assets / "A.png").read_bytes())
        (out / "trial").hardlink_to(out / "old")
        self.assertIn("use distinct A/B references", check(self.root, out)["outstanding"][rows[0]["path"]])
        (out / "trial").unlink()
        (out / "trial").touch()
        self.assertEqual(check(self.root, out)["reviewed"], 2)
        (out / "trial").write_bytes((self.assets / "B.png").read_bytes())
        self.assertEqual(check(self.root, out)["reviewed"], 3)
        (out / "sweep.json").write_text("{}")
        with self.assertRaisesRegex(ValueError, "another sweep"):
            check(self.root, out)

    def test_pages_and_baseline_account_for_added_modified_and_retired_art(self):
        for i in range(21):
            Image.new("RGBA", (5, 5), (i, 30, 50, 255)).save(self.assets / f"art{i}.png")
        before, after = self.root / "original", self.root / "final"
        with patch.dict("os.environ", UNITY_TASK_RUN=str(self.root)):
            prepare(self.root, before)
            self.assertTrue((before / "images-002.png").is_file())
            (self.assets / "art20.png").rename(self.assets / "helper.png")
            Image.new("RGB", (4, 4), "yellow").save(self.assets / "art1.png")
            prepare(self.root, after, before=before)
        path = after / "decisions.json"
        decisions = json.loads(path.read_text())
        changes = {r["path"]: r["kind"] for r in decisions["rows"] if r["kind"] != "image"}
        self.assertEqual(changes, {"Assets/art1.png": "modified", "Assets/art20.png": "removed",
                                   "Assets/helper.png": "added"})
        for item in decisions["rows"]:
            item.update(consumer="Menu", decision="kept", finding="No change", evidence="frame 1")
        path.write_text(json.dumps(decisions))
        self.assertEqual(set(check(self.root, after)["outstanding"]), set(changes))

    def test_spine_page_headers_exclude_regions_and_unrelated_exports(self):
        (self.assets / "Burst.atlas.txt").write_text(
            "A.png\nsize:8,8\nregion.png\nbounds:0,0,8,8\n\nB.png\nsize:8,8\n")
        hosts = {"Assets/Burst.json": [dict(kind="spine")], "Assets/Other.json": [dict(kind="manual")]}
        self.assertEqual(atlas_hints(self.root, hosts),
                         {"Assets/A.png": ["Assets/Burst.json"], "Assets/B.png": ["Assets/Burst.json"]})

    def test_texture_free_effect_and_revision_change(self):
        (self.assets / "Trail.prefab").write_text("ParticleSystem:\n  lengthInSec: 1\n")
        report = sweep(self.root)
        self.assertIn("Assets/Trail.prefab", report["effects"]["owners"])
        self.assertEqual(report["images"]["rows"], [])
        self.assertIsNone(report["delivery"])
        with patch("sweep_effects.source_fingerprint", side_effect=[report["sourceInputsFingerprint"], "other"]):
            with self.assertRaisesRegex(ValueError, "Repeat all scans"):
                sweep(self.root)

    def test_reject_stale_wrong_target_and_inconsistent_build(self):
        data = self.fixture()
        for change in [dict(playerStatus="stale"), dict(project="another"), dict(target="Android"),
                       dict(sourceInputsFingerprint="old"), dict(player=dict(data["player"], deliveryBytes=21))]:
            with self.subTest(change=list(change)):
                self.audit.write_text(json.dumps(dict(data, **change)))
                with self.assertRaises(ValueError):
                    sweep(self.root, self.audit)
        files = data["player"]["webgl"]["files"]
        files.append(files[0])
        self.audit.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            sweep(self.root, self.audit)
