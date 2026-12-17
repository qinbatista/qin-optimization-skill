"""Exercise the published mobile frame pacing installer on actual project paths."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


PROJECT = Path(__file__).resolve().parents[1]
PACK = PROJECT / "unity-performance-skill"
INSTALLER = PACK / "scripts" / "ensure_mobile_frame_pacing.py"
PACKAGE_NAME = "com.qin.mobile-frame-pacing"


class MobileFramePacingInstallation(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.game = self.root / "game with spaces"
        self.work = self.root / "install work"
        self.work.mkdir()
        for folder in ("Assets", "Packages", "ProjectSettings"):
            (self.game / folder).mkdir(parents=True)
        self.manifest = self.game / "Packages" / "manifest.json"
        self.manifest.write_text('{"dependencies": {}}\n', encoding="utf-8")
        (self.game / "ProjectSettings" / "ProjectVersion.txt").write_text(
            "m_EditorVersion: 6000.6.7f1\n", encoding="utf-8"
        )
        self.destination = self.game / "Packages" / PACKAGE_NAME

    def run_installer(self, *options, exit_code=0):
        process = subprocess.run(
            [sys.executable, "-B", str(INSTALLER), "--project-root", str(self.game),
             "--work-dir", str(self.work), *options],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(process.returncode, exit_code, process.stderr + process.stdout)
        self.assertEqual(list(self.work.iterdir()), [])
        return json.loads(process.stdout)

    def test_installs_once_and_preserves_a_customized_package(self):
        baseline = self.manifest.read_bytes()
        self.assertEqual(self.run_installer("--check")["status"], "needs-install")
        self.assertFalse(self.destination.exists())
        self.assertEqual(self.run_installer()["status"], "installed")
        source = PACK / "assets" / "mobile-frame-pacing"
        for file in source.rglob("*"):
            if file.is_file():
                self.assertEqual(file.read_bytes(), (self.destination / file.relative_to(source)).read_bytes())

        self.assertEqual(self.run_installer()["status"], "already-installed")
        self.assertEqual(self.manifest.read_bytes(), baseline)
        code = self.destination / "Runtime" / "MobileFramePacing.cs"
        updated = code.read_bytes() + b"\n// Game-owned setting.\n"
        code.write_bytes(updated)
        self.assertEqual(self.run_installer()["status"], "existing-package")
        self.assertEqual(code.read_bytes(), updated)

    def test_keeps_an_existing_game_writer(self):
        writer = self.game / "Assets" / "CustomFrameRate.cs"
        writer.write_text("class CustomFrameRate { void Start() { UnityEngine.Application.targetFrameRate = 60; } }", encoding="utf-8")
        self.assertEqual(self.run_installer()["owner"], str(writer.relative_to(self.game)))
        self.assertFalse(self.destination.exists())

    def test_restores_the_embedded_package_declared_by_a_game_adapter(self):
        self.manifest.write_text(json.dumps({"dependencies": {
            PACKAGE_NAME: f"file:{PACKAGE_NAME}", "com.unity.adaptiveperformance.apple": "6.0.0"
        }}), encoding="utf-8")
        adapter = self.game / "Assets" / "ExampleAdapter.cs"
        content = b"class ExampleAdapter { void Enter() { OnDemandRendering.renderFrameInterval = 1; } }"
        adapter.write_bytes(content)
        self.assertEqual(self.run_installer("--check")["status"], "needs-install")
        self.assertEqual(self.run_installer()["status"], "installed")
        self.assertEqual(self.run_installer("--create")["status"], "already-installed")
        self.assertEqual(adapter.read_bytes(), content)

    def test_preserves_an_external_package_reference(self):
        self.manifest.write_text(json.dumps({"dependencies": {PACKAGE_NAME: "file:../SharedPacing"}}))
        self.assertEqual(self.run_installer()["status"], "existing-owner")
        self.assertFalse(self.destination.exists())

    def test_finishes_an_interrupted_stock_update_and_preserves_a_fork(self):
        self.run_installer()
        manifest = self.destination / "package.json"
        current = manifest.read_bytes()
        previous = current.replace(b'"1.1.0"', b'"1.0.0"')
        self.assertNotEqual(previous, current)
        manifest.write_bytes(previous)
        self.assertEqual(self.run_installer("--check")["status"], "needs-update")
        self.assertEqual(manifest.read_bytes(), previous)
        self.assertEqual(self.run_installer()["status"], "updated")
        self.assertEqual(manifest.read_bytes(), current)
        manifest.write_bytes(previous)
        custom = self.destination / "Runtime" / "GamePolicy.cs"
        custom.write_text("// Game-owned policy.\n", encoding="utf-8")
        self.assertEqual(self.run_installer()["status"], "existing-package")
        self.assertEqual(manifest.read_bytes(), previous)

    def test_inactive_scaler_allows_a_missing_package_and_preserves_a_real_writer(self):
        self.manifest.write_text('{"dependencies":{"com.unity.adaptiveperformance.apple":"1.2.0"}}')
        writer = self.game / "Assets" / "PhoneRate.cs"
        writer.write_text("class PhoneRate { void Start() { UnityEngine.Application.targetFrameRate = 60; } }")
        self.assertEqual(self.run_installer("--inactive-adaptive-framerate")["owner"], str(writer.relative_to(self.game)))
        writer.unlink()
        self.assertEqual(self.run_installer("--inactive-adaptive-framerate")["status"], "installed")

    def test_keeps_an_adaptive_performance_dependency(self):
        self.manifest.write_text('{"dependencies":{"com.unity.adaptiveperformance.apple":"1.2.0"}}', encoding="utf-8")
        self.assertEqual(self.run_installer()["status"], "existing-owner")
        self.assertFalse(self.destination.exists())

    def test_comments_strings_and_editor_writers_allow_installation(self):
        editor = self.game / "Assets" / "Editor"
        editor.mkdir()
        (editor / "Debug.cs").write_text("class Debug { void Set() { Application.targetFrameRate = 30; } }", encoding="utf-8")
        (self.game / "Assets" / "Runtime.cs").write_text(
            'class Runtime { const string Sample = "Application.targetFrameRate = 120"; // Application.targetFrameRate = 30\n}',
            encoding="utf-8",
        )
        self.assertEqual(self.run_installer()["status"], "installed")

    def test_incomplete_existing_package_is_preserved(self):
        self.destination.mkdir()
        (self.destination / "keep.txt").write_text("Game files.", encoding="utf-8")
        self.assertEqual(self.run_installer(exit_code=1)["status"], "blocked")
        self.assertEqual([file.name for file in self.destination.iterdir()], ["keep.txt"])

    def test_rejects_an_unsupported_editor_version(self):
        (self.game / "ProjectSettings" / "ProjectVersion.txt").write_text(
            "m_EditorVersion: 2021.3.45f1\n", encoding="utf-8"
        )
        self.assertIn("requires Unity 2022.3", self.run_installer(exit_code=1)["reason"])
        self.assertFalse(self.destination.exists())


if __name__ == "__main__":
    unittest.main()
