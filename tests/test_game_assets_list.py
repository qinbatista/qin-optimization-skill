"""Package-backed membership, lossless comparison and failure boundaries."""

import csv
import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "unity-game-assets-list-skill/scripts"))
from artwork_sources import bind_styles, photoshop_exports
from audit_package import duplicate_textures, main as audit_main, mb
from asset_groups import game_asset_list, sdk_sample
from build_sources import build_source_sizes, player_sources
from compare_aab import compare
from gallery import write_gallery
from payload_sizes import PackedSizes
from inventory import generate
from media import encode_candidate, review_texture
from player_gallery import content_sizes, write_site
from player_assets import SourceInputsChanged, copy_inventory_tree, prepare_addressables_receipt, publish_complete_report, seed_import_cache, source_fingerprint, temporary_editor_sources
from review_package import main as review_main
from scene_assets import lookup_scene, scene_guids


class GameAssetsListTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.workspace = Path(workspace.name)
        self.package = self.workspace / "game.aab"
        self.output = self.workspace / "gallery"
        self.args = SimpleNamespace(package=self.package, out=self.output, title="A < B", language="en")
        self.args.compare_aab = False
        self.args.project = self.args.revision = self.args.build_result = self.args.player_log = None

    def test_standalone_site_binds_previews_and_keeps_only_matching_package_facts(self):
        game = self.workspace / "Example"
        for directory in ("Assets", "Packages", "ProjectSettings"):
            (game / directory).mkdir(parents=True)
        (game / "ProjectSettings/ProjectSettings.asset").write_text(
            "  applicationIdentifier:\n    iPhone: com.example.game\n", encoding="utf-8")
        art = game / "Assets/Art.png"
        Image.new("RGBA", (48, 32), "green").save(art)
        row = {"path": "Assets/Art.png", "type": "Texture2D", "bytes": art.stat().st_size,
               "includedBy": ["resources"], "sceneIndices": [], "preview": "https://invalid.example"}
        inventory = {
            "schema": "unity-player-assets/1", "editorVersion": "6000", "target": "Android", "profile": "",
            "capturedAt": "2026-01-01", "issues": [], "scenes": [], "addressableScenes": [], "assets": [row],
            "sourceInputsFingerprint": source_fingerprint(game, direct=True),
        }
        ipa = {"status": "complete", "buildNumber": "4", "marketingVersion": "1.0", "reservedAt": "2026-01-01",
               "packagePath": "private/secret.ipa", "packageSizeBytes": 555, "packageSha256": "a" * 64}
        config = {"documentType": "app-store-connect-testflight", "private": "credential",
                  "identity": {"projectKey": game.name, "platform": "IOS", "bundleId": "com.example.game"},
                  "buildNumbers": {"lastUploaded": "4", "reservations": {"one": ipa}}}
        receipt = self.workspace / "testflight.json"
        receipt.write_text(json.dumps(config))
        output = self.workspace / "site.html"
        self.assertEqual(write_site(inventory, output, project=game, title="</script> &", testflight=receipt),
                         (1, art.stat().st_size))
        page = output.read_text(encoding="utf-8")
        self.assertNotIn("credential", page)
        self.assertNotIn("secret.ipa", page)
        self.assertNotIn("https://invalid.example", page)
        view = json.loads(re.search(r'id="data">(.+?)</script>', page)[1])
        self.assertEqual(view["title"], "</script> &")
        self.assertEqual(view["ipa"]["bytes"], 555)
        self.assertEqual(view["assets"][0]["dimensions"], [48, 32])
        self.assertTrue(view["assets"][0]["preview"].startswith("data:image/webp;base64,"))
        for change in ({"assets": [row, row]}, {"issues": ["addressables-incomplete"]},
                       {"assets": [dict(row, path="Assets/../Art.png")]},
                       {"assets": [dict(row, sceneIndices=[0])]}, {"sourceChangedDuringCapture": True}):
            with self.assertRaises(ValueError):
                write_site({**inventory, **change}, output)
        config["identity"]["bundleId"] = "another.game"
        receipt.write_text(json.dumps(config))
        with self.assertRaisesRegex(ValueError, "bundle ID"):
            write_site(inventory, output, project=game, testflight=receipt)
        art.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "no longer matches"):
            write_site(inventory, output, project=game)
        self.assertEqual(output.read_text(encoding="utf-8"), page)

    def test_content_texture_bytes_require_matching_manifest_and_unique_ownership(self):
        report = {"addressablesEvidence": "staged-files", "captureMode": "isolated", "target": "Android",
                  "assets": [{"path": name, "includedBy": ["local-addressables"]} for name in ("a", "b")]}
        (self.workspace / "player-assets.json").write_text(json.dumps(report))
        library = self.workspace / "Project/Library"
        path = library / "BuildHistory/example"
        output = library / "com.unity.addressables/aa/Android"
        path.mkdir(parents=True)
        output.mkdir(parents=True)
        (output / "content0.archive").write_bytes(b"archive")
        (output / "content1.archive.tmp").write_bytes(b"partial")
        manifest = "a" * 32
        (output / "BuildManifestHash.txt").write_text(manifest)
        (path / "BuildReportSummary.json").write_text(json.dumps({
            "BuildTypeName": "ContentDirectory", "BuildResultName": "Succeeded", "TotalErrors": 0,
            "PlatformName": "Android", "BuildManifestHash": manifest, "OutputPath": str(output)}))
        layout = {"Version": 3, "BuildManifestHash": manifest,
                  "SerializedFiles": [{"ArtifactIndex": 0, "SourceAssets": ["a"]},
                                      {"ArtifactIndex": 1, "SourceAssets": ["a", "b"]}],
                  "BinaryArtifacts": [
                      {"Index": 0, "Category": "contentfile", "Size": 4, "ArtifactReferences": [2, 2, 3]},
                      {"Index": 1, "Category": "contentfile", "Size": 8, "ArtifactReferences": [3]},
                      {"Index": 2, "Category": "texture", "Size": 100, "ContentHash": "b" * 32},
                      {"Index": 3, "Category": "texture", "Size": 350, "ContentHash": "c" * 32}]}
        (path / "ContentLayout.json").write_text(json.dumps(layout))
        self.assertEqual(content_sizes(report, self.workspace), {
            "textureBytes": 450, "archiveBytes": 7, "unassignedBytes": 350, "byPath": {"a": 100}})
        (output / "BuildManifestHash.txt").write_text("d" * 32)
        self.assertIsNone(content_sizes(report, self.workspace))
        with self.assertRaisesRegex(ValueError, "different scan"):
            content_sizes({**report, "target": "iOS"}, self.workspace)

    @unittest.skipUnless(shutil.which("node"), "Node is required for the browser ZIP reader")
    def test_browser_zip_directory_reconciles_to_archive_and_rejects_wrong_manifests(self):
        reader = PROJECT / "unity-game-assets-list-skill/assets/package-members.js"
        with zipfile.ZipFile(self.package, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("BundleConfig.pb", b"config")
            archive.writestr("base/manifest/AndroidManifest.xml", b"manifest")
            archive.writestr("base/assets/bin/Data/shared.bundle", b"data" * 500)
            archive.comment = b"example"
        with zipfile.ZipFile(self.package) as archive:
            compressed = sum(item.compress_size for item in archive.infolist())
        script = reader.read_text(encoding="utf-8") + """
const tr = en => en;
const assert = require("node:assert/strict");
const bytes = require("fs").readFileSync(process.argv[1]);
const file = Object.assign(new Blob([bytes]), {name:"game.aab"});
(async () => {
  const result = await packageMembers(file);
  assert.equal(result.items.length, 3);
  assert.equal(result.compressed, Number(process.argv[2]));
  assert.equal(result.structure + result.compressed, bytes.length);
  assert.equal(result.items[2].expanded, 2000);
  assert.equal(result.items[2].group, "unity");
  await assert.rejects(packageMembers(Object.assign(file, {name:"game.apk"})));
  await assert.rejects(packageMembers(new Blob([bytes.subarray(0, -1)])));
})().catch(error => { console.error(error); process.exitCode = 1; });
"""
        subprocess.run(["node", "-e", script, self.package, str(compressed)], check=True)

    def test_scene_id_selects_exact_scene_and_shared_assets_by_index(self):
        receipt = {
            "schema": "unity-player-assets/1", "target": "Android", "capturedAt": "2026-12-10T00:00:00Z",
            "issues": [], "scenes": ["Assets/Story/Game.unity"],
            "addressableScenes": ["Assets/Challenge/Game.unity"], "sceneGuids": ["a" * 32, "b" * 32],
            "assets": [
                {"path": "Assets/Shared.png", "bytes": 12, "sceneIndices": [0, 1]},
                {"path": "Assets/Boss.png", "bytes": 8, "sceneIndices": [1]},
                {"path": "Assets/Story.png", "bytes": 6, "sceneIndices": [0]},
            ],
        }
        lookup = lookup_scene(receipt, "gold-rush:" + "B" * 32)
        self.assertEqual(lookup["sceneId"], "gold-rush:" + "b" * 32)
        self.assertEqual(lookup["scenePath"], "Assets/Challenge/Game.unity")
        self.assertEqual((lookup["bytes"], lookup["count"]), (20, 2))
        self.assertEqual([row["path"] for row in lookup["assets"]], ["Assets/Shared.png", "Assets/Boss.png"])
        with self.assertRaisesRegex(ValueError, "repeated scene GUIDs"):
            lookup_scene({**receipt, "sceneGuids": ["b" * 32] * 2}, "b" * 32)

    def test_scene_id_recovers_legacy_guid_from_existing_scene_metadata(self):
        path = self.workspace / "Assets/Game.unity"
        path.parent.mkdir()
        path.touch()
        metadata = path.with_name("Game.unity.meta")
        metadata.write_text("fileFormatVersion: 2\nguid: " + "c" * 32 + "\n", encoding="utf-8")
        receipt = {
            "schema": "unity-player-assets/1", "target": "Android", "capturedAt": "2026-12-10T00:00:00Z",
            "issues": [], "scenes": ["Assets/Game.unity"],
            "assets": [
                {"path": "Assets/Scene.png", "bytes": 16, "includedBy": ["scene"]},
                {"path": "Assets/Resource.png", "bytes": 24, "includedBy": ["resources"]},
            ],
        }
        lookup = lookup_scene(receipt, "c" * 32, self.workspace)
        self.assertEqual((lookup["scenePath"], lookup["bytes"], lookup["count"]), ("Assets/Game.unity", 16, 1))
        path.unlink()
        self.assertEqual(scene_guids(receipt, self.workspace), [None])
        with self.assertRaisesRegex(ValueError, "absent from this inventory"):
            lookup_scene(receipt, "c" * 32, self.workspace)

    def test_direct_export_reuses_addressables_evidence_only_for_the_same_saved_inputs(self):
        project = self.workspace / "Game"
        for directory in ("Assets/Editor", "Packages", "ProjectSettings"):
            (project / directory).mkdir(parents=True)
        asset = project / "Assets" / "Local.png"
        asset.write_bytes(b"project asset")
        fingerprint = source_fingerprint(project)
        stable = source_fingerprint(project, direct=True)
        receipt = {
            "schema": "unity-player-assets/1", "sizeBasis": "source-file", "sourceFingerprint": fingerprint,
            "sourceInputsFingerprint": stable, "sourceChangedDuringCapture": False,
            "editorVersion": "6000.6.12f1", "target": "Android", "profile": "", "issues": [],
            "addressablesEvidence": "packing-plan",
            "assets": [
                {"path": "Assets/Local.png", "includedBy": ["local-addressables", "scene"]},
                {"path": "Assets/Other.png", "includedBy": ["scene"]},
            ],
        }
        evidence = self.workspace / "prior.json"
        raw = json.dumps(receipt).encode()
        evidence.write_bytes(raw)

        editor = project / "Assets" / "Editor"
        with temporary_editor_sources(project):
            (probe,) = editor.iterdir()
            self.assertTrue((probe / "UnityPlayerAssetReport.cs").is_file())
            probe.with_suffix(".meta").write_text("task-owned metadata", encoding="utf-8")
        self.assertEqual(list(editor.iterdir()), [])
        self.assertEqual(source_fingerprint(project, direct=True), stable)
        staged, digest = prepare_addressables_receipt(evidence, self.workspace, source_fingerprint(project), stable)
        self.assertEqual(json.loads(staged.read_bytes())["localAddressables"], ["Assets/Local.png"])
        self.assertEqual(digest, hashlib.sha256(raw).hexdigest())

        asset.write_bytes(b"changed project asset")
        with self.assertRaisesRegex(ValueError, "saved inputs"):
            prepare_addressables_receipt(evidence, self.workspace, source_fingerprint(project),
                                        source_fingerprint(project, direct=True))

    def test_inventory_refresh_preserves_output_after_native_failure_or_changed_inputs(self):
        report = {"issues": [], "sourceChangedDuringCapture": False, "assets": [{"bytes": 42}]}
        output = self.workspace / "inventory.json"
        publish_complete_report(output, report)
        previous = output.read_bytes()
        failure = {**report, "issues": ["addressables-incomplete"], "addressablesDiagnostic": "Shared texture has no shipping dependency"}
        with self.assertRaisesRegex(ValueError, "Shared texture has no shipping dependency"):
            publish_complete_report(output, failure)
        with self.assertRaises(SourceInputsChanged):
            publish_complete_report(output, {**report, "sourceChangedDuringCapture": True})
        self.assertEqual(output.read_bytes(), previous)
        publish_complete_report(output, {**report, "assets": [{"bytes": 57}]})
        self.assertEqual(json.loads(output.read_bytes())["assets"], [{"bytes": 57}])
        self.assertEqual(list(self.workspace.glob("*.tmp")), [])

    @unittest.skipUnless(sys.platform == "darwin", "macOS import cache cloning")
    def test_inventory_clones_closed_project_import_cache_into_the_scan(self):
        project = self.workspace / "Game"
        library = project / "Library"
        (library / "DataStore").mkdir(parents=True)
        (library / "ArtifactDB").write_bytes(b"artifact database")
        (library / "SourceAssetDB").write_bytes(b"source database")
        (library / "DataStore" / "data").write_bytes(b"imported bytes")
        receiver = self.workspace / "Snapshot"
        (receiver / "Library").mkdir(parents=True)
        seed_import_cache(project, receiver)
        copy = receiver / "Library" / "DataStore" / "data"
        self.assertEqual(copy.read_bytes(), b"imported bytes")
        copy.write_bytes(b"isolated edits")
        self.assertEqual((library / "DataStore" / "data").read_bytes(), b"imported bytes")

        (project / "Temp").mkdir()
        (project / "Temp/UnityLockfile").touch()
        another = self.workspace / "BusySnapshot"
        (another / "Library").mkdir(parents=True)
        seed_import_cache(project, another)
        self.assertEqual(list((another / "Library").iterdir()), [])

    def test_inventory_input_copy_preserves_asset_bytes_and_excludes_git(self):
        original = self.workspace / "Source"
        nested = original / "Nested"
        nested.mkdir(parents=True)
        asset = nested / "Probe.bytes"
        asset.write_bytes(b"saved input")
        clean = self.workspace / "Snapshot"
        copy_inventory_tree(original, clean, exclude_git=True)
        self.assertEqual((clean / "Nested/Probe.bytes").read_bytes(), asset.read_bytes())
        (clean / "Nested/Probe.bytes").write_bytes(b"disposable edit")
        self.assertEqual(asset.read_bytes(), b"saved input")
        (nested / ".git").write_text("git metadata", encoding="utf-8")
        with_git = self.workspace / "OtherSnapshot"
        copy_inventory_tree(original, with_git, exclude_git=True)
        self.assertEqual((with_git / "Nested/Probe.bytes").read_bytes(), asset.read_bytes())
        self.assertFalse((with_git / "Nested/.git").exists())

    def test_fresh_review_only_reads_the_requested_output_after_the_builder_succeeds(self):
        project = self.workspace / "Test Game"
        for inputs in ("Assets", "Packages", "ProjectSettings"):
            (project / inputs).mkdir(parents=True)
        builder = self.workspace / "test_builder.py"
        builder.write_text(
            'from pathlib import Path\n'
            'import sys\n'
            'from zipfile import ZipFile\n'
            'package, project, result = sys.argv[1:]\n'
            'path = Path(package)\n'
            'assert Path(project).name == "Test Game"\n'
            'assert path.parent.parent == Path.cwd() and not path.exists()\n'
            'if result != "missing":\n'
            '    with ZipFile(path, "w") as archive:\n'
            '        if result != "wrong-format":\n'
            '            archive.writestr("Payload/Test.app/Info.plist", "test fixture")\n'
            '        archive.writestr("Payload/Test.app/Resources/Probe.bytes", b"emitted in this run")\n'
            'sys.exit(7 if result == "failed" else 0)\n',
            encoding="utf-8",
        )

        def arguments(work, outcome):
            return ["--project", str(project), "--format", "ipa", "--work", str(work),
                    "--", sys.executable, "-B", str(builder), "{package}", "{project}", outcome]

        work = self.workspace / "fresh"
        with redirect_stdout(io.StringIO()):
            self.assertEqual(review_main(arguments(work, "complete")), 0)
        package = work / "package" / "Test Game.ipa"
        inventory = json.loads((work / "report" / "inventory.json").read_bytes())
        self.assertEqual(inventory["package"]["sha256"], hashlib.sha256(package.read_bytes()).hexdigest())
        self.assertEqual(inventory["package"]["bytes"], package.stat().st_size)
        for outcome, message in (("failed", "Build command exited 7"), ("missing", "did not produce"),
                                 ("wrong-format", "missing the expected .ipa package manifest")):
            with self.subTest(outcome=outcome):
                invalid = self.workspace / outcome
                stderr = io.StringIO()
                with redirect_stdout(io.StringIO()), redirect_stderr(stderr), self.assertRaises(SystemExit) as error:
                    review_main(arguments(invalid, outcome))
                self.assertEqual(error.exception.code, 1)
                self.assertIn(message, stderr.getvalue())
                self.assertFalse((invalid / "report").exists())

        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            review_main(arguments(work, "failed"))
        self.assertEqual((work / "report" / "inventory.json").read_bytes(),
                         json.dumps(inventory, ensure_ascii=False, separators=(",", ":")).encode() + b"\n")

    def test_real_archive_and_gallery_share_membership_and_sizes(self):
        pixels = Image.new("RGBA", (10, 20), (15, 60, 75, 200))
        blob = io.BytesIO()
        pixels.save(blob, "PNG")
        with zipfile.ZipFile(self.package, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("base/assets/Signed/real.png", blob.getvalue())
            z.writestr("base/assets/aa/catalog.json", '{"location":"remote-only.png"}')
        self.assertEqual(generate(self.args), 0)
        report = json.loads((self.output / "inventory.json").read_bytes())
        self.assertEqual(len(report["assets"]), 2)
        self.assertFalse(any("remote-only" in row["name"] for row in report["assets"]))
        catalog = json.loads((self.output / "game-assets.json").read_bytes())
        self.assertEqual([r["name"] for r in catalog["items"]], ["real.png"])
        self.assertEqual(catalog["packageSha256"], report["package"]["sha256"])
        art = next(a for a in report["assets"] if a["type"] == "Image")
        self.assertEqual((art["width"], art["height"]), pixels.size)
        with Image.open(self.output / art["preview"]) as thumb:
            self.assertEqual(thumb.size, pixels.size)
        size = sum(m["zipBytes"] for m in report["members"])
        self.assertEqual(size + report["package"]["zipStructureBytes"], self.package.stat().st_size)
        html = (self.output / "index.html").read_text()
        embedded = re.search(r'<script type="application/json" id="data">(.*?)</script>', html, re.S)
        self.assertEqual(json.loads(embedded[1]), report)
        self.assertIn('aria-controls="category-list"', html)
        self.assertIn('id="category-list" role="listbox"', html)
        self.assertNotIn("optgroup", html)
        self.assertIn('id="media-edge"', html)
        self.assertNotIn('class="page-index"', html)
        self.assertNotIn('href="inventory.json"', html)
        self.assertNotIn('id="search-open"', html)
        self.assertNotIn("/*__GALLERY_", html)
        manifest = self.output / "inventory.json"
        saved = manifest.read_bytes()
        write_gallery(report, self.output / "index.html", "Localized </script> title")
        refreshed = (self.output / "index.html").read_text(encoding="utf-8")
        view = json.loads(re.search(r'<script type="application/json" id="view">(.*?)</script>', refreshed, re.S)[1])
        self.assertEqual(view["title"], "Localized </script> title")
        self.assertEqual(view["gameAssets"], catalog)
        self.assertNotIn("Localized </script> title", refreshed)
        self.assertEqual(manifest.read_bytes(), saved)
        group, = catalog["items"]
        self.assertEqual(group["packedBytes"], len(blob.getvalue()))
        self.assertEqual(group["archiveBytes"], art["zipBytes"])
        self.assertEqual(view["packedBytes"][art["id"]], len(blob.getvalue()))
        self.assertEqual(catalog["totals"]["archiveCount"], 1)
        self.assertIn('id="size-mode"', html)
        with self.assertRaisesRegex(ValueError, "new output"):
            generate(self.args)

    def test_split_container_reassembles_in_numeric_order_and_counts_its_physical_parts(self):
        prefix = "base/assets/bin/Data/resources.assets"
        with zipfile.ZipFile(self.package, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr(prefix + ".split1", b"second")
            archive.writestr(prefix + ".split0", b"first")

        def read(content, member, out, issues, sidecars):
            self.assertEqual(content, b"firstsecond")
            self.assertEqual(member["logicalPath"], prefix)
            member["serializedFiles"] = [{"name": "resources.assets", "objectCount": 1, "fileBytes": len(content)}]
            member["resourceFiles"] = {}
            return [{"member": member["id"], "file": "resources.assets", "pathId": "1", "type": "Texture2D",
                     "name": "Probe", "objectOffset": 1, "serializedBytes": 2}], {}, {}

        with patch("inventory.read_bundle", side_effect=read):
            self.assertEqual(generate(self.args), 0)
        report = json.loads((self.output / "inventory.json").read_bytes())
        catalog = json.loads((self.output / "game-assets.json").read_bytes())
        item, = catalog["items"]
        self.assertEqual(item["archiveMemberIds"], [0, 1])
        self.assertEqual(item["packedBytes"], 2)
        self.assertEqual(item["archiveBytes"], sum(member["zipBytes"] for member in report["members"]))
        self.assertEqual(report["package"]["bytes"], self.package.stat().st_size)

        self.args.out = self.workspace / "missing-part"
        with zipfile.ZipFile(self.package, "w") as archive:
            archive.writestr(prefix + ".split1", b"missing split0")
        self.assertEqual(generate(self.args), 2)
        partial = json.loads((self.args.out / "inventory.json").read_bytes())
        self.assertEqual(partial["issues"][0]["scope"], "split container")
        self.assertEqual(partial["members"][0]["path"], prefix + ".split1")

    def test_embedded_gallery_binds_its_verified_companion_scripts(self):
        path = PROJECT / "unity-game-assets-list-skill/scripts"
        scripts = self.workspace / "scripts"
        scripts.mkdir()
        for file in ("gallery.py", "asset_groups.py", "payload_sizes.py"):
            shutil.copyfile(path / file, scripts / file)
        archive = {"id": 0, "path": "assets/image.png", "zipBytes": 41, "fileBytes": 63}
        inventory = {"schema": "game-assets-list/1", "title": "Embedded", "package": {"sha256": "a" * 64},
                     "members": [archive], "assets": [{"id": 0, "member": 0, "type": "Image",
                                                      "name": "image.png", "category": "images", "zipBytes": 41}]}

        def renderer():
            source = scripts / "gallery.py"
            namespace = {"__file__": str(source), "__name__": "unity_package_gallery"}
            exec(compile(source.read_bytes(), str(source), "exec"), namespace)
            return namespace["package_attribution"]

        # These entries make any bare sibling import fail, even in the test process.
        with patch.dict(sys.modules, {"asset_groups": None, "payload_sizes": None}):
            self.assertEqual(renderer()(inventory)["gameAssets"], game_asset_list(inventory))
            dependency = scripts / "asset_groups.py"
            original = dependency.read_bytes()
            dependency.write_bytes(original + b"\nraise RuntimeError('Unverified dependency ran')\n")
            with self.assertRaisesRegex(RuntimeError, "differs from the verified release: asset_groups.py"):
                renderer()(inventory)
            dependency.unlink()
            with self.assertRaisesRegex(RuntimeError, "unavailable: asset_groups.py"):
                renderer()(inventory)

    def test_headless_audit_filters_validated_package_and_exports_exact_bytes(self):
        image = io.BytesIO()
        Image.new("RGBA", (104, 109), "red").save(image, format="PNG")
        paths = ["base/assets/Portrait/Rare.png", "base/assets/Other/Small.png"]
        with zipfile.ZipFile(self.package, "w", zipfile.ZIP_DEFLATED) as archive:
            for path in paths:
                archive.writestr(path, image.getvalue())
            archive.writestr("base/assets/aa/catalog.json", '{"path":"remote-only.png"}')
        path = self.workspace / "audit.csv"
        stdout, stderr = io.StringIO(), io.StringIO()
        options = ["--package", str(self.package), "--find", "Portrait", "--csv", str(path)]
        with redirect_stdout(stdout):
            self.assertEqual(audit_main(options), 0)
        with path.open(encoding="utf-8-sig", newline="") as output:
            row, = csv.DictReader(output)
        with zipfile.ZipFile(self.package) as archive:
            member = archive.getinfo(paths[0])
            self.assertEqual(int(row["archiveBytes"]), member.compress_size)
            self.assertEqual(int(row["unityBytes"]), member.file_size)
        self.assertEqual(row["packagePaths"], paths[0])
        self.assertEqual(row["archiveMB"], "<0.01MB")
        self.assertIn("Rare.png · 104×109", stdout.getvalue())
        self.assertNotIn("remote-only.png", stdout.getvalue())
        self.assertNotIn("Small.png", stdout.getvalue())
        self.assertFalse(self.output.exists())
        good = path.read_bytes()
        self.package.write_bytes(b"broken")
        with redirect_stdout(stdout), redirect_stderr(stderr):
            self.assertEqual(audit_main(options), 1)
        self.assertIn("Package audit failed", stderr.getvalue())
        self.assertEqual(path.read_bytes(), good)
        self.assertEqual([mb(n) for n in (None, 0, 9999, 10000, 1005000, 9990000)],
                         ["—", "0.00MB", "<0.01MB", "0.01MB", "1.01MB", "9.99MB"])

    def test_repeated_texture_requires_distinct_physical_files(self):
        members = [{"id": i, "path": f"bundle{i}", "zipBytes": 23,
                    "serializedFiles": [{"name": f"CAB{i}", "fileBytes": 160}],
                    "resourceFiles": {"image.resS": 24}} for i in range(2)]
        def texture(rid, member, owner, mip=1):
            return {"id": rid, "member": member, "type": "Texture2D", "file": f"CAB{member}",
                    "objectOffset": rid * 20, "serializedBytes": 12, "width": 4, "height": 3,
                    "format": "RGBA4444", "mips": mip, "texelSha256": "a" * 64, "texelBytes": 24,
                    "streamRange": {"file": f"archive:/CAB{owner}/image.resS", "offset": 0}, "streamBytes": 24}
        rows = [texture(0, 0, 0), texture(1, 1, 0), texture(2, 1, 1), texture(3, 1, 1, mip=2)]
        sizes = PackedSizes({"assets": rows, "members": members}, {})
        self.assertEqual(duplicate_textures(rows, {0: 0, 1: 1, 3: 3}, sizes), [])
        self.assertEqual(duplicate_textures(rows, {i: i for i in range(4)}, sizes), [(24, [0, 2])])

    def test_shipped_frame_sequence_and_sdk_sample_in_a_real_archive(self):
        png = io.BytesIO()
        Image.new("RGBA", (12, 16), "red").save(png, format="PNG")
        paths = ["Frames/Idle_01.png", "Frames/Idle_02.png", "Shop/frame-01.png", "Shop/frame-02.png",
                 "Plugins/AdSDK/Demos/icon.png"]
        with zipfile.ZipFile(self.package, "w", zipfile.ZIP_DEFLATED) as archive:
            for path in paths:
                archive.writestr("base/assets/" + path, png.getvalue())
            archive.writestr("base/assets/aa/catalog.json", '{"url":"https://example.invalid/ghost.bundle"}')
        self.assertEqual(generate(self.args), 0)
        catalog = json.loads((self.output / "game-assets.json").read_bytes())
        self.assertEqual(len(catalog["items"]), 3)
        batch, = [r for r in catalog["items"] if r["kind"] == "sequence"]
        self.assertEqual((batch["frameCount"], batch["recordIds"]), (2, [0, 1]))
        self.assertEqual(catalog["excludedRecords"], [{"id": 4, "reason": "sdk-sample"}])
        with zipfile.ZipFile(self.package) as archive:
            files = [archive.getinfo("base/assets/" + s) for s in paths[:2]]
            self.assertEqual(batch["archiveBytes"], sum(f.compress_size for f in files))
            self.assertEqual(batch["packedBytes"], sum(f.file_size for f in files))

    def test_package_proof_native_groups_shared_frames_and_scene_ownership(self):
        files = ["cab", "level0", "level1"]
        member = {"id": 0, "path": "base/assets/game.bundle", "zipBytes": 400,
                  "serializedFiles": [{"name": f, "objectCount": 10} for f in files]}
        rows = []

        def packed(kind, group, name, **fields):
            i = len(rows)
            rows.append({"id": i, "type": kind, "name": name, "category": group, "member": 0,
                         "file": "cab", "pathId": str(i + 1), "serializedBytes": 10, **fields})
            return i

        def scene(file, path):
            i = len(rows)
            rows.append({"id": i, "type": "Scene", "name": Path(path).stem, "category": "scenes", "member": 0,
                         "file": file, "source": path, "keys": [path]})
            return i

        psd = "Assets/UI/Book.psb"
        tex = packed("Texture2D", "images", "Book", source=psd)
        layer = packed("Sprite", "images", "Leaf", source=psd, textureId=tex)
        pixels = packed("Texture2D", "images", "Sheet")
        frame = packed("Sprite", "animation", "Eye", textureId=pixels)
        first = packed("AnimationClip", "animation", "Blink", source="Assets/Face.fbx", frameAssetIds=[frame])
        second = packed("AnimationClip", "animation", "Wink", source="Assets/Face.fbx", frameAssetIds=[frame])
        controller = packed("AnimatorController", "animation", "Blink", controllerClipIds=[first])
        multi = packed("AnimatorController", "animation", "Expressions", controllerClipIds=[first, second])
        fake = scene("level8", "Assets/Scenes/Absent.unity")
        demo = scene("level1", "Packages/com.vendor.sdk/Demos~/Scenes/Walkthrough.unity")
        demo_art = packed("Texture2D", "images", "Sample backdrop", file="level1")
        real = scene("level0", "Assets/Game/Scenes/DemoVillage.unity")
        hint = packed("Texture2D", "images", "Leaf", sourceHints=[psd])
        report = {"members": [member], "assets": rows, "package": {"sha256": "0"*64},
                  "playerSources": [{"path": "Assets/Scenes/ReportOnly.unity"}]}
        catalog = game_asset_list(report)
        own = {i: group for group in catalog["items"] for i in group["recordIds"]}
        self.assertEqual(catalog["categories"]["scenes"]["count"], 1)
        self.assertIn(real, own)
        self.assertEqual({e["id"] for e in catalog["excludedRecords"]}, {fake, demo, demo_art})
        self.assertEqual(own[tex]["recordIds"], [tex, layer])
        self.assertEqual(own[tex]["kind"], "photoshop")
        self.assertNotEqual(own[hint]["id"], own[tex]["id"])
        self.assertEqual(set(own[first]["recordIds"]), {first, frame, pixels, controller})
        self.assertEqual(own[multi]["recordIds"], [multi])
        self.assertEqual(own[second]["referenceIds"], [pixels, frame])
        charged = [i for g in catalog["items"] for i in g["recordIds"]]
        self.assertEqual(len(charged), len(set(charged)))
        self.assertEqual(own[tex]["packedBytes"], 20)
        self.assertIsNone(own[tex]["archiveBytes"])
        self.assertIsNone(own[real]["packedBytes"])
        self.assertEqual(catalog["totals"]["packedBytes"], 90)
        self.assertFalse(sdk_sample("Packages/com.vendor.sdk/Runtime/ResampleTerrain.unity"))
        self.assertTrue(sdk_sample("Packages/com.vendor.demo/Demos~/Example/Prefab Environment.unity"))

    def test_sdk_scene_companion_is_kept_when_gameplay_also_consumes_it(self):
        sample = "Packages/com.vendor.sdk/Samples~/Walkthrough.unity"
        live = "Assets/Scenes/Main.unity"
        companion = "sharedassets0.assets"
        for split in (False, True):
            with self.subTest(split=split):
                files = [{"name": "level0", "objectCount": 3, "externalFiles": [companion]},
                         {"name": "level1", "objectCount": 3, "externalFiles": []}]
                shared = {"name": companion, "objectCount": 1, "externalFiles": []}
                members = [{"id": 0, "path": "base/assets/data/level0", "serializedFiles": files, "zipBytes": 30}]
                if split:
                    members.append({"id": 1, "path": "base/assets/data/" + companion,
                                    "serializedFiles": [shared], "zipBytes": 15})
                else:
                    files.append(shared)
                rows = [{"id": i, "member": 0, "file": f"level{i}", "type": "Scene", "name": Path(p).stem,
                         "category": "scenes", "source": p, "keys": [p]} for i, p in enumerate([sample, live])]
                rows.append({"id": 2, "member": int(split), "file": companion, "type": "Texture2D", "category": "images",
                             "name": "Sky", "serializedBytes": 15, "pathId": "1"})
                report = {"package": {"sha256": "0"*64}, "members": members, "assets": rows}
                private = game_asset_list(report)
                self.assertEqual([item["id"] for item in private["items"]], [1])
                self.assertEqual(private["excludedRecords"][-1], {"id": 2, "reason": "sdk-sample-scene-payload"})
                files[1]["externalFiles"].append(companion)
                shared_catalog = game_asset_list(report)
                self.assertEqual({item["id"] for item in shared_catalog["items"]}, {1, 2})

    def test_psd_export_owners_and_pinned_stylesheet_pointer(self):
        doc = "Assets/UI/ShopPsd/source.json"
        a, b = "a"*64, "b"*64
        exports = {"sourceSha256": a, "artwork": [{"file": "bg.png"}, {"file": "logo.png", "sourceOverride": "logo"}],
                   "other": {"sourceSha256": b, "artwork": [{"file": "panel.png"}]},
                   "sourceOverrides": {"logo": {"input": "logo.jpg", "sourceSha256": a}}}
        self.assertEqual([(p, sha) for p, sha, _, _ in photoshop_exports(doc, exports)],
                         [("Assets/UI/ShopPsd/bg.png", a), ("Assets/UI/ShopPsd/panel.png", b)])
        layout = {"source": "Mascot.psb", "sha256": a, "layers": [{"name": "Ear"}]}
        self.assertEqual(list(photoshop_exports("Assets/UI/Face/LayerLayout.json", layout)),
                         [("Assets/UI/Face/Layers/Ear.png", a, "Mascot.psb", None)])
        ordinary = {"source": "Photo.jpg", "sourceSha256": a, "artwork": [{"file": "tile.png"}]}
        self.assertEqual(list(photoshop_exports("Assets/UI/Landing/source.json", ordinary)), [])
        rows = [{"source": "Assets/UI/Shop.uss", "styleAssetRefs": [[1, "--bg", 1], [1, "--panel", 2]]},
                {"sourceHints": ["Assets/UI/ShopPsd/bg.png"]}, {}]
        bind_styles(rows, {"Assets/UI/Shop.uss", "Assets/UI/ShopPsd/bg.png"},
                    lambda _: b'--bg: url("ShopPsd/bg.png");')
        self.assertEqual(rows[1]["source"], "Assets/UI/ShopPsd/bg.png")
        self.assertNotIn("source", rows[2])

    def test_unity_ranges_and_exclusive_archive_entries(self):
        members = [{"id": i, "path": f"bundle{i}", "zipBytes": 53 + i, "fileBytes": 200,
                    "serializedFiles": [{"name": f"CAB{i}", "fileBytes": 160}],
                    "resourceFiles": {"image.resS": 24}} for i in range(3)]
        rows = []
        def record(member, start, size, stream_range=None, stream_bytes=0, kind="Texture2D"):
            rid = len(rows)
            entry = {"id": rid, "member": member, "type": kind, "file": f"CAB{member}",
                     "objectOffset": start, "serializedBytes": size, "streamBytes": stream_bytes}
            if stream_range:
                entry["streamRange"] = stream_range
            rows.append(entry)
            return rid
        a = record(0, 10, 6, {"file": "archive:/CAB0/image.resS", "offset": 0}, 16)
        b = record(0, 30, 2, {"file": "archive:/CAB0/image.resS", "offset": 8}, 16)
        c = record(1, 10, 5, {"file": "archive:/CAB1/image.resS", "offset": 0}, 24)
        record(1, 20, 9, kind="AssetBundle")
        z = record(1, 40, 0, kind="Sprite")
        bad = record(2, 10, 4, {"file": "archive:/CAB2/image.resS", "offset": 23}, 16)
        foreign = record(2, 15, 2, {"file": "archive:/absent/image.resS", "offset": 0}, 1)
        legacy = record(2, 40, 2, stream_bytes=1)
        loose = len(rows)
        members.append({"id": 3, "path": "base/direct.png", "fileBytes": 240, "zipBytes": 147})
        rows.append({"id": loose, "type": "Image", "member": 3, "zipBytes": 147})
        sizes = PackedSizes({"assets": rows, "members": members}, {})
        # Failed stream resolution in an unrelated, same-named resource must never
        # grant exclusive compressed ownership. Isolate the valid dedicated case.
        self.assertEqual(sizes.bytes, [22, 18, 29, 9, 0, None, None, None, 240])
        self.assertEqual(sizes.packed([a, b]), 32)
        groups = [{"id": i, "recordIds": [i]} for i in [a, b, c, bad, foreign, legacy, loose]]
        groups[2]["recordIds"].append(z)
        sizes.measure_groups(groups)
        self.assertTrue(groups[0]["sharedArchive"])
        self.assertIsNone(groups[0]["archiveBytes"])
        self.assertEqual(groups[-1]["archiveBytes"], 147)
        clean = PackedSizes({"assets": rows[:5], "members": members[:2]}, {})
        precise = [{"id": a, "recordIds": [a]}, {"id": b, "recordIds": [b]}, {"id": c, "recordIds": [c,z]}]
        clean.measure_groups(precise)
        self.assertEqual(precise[-1]["archiveBytes"], 54)
        self.assertEqual(clean.summary(precise), {"count": 3, "packedCount": 3, "archiveCount": 1,
                                                 "packedBytes": 61, "archiveBytes": 54})
        members[1]["resourceFiles"]["image.resS"] = 32
        missing_padding = PackedSizes({"assets": rows[:5], "members": members[:2]}, {})
        missing_padding.measure_groups(precise)
        self.assertIsNone(precise[-1]["archiveBytes"])
        members[1]["resourcePadding"] = {"image.resS": [[24, 32]]}
        verified_padding = PackedSizes({"assets": rows[:5], "members": members[:2]}, {})
        verified_padding.measure_groups(precise)
        self.assertEqual(precise[-1]["archiveBytes"], 54)
        members[1]["resourceFiles"]["opaque.bin"] = 128
        conservative = PackedSizes({"assets": rows[:5], "members": members[:2]}, {})
        conservative.measure_groups(precise)
        self.assertIsNone(precise[-1]["archiveBytes"])

    def test_source_sizes_use_the_build_tree_and_lfs_payload(self):
        repo = self.workspace / "project"
        assets = repo / "Assets"
        assets.mkdir(parents=True)
        git = ["git", "-C", str(repo), "-c", "user.name=Test", "-c", "user.email=test@example.invalid"]
        subprocess.run([*git, "init", "-q"], check=True)
        (assets / "a.png").write_bytes(b"shipped")
        pointer = b"version https://git-lfs.github.com/spec/v1\noid sha256:" + b"a" * 64 + b"\nsize 1000001\n"
        (assets / "a.psd").write_bytes(pointer)
        subprocess.run([*git, "add", "Assets"], check=True)
        subprocess.run([*git, "commit", "-qm", "Fixture"], check=True)
        (assets / "a.png").write_bytes(b"new working tree")
        rows = [{"source": "Assets/a.png"}, {"source": "Assets/a.psd"}, {"sourceHints": ["Assets/unknown"]}]
        self.assertEqual(build_source_sizes(rows, repo, "HEAD"), {"Assets/a.png": 7, "Assets/a.psd": 1000001})

    def test_unreadable_unity_container_stays_in_package_accounting(self):
        with zipfile.ZipFile(self.package, "w") as z:
            z.writestr("assets/aa/Android/unreadable.bundle", b"not a serialized bundle")
        self.assertEqual(generate(self.args), 2)
        report = json.loads((self.output / "inventory.json").read_bytes())
        self.assertEqual([m["path"] for m in report["members"]], ["assets/aa/Android/unreadable.bundle"])
        self.assertEqual(report["issues"][0]["member"], 0)

    def test_player_log_requires_one_real_table(self):
        log = self.workspace / "unity.log"
        table = ("Used Assets and files from the Resources folder, sorted by uncompressed size:\n"
                 " 4.0 mb  0.2% Assets/Font.asset\nEnd of table\n")
        for content in ("a Gradle build\n", table + "other task\n" + table):
            log.write_text(content)
            with self.assertRaises(ValueError):
                player_sources(log)
        log.write_text(table)
        self.assertEqual(player_sources(log), [{"path": "Assets/Font.asset", "reportedSize": "4.0 mb"}])

    def test_texture_candidate_exactly_decodes_and_unknown_never_passes(self):
        image = Image.new("RGBA", (2, 2), (51, 102, 153, 204))
        o = review_texture(image, "RGBA32", 1, 16)
        self.assertFalse(o["checked"])
        tex = SimpleNamespace(m_PlatformBlob=None, object_reader=SimpleNamespace(version=(6000, 0, 0, 1), platform=13))
        encode_candidate(self.workspace, image, tex, o)
        data = (self.workspace / o["candidate"]).read_bytes()
        self.assertEqual(len(data), 8)
        self.assertEqual(hashlib.sha256(data).hexdigest(), o["candidateSha256"])
        self.assertTrue(o["decodedPixelsMatched"])
        image.putpixel((0, 0), (1, 7, 127, 129))
        self.assertTrue(review_texture(image, "RGBA32", 1, 16)["checked"])
        self.assertIsNone(review_texture(image, "RGBA32", 2, 20))

    def test_aab_comparison_reads_back_every_member_and_preserves_existing_outputs(self):
        with zipfile.ZipFile(self.package, "w", zipfile.ZIP_DEFLATED, compresslevel=1) as z:
            z.writestr("BundleConfig.pb", b"config")
            z.writestr("base/assets/repeated.dat", bytes(range(32)) * 5000)
        new = self.workspace / "candidate.aab"
        result = compare(self.package, new)
        self.assertGreater(result["savedBytes"], 0)
        self.assertEqual(result["expandedMembers"], "sha256-identical")
        with self.assertRaises(FileExistsError):
            compare(self.package, new)
        with zipfile.ZipFile(new) as z:
            self.assertEqual(z.read("base/assets/repeated.dat"), bytes(range(32)) * 5000)
        self.args.compare_aab = True
        self.assertEqual(generate(self.args), 0)
        entry = json.loads((self.output / "inventory.json").read_bytes())["packageComparison"]
        self.assertEqual(entry["savedBytes"], result["savedBytes"])
        self.assertEqual((self.output / entry["file"]).read_bytes(), new.read_bytes())


if __name__ == "__main__":
    unittest.main()
