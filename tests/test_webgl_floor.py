"""Portable probes for the WebGL size example. Native runs are documented in its README."""
import gzip
import importlib.util
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
import zipfile

EXAMPLE = Path(__file__).resolve().parents[1] / "examples/webgl-floor"
sys.path.insert(0, str(EXAMPLE))
# A separate UI example also has a top-level replay.py.
spec = importlib.util.spec_from_file_location("webgl_floor_replay", EXAMPLE / "replay.py")
replay = importlib.util.module_from_spec(spec)
spec.loader.exec_module(replay)
build, config = replay.build, replay.config
from package_probe import package, read_archive, verify


class WebGLFloor(unittest.TestCase):
    def test_case_boundaries(self):
        self.assertIsNone(config("63b-empty")[1])
        self.assertEqual(config("63u-oz")[2]["ARGS"], "-Oz")
        self.assertEqual(config("67u-lean")[2]["MODE"], "DiskSizeMaxLTO")
        self.assertEqual(config("67u-nopoststrip")[2]["NO_POST"], "yes")
        self.assertEqual(config("67u-nopoststrip")[2]["NO_STRIP"], "no")
        self.assertEqual(config("67u-canvas")[2]["EXPLICIT"], "yes")
        self.assertEqual(config("67u-canvas")[2]["VARIANTS"], "no")
        for key in ("../other", "67u-../../game", "63u-prune", "67b-min", "67u-oz"):
            with self.assertRaises(ValueError):
                config(key)
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "67u-lean").mkdir()
            with self.assertRaises(FileExistsError):
                build(Path(tmp), "67u-lean")

    def test_five_roles_and_archive_identity(self):
        names = (b"data.unity3d", b"global-metadata.dat")
        end = 20 + sum(12 + len(n) for n in names)
        raw = b"UnityWebData1.0\0" + struct.pack("<I", end)
        raw += b"".join(struct.pack("<III", end + i, 1, len(n)) + n for i, n in enumerate(names)) + b"AB"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "Web/Build"
            folder.mkdir(parents=True)
            (folder / "Web.data.gz").write_bytes(gzip.compress(raw))
            for ext in ("wasm", "framework.js"):
                (folder / ("Web." + ext + ".gz")).write_bytes(gzip.compress(b"payload" * 100))
            (folder / "Web.loader.js").write_bytes(b"loader" * 100)
            package(root, "67u-lean")
            metrics = json.loads((root / "measures.json").read_text())
            archive = root / "67u-lean.zip"
            files = read_archive(archive)
            self.assertEqual(len(files), 5)
            self.assertEqual(metrics["cold"], sum(len(f[0]) for f in files.values()))
            self.assertEqual(metrics["cold"], metrics["core"] + metrics["html"] +
                             metrics["files"]["loader"]["delivery"])
            wasm = metrics["files"]["wasm"]["path"]
            self.assertEqual(files["/" + wasm][1], "application/wasm")
            with zipfile.ZipFile(archive, "a") as z:
                z.writestr("Build/Web.wasm." + ("br" if wasm.endswith(".gz") else "gz"), b"x")
            with self.assertRaisesRegex(ValueError, "duplicate"):
                read_archive(archive)
            with self.assertRaisesRegex(ValueError, "changed"):
                verify(root, "67u-lean", "quad")

    def test_reject_unexpected_files_and_missing_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "broken.zip"
            for name in ("../index.html", "index.html", "Build/Web.data"):
                with zipfile.ZipFile(archive, "w") as z:
                    z.writestr(name, b"test")
                with self.assertRaises(ValueError):
                    read_archive(archive)
