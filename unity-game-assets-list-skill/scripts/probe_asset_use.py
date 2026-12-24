"""Capture selected Unity assets in a disposable project, without building a Player."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

import player_assets

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "unity-code-skill/scripts"))
from hidden_process import hidden_process_options
from unity_task_workspace import temporary_path


def local_file(project, name):
    if not name.startswith("Assets/") or "\\" in name or any(p in ("", ".", "..") for p in name.split("/")):
        raise ValueError(f"Expected a project-relative Assets path: {name}")
    path = project / name
    if not path.is_file() or path.resolve() != path or not path.is_relative_to(project / "Assets"):
        raise ValueError(f"Missing or linked file: {name}")
    return name


def capture(args):
    project = args.project.resolve(strict=True)
    work = args.work.resolve()
    if work.is_relative_to(project) and not work.is_relative_to(project / "Cache"):
        raise ValueError("Keep the receiver outside project inputs in a fresh task workspace.")
    paths = sorted(set(local_file(project, p) for p in args.path))
    scene = local_file(project, args.play_scene) if args.play_scene else ""
    if scene and not scene.endswith(".unity"):
        raise ValueError("Play entry must be an exact scene asset.")
    if not paths or not 1 <= args.frames <= 3600 or not 0 <= args.previews <= 256:
        raise ValueError("Select paths, 1..3600 frames and 0..256 previews.")
    if args.camera and (not scene or not all(1 <= n <= 4096 for n in args.viewport)):
        raise ValueError("Camera capture requires Play Mode and a viewport up to 4096 per side.")
    layouts = getattr(args, "layouts", False)
    if layouts and (scene or args.native_hash or not args.full_graph):
        raise ValueError("Prefab layout checks require an isolated reverse graph without Play Mode or reimport.")
    if args.native_hash and scene:
        raise ValueError("Keep native hashing separate from Play Mode observations.")
    before = player_assets.source_fingerprint(project, direct=True)
    work.mkdir()
    temp = work / "tmp"
    temp.mkdir()
    receiver = work / "Project"
    editor = receiver / "Assets/QinPlayerAssetReport/Editor"
    if args.inventory:
        sources = {s: Path(__file__).with_name(s).read_bytes() for s in player_assets.EDITOR_SOURCES}
        player_assets.stage(project, receiver, sources)
    else:
        player_assets.copy_project_inputs(project, receiver)
        if layouts:
            player_assets.seed_import_cache(project, receiver)
        player_assets.embed_resolved_packages(project, receiver / "Packages")
        editor.mkdir(parents=True)
    if scene:
        editor = editor / "PlayCheck"
        editor.mkdir()
        (editor / "Probe.asmdef").write_text(json.dumps(dict(
            name="Qin.UnityAssets.Probe", includePlatforms=["Editor"], optionalUnityReferences=["TestAssemblies"],
            defineConstraints=["UNITY_INCLUDE_TESTS"])), encoding="utf-8")
    probe = "UnityAssetUseProbe.cs"
    # Some Unity versions define UNITY_INCLUDE_TESTS in ordinary Editor assemblies
    # even when this project has no test framework package.
    prefix = b"#define QIN_ASSET_PLAY_PROBE\n" if scene else b""
    (editor / probe).write_bytes(prefix + Path(__file__).with_name(probe).read_bytes())
    if before != player_assets.source_fingerprint(project, direct=True):
        raise ValueError("Project inputs changed during staging.")
    request = work / "request.json"
    request.write_text(json.dumps(dict(paths=paths, scene=scene, frames=args.frames, previews=args.previews, layouts=layouts,
                                       camera=args.camera, frameWidth=args.viewport[0], frameHeight=args.viewport[1],
                                       graph=args.full_graph, inventory=args.inventory, nativeHash=args.native_hash)), encoding="utf-8")
    output = work / "native.json"
    inventory = work / "player-assets.json"
    tmp = str(temporary_path(temp))
    env = dict(os.environ, TMP=tmp, TMPDIR=tmp, TEMP=tmp, DOTNET_EnableDiagnostics="0",
               UPM_CACHE_ROOT=str(work / "upm"), QIN_ASSET_USE_REQUEST=str(request),
               QIN_PLAYER_ASSETS_OUTPUT=str(inventory), PYTHONDONTWRITEBYTECODE="1")
    for key in ("QIN_PLAYER_ASSETS_PROJECT", "QIN_PLAYER_ASSETS_ADDRESSABLES_RECEIPT"):
        env.pop(key, None)
    launcher = [sys.executable, "-B", str(args.unity_policy.resolve(strict=True))] if args.unity_policy else ["unity"]
    command = [*launcher, "run", str(receiver), "--timeout", str(args.timeout), "--no-tail",
               "--non-interactive", "--log-file", str(work / "unity.log"), "--", "-muteaudio",
               "-executeMethod", "Qin.UnityAssets.UnityAssetUseProbe.Run"]
    if layouts:
        command[command.index("--") + 1:command.index("--") + 1] = ["-nographics", "-job-worker-count", "2"]
    test = "Qin.UnityAssets.UnityAssetUseProbe.Capture"
    if scene:
        command = [*launcher, "test", str(receiver), "--timeout", str(args.timeout), "--non-interactive",
                   "--mode", "EditMode", "--filter", test, "--output", str(work / "tests.xml"), "--",
                   "-muteaudio", "-logFile", str(work / "unity.log")]
    profile = getattr(args, "build_profile", None)
    if profile:
        player_assets.web_profile(project, profile)
    player_assets.select_target(command, args.build_target, profile)
    with (work / "launcher.log").open("wb") as log:
        status = subprocess.run(command, cwd=work, env=env, stdout=log, stderr=subprocess.STDOUT,
                                **hidden_process_options())
    if status.returncode or not output.is_file():
        raise RuntimeError(f"Unity exit {status.returncode}, no accepted capture. Inspect {work}/unity.log and launcher.log")
    if scene:
        cases = ET.parse(work / "tests.xml").findall(".//test-case")
        if len(cases) != 1 or cases[0].get("fullname") != test or cases[0].get("result") != "Passed":
            raise ValueError("Expected one passing Play Mode capture.")
    native = json.loads(output.read_bytes())
    if (native["schema"] != "unity-asset-probe/1" or native["scene"] != scene
            or (args.build_target and native["target"] != args.build_target)
            or sorted(row["path"] for row in native["rows"]) != paths
            or (layouts and native.get("layoutProbe") != 3)
            or native["fullGraph"] != args.full_graph or (scene and native["sampledFrames"] < args.frames)):
        raise ValueError("Unity did not finish the requested observations.")
    if before != player_assets.source_fingerprint(project, direct=True):
        raise ValueError("Source changed while Unity was running. Re-capture.")
    native["sourceInputsFingerprint"] = before
    native["project"] = str(project)
    if profile:
        native["profilePath"] = profile
    for row in native["rows"]:
        if row.get("preview") and not (work / row["preview"]).is_file():
            raise ValueError(f"Missing preview for {row['path']}")
    if args.camera and (not native.get("cameraFrame") or not (work / "camera.png").is_file()):
        raise ValueError("Camera capture missing.")
    if args.inventory:
        plan = json.loads(inventory.read_bytes())
        if plan["issues"] or plan["target"] != native["target"]:
            raise ValueError("Incomplete or mismatched Player inventory.")
        plan.update(sourceFingerprint=player_assets.source_fingerprint(project), sourceInputsFingerprint=before, sourceChangedDuringCapture=False)
        plan_file = work / "inventory.json"
        player_assets.publish_complete_report(plan_file, plan)
        native["inventorySha256"] = hashlib.sha256(plan_file.read_bytes()).hexdigest()
    (work / "probe.json").write_text(json.dumps(native, indent=2), encoding="utf-8")
    return native


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, type=Path)
    parser.add_argument("--work", required=True, type=Path)
    parser.add_argument("--unity-policy", type=Path, help="Project launcher if required, otherwise use unity")
    parser.add_argument("--build-target", help="Select a Unity target in the disposable receiver")
    parser.add_argument("--native-hash", action="store_true", help="Hash single-mip RGBA32 imports in isolation")
    parser.add_argument("--path", required=True, action="append")
    parser.add_argument("--previews", type=int, default=12)
    parser.add_argument("--build-profile", help="Matching WebGL Build Profile path under Assets")
    parser.add_argument("--layouts", action="store_true", help="Measure screen-space prefab layouts in both orientations with --full-graph")
    parser.add_argument("--inventory", action="store_true", help="Also collect current Player inputs")
    parser.add_argument("--full-graph", action="store_true", help="Inspect reverse dependencies across Assets and Packages")
    parser.add_argument("--play-scene", help="Opt in to Play Mode in an authorized offline entry scene")
    parser.add_argument("--camera", default="", help="Unique active camera for one final rendered frame")
    parser.add_argument("--viewport", type=int, nargs=2, default=(540, 960), metavar=("WIDTH", "HEIGHT"))
    parser.add_argument("--frames", type=int, default=90)
    parser.add_argument("--timeout", type=int, default=900)
    args = parser.parse_args()
    try:
        native = capture(args)
        print(json.dumps(dict(result=str(args.work.resolve() / "probe.json"), count=len(native["rows"]), frames=native["sampledFrames"])))
    except (ET.ParseError, ValueError, RuntimeError, OSError, KeyError, subprocess.SubprocessError) as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    main()
