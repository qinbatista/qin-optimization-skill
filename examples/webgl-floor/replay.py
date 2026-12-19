"""Build and replay an isolated WebGL size probe. Run inside a tagged Unity workspace."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

SOURCE = Path(__file__).resolve().parent
HOST = Path.home() / ".agents/skills/qin-unity-skills"
EDITORS = {"63": ("6000.3.6f1", "17.3.0"), "67": ("6000.7.0f1", "17.7.0")}
CASES = {
    "all": {"lean", "empty", "flat", "stock", "safe", "lto", "canvas"},
    "63": {"oz", "ozempty", "modern", "modernempty", "standard"},
    "67u": {"nopoststrip", "unstripped", "prune", "pruneempty", "min", "minempty"},
}


def config(key):
    target, _, test = key.partition("-")
    version = target[:2]
    if (not re.fullmatch(r"6[37][bu]", target) or
            test not in CASES["all"] | CASES.get(version, set()) | CASES.get(target, set())):
        raise ValueError("Unknown probe " + key)
    editor, urp = EDITORS[version]
    settings = {
        "MODE": "DiskSizeMaxLTO" if version == "67" and test != "lto" else "DiskSizeLTO",
        "VARIANT": "clear" if test.endswith("empty") else test if test in {"stock", "canvas"} else "quad",
        "ARGS": "-Oz" if test.startswith(("modern", "oz")) else "",
    }
    flags = {
        "KEEP_PROBE": test == "flat",
        "NO_STRIP": test == "unstripped",
        "NO_POST": test == "nopoststrip",
        "EXPLICIT": test in {"safe", "canvas"},
        "WASM": version == "67" or test.startswith("modern") or test == "standard",
        "VARIANTS": test.startswith(("prune", "min")),
        "BLANK_VOLUME": test.startswith("min"),
    }
    settings.update({name: "yes" if active else "no" for name, active in flags.items()})
    return editor, urp if target.endswith("u") else None, settings


def build(work, key):
    version, urp, settings = config(key)
    base = work / key
    base.mkdir()  # Never write to a game or reuse a previous Library.
    project = base / "Probe.noindex"
    assets = project / "Assets"
    editor = assets / "Editor"
    editor.mkdir(parents=True)
    (project / "floor-probe").touch()
    (project / "ProjectSettings").mkdir()
    (project / "ProjectSettings/ProjectVersion.txt").write_text(f"m_EditorVersion: {version}\n")
    (project / "Packages").mkdir()
    deps = {"com.unity.render-pipelines.universal": urp} if urp else {}
    if settings["VARIANT"] == "canvas":
        deps["com.unity.ugui"] = "2.0.0"
    (project / "Packages/manifest.json").write_text(json.dumps({"dependencies": deps}) + "\n")
    source = (SOURCE / "FloorBuild.cs").read_text()
    if settings["VARIANT"] == "canvas":
        source = "#define FLOOR_CANVAS\n" + source
    if urp:
        source = "#define FLOOR_URP\n" + source
        shutil.copyfile(SOURCE / "Pipeline.cs", editor / "Pipeline.cs")
        if settings["VARIANTS"] == "yes":
            shutil.copyfile(SOURCE / "FloorVariants.cs", editor / "FloorVariants.cs")
    elif version.startswith("6000.7"):
        shutil.copyfile(SOURCE / "link.xml", assets / "link.xml")
    (editor / "FloorBuild.cs").write_text(source)
    shutil.copyfile(SOURCE / "Flat.shader", assets / "Flat.shader")
    out = base / "result"
    env = dict(os.environ, QIN_OUTPUT=str(out), UPM_CACHE_ROOT=str(work / "upm"))
    env.update({"QIN_" + k: v for k, v in settings.items()})
    cli = Path(os.environ.get("QIN_UNITY_ROOT", HOST)) / "unity-code-skill/scripts/unity_cli_daily.py"
    log = base / "editor.log"
    subprocess.run([
        sys.executable, "-B", str(cli), "run", str(project), "--editor-version", version,
        "--timeout", "1600", "--non-interactive", "--no-pager", "--log-file", str(log),
        "--no-tail", "--", "-buildTarget", "WebGL", "-executeMethod", "FloorBuild.Run",
        "-job-worker-count", "4"
    ], cwd=base, env=env, check=True)
    lines = [s for s in log.read_text(errors="replace").splitlines() if s.startswith("[Floor]")]
    if not any("result=Succeeded errors=0" in s for s in lines):
        raise RuntimeError(f"Check {log}")
    (out / "settings.json").write_text(json.dumps(dict(version=version, urp=urp, settings=settings,
                                                       build=lines), indent=2) + "\n")
    print(*lines, sep="\n", flush=True)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path, help="Existing disposable workspace directory")
    parser.add_argument("cases", nargs="+", help="For example 63b-empty 67u-lean")
    parser.add_argument("--build-only", action="store_true", help="Leave raw Unity output for inspection")
    parser.add_argument("--measure-only", action="store_true", help="Package existing raw output")
    args = parser.parse_args()
    work = args.work.resolve(strict=True)
    if args.build_only and args.measure_only:
        parser.error("Choose one operation or run both by omitting both switches")
    for key in args.cases:
        config(key)
    for key in args.cases:
        out = work / key / "result" if args.measure_only else build(work, key)
        if not args.build_only:
            from package_probe import package, verify
            package(out, key)
            verify(out, key, config(key)[2]["VARIANT"])


if __name__ == "__main__":
    main()
