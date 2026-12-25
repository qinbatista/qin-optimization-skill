"""Check selection and fail-closed result handling in the installed Unity replay."""

import hashlib
import importlib.util
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

PROJECT = Path(__file__).resolve().parents[1]
PACK = PROJECT / "unity-performance-skill"
spec = importlib.util.spec_from_file_location("packaged_performance_replay", PACK / "scripts/replay_cases.py")
replay = importlib.util.module_from_spec(spec)
spec.loader.exec_module(replay)


class PerformanceReplayTests(unittest.TestCase):
    def test_editor_profiles_keep_the_original_default_and_select_hub_installs(self):
        self.assertEqual(replay.editor_profile(None, None), (None, "6000.6.7f1"))
        with tempfile.TemporaryDirectory() as run:
            root = Path(run).resolve()
            for relative in ("Unity.app/Contents/MacOS/Unity", "Editor/Unity.exe", "Editor/Unity"):
                binary = root / "6000.7.0f1" / relative
                binary.parent.mkdir(parents=True, exist_ok=True)
                binary.touch()
                expected = binary.parents[2] if relative.startswith("Unity.app") else binary
                self.assertEqual(replay.editor_profile(binary, None), (expected, "6000.7.0f1"))
                self.assertEqual(replay.editor_profile(expected, None), (expected, "6000.7.0f1"))
                with self.assertRaises(ValueError):
                    replay.editor_profile(binary, "6000.6.7f1")
            custom = root / "Unity.app"
            custom.mkdir()
            self.assertEqual(replay.editor_profile(custom, "6000.7.0f1"), (custom, "6000.7.0f1"))
        result = subprocess.run([sys.executable, "-B", replay.__file__, "--list", "--editor-version", "6000.7.0f2"],
                                capture_output=True, text=True, timeout=20, **replay.hidden_process_options())
        self.assertEqual(result.returncode, 2)
        self.assertIn("--editor-version", result.stderr)

    def test_fixture_pins_follow_each_editor_and_selected_families(self):
        selected = list(replay.catalog())
        with tempfile.TemporaryDirectory() as run:
            root = Path(run)
            old = replay.prepare_fixture(root / "original", selected)
            new = replay.prepare_fixture(root / "current", selected, "6000.7.0f1")
            self.assertEqual(old, replay.PACKAGES)
            self.assertEqual(old["com.unity.addressables"], "2.11.2")
            self.assertEqual(old["com.unity.test-framework"], "1.8.0")
            self.assertEqual(old["com.unity.entities"], "6.6.0")
            self.assertEqual(old["com.unity.physics"], "6.6.0")
            self.assertEqual(old["com.unity.render-pipelines.universal"], "17.6.0")
            self.assertEqual(old["com.unity.visualeffectgraph"], "17.6.0")
            self.assertEqual(new, {
                **old,
                "com.unity.addressables": "4.2.0",
                "com.unity.test-framework": "1.9.0",
                "com.unity.entities": "6.7.0",
                "com.unity.physics": "6.7.0",
                "com.unity.render-pipelines.universal": "17.7.0",
                "com.unity.visualeffectgraph": "17.7.0",
            })
            for version, pins in (("6000.6.7f1", old), ("6000.7.0f1", new)):
                selected = replay.select_cases(replay.catalog(), ["RuntimeCases"])
                runtime = replay.prepare_fixture(root / version, selected, version)
                self.assertEqual(runtime, {"com.unity.test-framework": pins["com.unity.test-framework"]})

    def test_wrong_engine_marker_or_package_lock_cannot_pass(self):
        with tempfile.TemporaryDirectory() as run:
            project = Path(run)
            log = project / "editor.log"
            lock = project / "Packages/packages-lock.json"
            lock.parent.mkdir()
            for version, pins in replay.EDITOR_PACKAGES.items():
                expected = {"com.unity.test-framework": pins["com.unity.test-framework"]}
                locked = {key: {"version": value} for key, value in expected.items()}
                lock.write_text(json.dumps({"dependencies": locked}), encoding="utf-8")
                engine = f"Initialize engine version: {version} (revision)\n"
                marker = f"QIN_PERFORMANCE_REPLAY_READY {version}\n"
                for setup in (True, False):
                    good = engine + (marker if setup else "")
                    log.write_text(good, encoding="utf-8")
                    self.assertEqual(replay.verify_receiver(project, log, version, expected, setup=setup), version)
                    for invalid in ("", marker, engine + good, good.replace(version, version + "0", 1)):
                        log.write_text(invalid, encoding="utf-8")
                        with self.assertRaises(RuntimeError):
                            replay.verify_receiver(project, log, version, expected, setup=setup)
                for invalid in (engine, engine + marker * 2, engine + marker.replace(version, version + "0")):
                    log.write_text(invalid, encoding="utf-8")
                    with self.assertRaises(RuntimeError):
                        replay.verify_receiver(project, log, version, expected, setup=True)
                log.write_text(engine + marker, encoding="utf-8")
                for invalid in ({}, {"com.unity.test-framework": {"version": "1.0.0"}}):
                    lock.write_text(json.dumps({"dependencies": invalid}), encoding="utf-8")
                    for setup in (True, False):
                        with self.assertRaises(ValueError):
                            replay.verify_receiver(project, log, version, expected, setup=setup)

    def test_image_replay_prepares_all_inputs_from_an_isolated_pack(self):
        inputs = {
            "ProjectSettings/ProjectVersion.txt", "Packages/manifest.json", "Packages/packages-lock.json",
            "Assets/PulseTheme.tss", "Assets/ResizableBacking.uss",
            "Assets/Editor/ImageExample.Tests.asmdef", "Assets/Editor/WorldRepeatSprite.cs",
            "Assets/Editor/ControlArtExample.cs", "Assets/Editor/ImportAtlasExample.cs",
            "Assets/Editor/WorldArtExample.cs", "Assets/ImageExamples/UI/Watchtower.png",
            "Assets/ImageExamples/UI/WoodlandFrame.png", "Assets/ImageExamples/World/Ground.png",
            "Assets/ImageExamples/World/TreeBase.png", "Assets/ImageExamples/World/TreeCrown.png",
            "Assets/ImageExamples/World/TreeTrunk.png", "Assets/ImageExamples/World/Valley.png",
        }
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            install = work / "pack"
            shutil.copytree(PACK.parent, install)
            runner = install / PACK.name / "scripts/replay_image_optimization.py"
            options = dict(cwd=work, capture_output=True, text=True, timeout=20, **replay.hidden_process_options())
            cli = subprocess.run([sys.executable, "-B", str(runner), "--help"], **options)
            self.assertEqual(cli.returncode, 0, cli.stderr)
            self.assertIn("--work", cli.stdout)

            receiver = work / "blank"
            prepare = "\n".join([
                "import json, sys",
                "from pathlib import Path",
                "sys.path.insert(0, sys.argv[1])",
                "from replay_image_optimization import prepare",
                "print(json.dumps(prepare(Path(sys.argv[2]))))",
            ])
            result = subprocess.run(
                [sys.executable, "-I", "-B", "-c", prepare, str(runner.parent), str(receiver)], **options
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            hashes = json.loads(result.stdout)
            self.assertEqual({p.relative_to(receiver).as_posix() for p in receiver.rglob("*") if p.is_file()}, inputs)
            by_name = {Path(path).name: digest for path, digest in hashes.items()}
            self.assertEqual(len(hashes), len(inputs))
            for name, digest in hashes.items():
                self.assertEqual(hashlib.sha256((install / name).read_bytes()).hexdigest(), digest, name)
            for name in inputs:
                self.assertEqual(hashlib.sha256((receiver / name).read_bytes()).hexdigest(), by_name[Path(name).name], name)

    def test_all_shipped_native_cases_can_be_selected(self):
        cases = replay.catalog()
        actual = set()
        for source in (PACK / "assets/cases/Editor").glob("*.cs"):
            methods = re.findall(r"\[(?:UnityTest|Test)\]\s+public (?:void|IEnumerator) (\w+)\(",
                                 source.read_text(encoding="utf-8"))
            # One file may contain more than one fixture. Resolve each leaf to its declaring class.
            for method in methods:
                text = source.read_text(encoding="utf-8").split(f" {method}(", 1)[0]
                owner = re.findall(r"\bclass (\w+Cases)\b", text)[-1]
                actual.add(f"{owner}.{method}")
        self.assertEqual(set(cases), actual)
        all_cases = replay.select_cases(cases, [])
        self.assertCountEqual(all_cases, actual)
        for name in all_cases:
            self.assertEqual(replay.select_cases(cases, [name, name]), [name])
            self.assertIn(name, replay.select_cases(cases, [name.partition(".")[0]]))
        with self.assertRaises(ValueError):
            replay.select_cases(cases, ["misspelled"])

    def test_skips_duplicates_unrelated_leaves_and_empty_reports_cannot_pass(self):
        case = next(iter(replay.catalog()))
        expected = [case]
        name = f"{replay.NAMESPACE}.{case}"
        with tempfile.TemporaryDirectory() as run:
            result = Path(run) / "results.xml"
            for leaves in ([], [(name, "Skipped")], [(name, "Passed"), (name, "Passed")],
                           [("Unrelated.SameMethod", "Passed")], [(name, "Failed")], [(name, "Passed")]):
                root = ET.Element("test-run", result="Passed")
                for full_name, status in leaves:
                    ET.SubElement(root, "test-case", fullname=full_name, result=status)
                ET.ElementTree(root).write(result)
                with self.subTest(leaves=leaves):
                    if leaves == [(name, "Passed")]:
                        replay.verify_results(result, expected)
                    else:
                        with self.assertRaises(ValueError):
                            replay.verify_results(result, expected)
