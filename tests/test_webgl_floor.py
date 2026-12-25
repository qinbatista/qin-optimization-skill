"""Portable probes for the WebGL size example. Native runs are documented in its README."""
import gzip
import importlib.util
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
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
    def test_standalone_help_finds_configured_or_user_installation(self):
        helper = EXAMPLE.parents[1] / "unity-code-skill/scripts/hidden_process.py"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            example = root / "export/examples/webgl-floor"
            example.mkdir(parents=True)
            script = shutil.copyfile(EXAMPLE / "replay.py", example / "replay.py")
            for configured in (True, False):
                home = root / ("custom-home" if configured else "default-home")
                home.mkdir()
                host = root / "configured" if configured else home / ".agents/skills/qin-unity-skills"
                scripts = host / "unity-code-skill/scripts"
                scripts.mkdir(parents=True)
                shutil.copyfile(helper, scripts / helper.name)
                env = dict(os.environ, HOME=str(home), USERPROFILE=str(home))
                env.pop("QIN_UNITY_ROOT", None)
                if configured:
                    env["QIN_UNITY_ROOT"] = str(host)
                result = subprocess.run([sys.executable, "-I", "-B", str(script), "--help"],
                                        cwd=example, env=env, capture_output=True, text=True, timeout=20,
                                        check=True, **replay.hidden_process_options())
                self.assertIn("--editor-path", result.stdout)

    def test_66_only_replays_the_matched_single_mesh(self):
        for pipeline, package in (("b", None), ("u", "17.6.0")):
            version, urp, settings = config(f"66{pipeline}-lean")
            self.assertEqual((version, urp), ("6000.6.12f1", package))
            self.assertEqual(settings, config(f"67{pipeline}-lto")[2])
            self.assertEqual(settings, dict(MODE="DiskSizeLTO", VARIANT="quad", ARGS="", WASM="yes",
                                            KEEP_PROBE="no", NO_STRIP="no", NO_POST="no",
                                            EXPLICIT="no", VARIANTS="no", BLANK_VOLUME="no"))
            for variant in ("prune", "empty", "flat", "stock", "safe", "lto", "canvas", "modern", "oz"):
                with self.subTest(pipeline=pipeline, variant=variant), self.assertRaises(ValueError):
                    config(f"66{pipeline}-{variant}")

    def test_editor_or_urp_mismatch_cannot_label_a_build(self):
        version, urp, _ = config("66u-lean")
        lines = [f"[Floor] editor={version} pipeline=UnityEngine.Rendering.Universal.UniversalRenderPipelineAsset"]
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            lock = project / "Packages/packages-lock.json"
            lock.parent.mkdir()
            lock.write_text(json.dumps({"dependencies": {"com.unity.render-pipelines.universal": {"version": urp}}}))
            replay.verify_editor(version, urp, project, lines)
            for evidence in ([], lines * 2, ["[Floor] editor=6000.7.0f1 pipeline=BuiltIn"]):
                with self.assertRaisesRegex(RuntimeError, "Expected Unity"):
                    replay.verify_editor(version, urp, project, evidence)
            with self.assertRaisesRegex(RuntimeError, "Expected URP"):
                replay.verify_editor(version, "17.7.0", project, lines)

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
