import copy
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"unity-performance-skill/scripts"))
import local_bundles as local


class LocalPlayer(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.source = self.root/"StreamingAssets"
        self.site = self.root/"Site"
        self.bundle = self.source/"aa/WebGL/impact_123.bundle"
        self.bundle.parent.mkdir(parents=True)
        self.bundle.write_bytes(b"UnityFS")
        (self.source/"aa/settings.json").write_bytes(b"{}")
        (self.source/"aa/catalog.bin").write_bytes(b"fixture")
        (self.source/"aa/catalog.hash").write_bytes(b"abc")

    def test_versioned_tree_keeps_load_paths_and_exact_archive(self):
        desc = local.package(self.source, self.site, required=True)
        self.assertEqual(desc["bytes"], 19)
        self.assertEqual(desc, local.package(self.source, self.site))
        manifest = dict(versions=[dict(addressables=desc)])
        paths = local.checked(self.site, manifest)
        self.assertEqual(len(paths), 4)
        self.assertIn(desc["root"]+"/aa/WebGL/impact_123.bundle", paths)
        with zipfile.ZipFile(self.root/"demo.zip", "w") as z:
            for name, file in paths.items():
                z.write(file, "Site/"+name)
            self.assertEqual(local.archive_size(z, "Site/", manifest["versions"][0]), 19)
            z.writestr("Site/StreamingAssets/foreign.json", b"{}")
            with self.assertRaises(ValueError):
                local.archive_size(z, "Site/", manifest["versions"][0])
        self.bundle.write_bytes(b"UnityFS2")
        next_release = dict(versions=[dict(addressables=local.package(self.source, self.site))])
        self.assertNotEqual(desc["root"], next_release["versions"][0]["addressables"]["root"])
        edited = next(iter(paths.values()))
        edited.write_bytes(b"user edit")
        with self.assertRaises(ValueError):
            local.checked(self.site, manifest)
        local.retire(self.site, manifest, next_release)
        self.assertEqual(edited.read_bytes(), b"user edit")
        self.assertEqual(sum(p.exists() for p in paths.values()), 1)
        self.assertEqual(len(local.checked(self.site, next_release)), 4)

    def test_empty_legacy_missing_wrong_target_and_redirect(self):
        self.assertIsNone(local.package(self.root/"absent", self.site))
        with self.assertRaises(ValueError):
            local.package(self.root/"absent", self.site, required=True)
        desc = local.package(self.source, self.site)
        for bad in ["../other", "aa/WebGL/../copy.bundle", "aa/Standalone/impact.bundle", "aa/settings.json"]:
            change = copy.deepcopy(desc)
            change["files"][0]["path"] = bad
            with self.assertRaises(ValueError):
                list(local.entries(change))
        extra = self.source/"aa/private.png"
        extra.write_bytes(b"source art")
        with self.assertRaises(ValueError):
            local.package(self.source, self.site)
        extra.unlink()
        self.bundle.unlink()
        with self.assertRaises(ValueError):
            local.package(self.source, self.site)
        self.bundle.symlink_to(self.source/"aa/catalog.bin")
        with self.assertRaises(ValueError):
            local.package(self.source, self.site)
