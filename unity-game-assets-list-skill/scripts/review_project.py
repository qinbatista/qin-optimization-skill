"""Open a read-only Unity source review with all output in the selected game's Cache."""

import argparse
import base64
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
import time
from uuid import uuid4

from audit_assets import IMAGES, audit, exact_path, git, read, save, unique
from texture_budget import attach
from texture_review import analyze
from hidden_process import hidden_process_options
from player_gallery import project_view, render_page, write_review
from live_gallery import Gallery, read_review
import visual_review
from review_priorities import LAYOUT_VERSION
from player_assets import EDITOR_SOURCES, capture, publish_complete_report, source_fingerprint, web_profile
import webgl_delivery
from scene_assets import META_GUID, scene_guids


FILES = ("index.html", "assets.csv", "audit.json")
WORKFLOW = Path.home() / ".agents/skills/qin-codex-skills/workflow-skill/scripts"


@contextmanager
def review_directory(project, task, keep):
    """Allocate one fresh run and protect only a requested, complete snapshot."""
    cache = project / "Cache"
    if cache.resolve() != cache or cache.is_symlink():
        raise ValueError("The game's Cache must be a local directory, not a link.")
    if not WORKFLOW.is_dir():
        run = cache / ("temp-asset-review-" + uuid4().hex)
        if any((root / ".git").exists() for root in (project, *project.parents)):
            ignored = subprocess.run(["git", "-C", str(project), "check-ignore", "-q", "--", run.relative_to(project).as_posix()], capture_output=True, timeout=30, **hidden_process_options())
            if ignored.returncode:
                raise ValueError("Ignore the game's Cache in Git before reviewing.")
            if git(project, "ls-files", "-z", "--", "Cache"):
                raise ValueError("The game's Cache contains tracked files.")
        run.mkdir(mode=0o700, parents=True)
        complete = False
        try:
            yield run / "review"
            complete = keep
        finally:
            if not complete:
                shutil.rmtree(run)
        return

    sys.path.insert(0, str(WORKFLOW))
    import task_artifact_paths as paths
    import task_cache_cleanup as cleanup

    run = paths.resolve_task_artifact_root(project, task, create=True)
    if not keep:
        try:
            yield run / "review"
        finally:
            # Unity can finish writing its import database just after the CLI exits.
            # Only retry this exact registered run. A live consumer always wins.
            try:
                for attempt in range(3):
                    result = cleanup.checkpoint(project, task, phase="delivery", current_run=run,
                                                apply=True, requested_only=True, budget_seconds=120)
                    if result["requested_complete"]:
                        break
                    reasons = {item.get("reason") for item in result["results"] if item.get("reason")}
                    if attempt == 2 or not reasons <= {"run changed during consumer readback",
                                                        "active open files or working directory"}:
                        print(f"Unity review cleanup pending for {run}: {reasons}", file=sys.stderr)
                        break
                    time.sleep(1 + attempt)
            except (OSError, ValueError, RuntimeError) as error:
                print(f"Unity review cleanup pending for {run}: {error}", file=sys.stderr)
        return

    plan = dict(purpose="Saved Unity asset review", delete=["."], outputs=[], trigger="verified-result-reported",
                retain=[dict(path="review/" + name, kind="user-hold", consumer="Local project asset review", reason="Requested offline report and source inventory", until="The owner retires this saved review") for name in FILES])
    try:
        cleanup.plan_run(project, task, run, plan)
        yield run / "review"
        cleanup.touch_run(project, task, run, state="retained", reason="Saved local asset review for this game")
    except BaseException:
        cleanup.plan_run(project, task, run, dict(plan, retain=[]))
        result = cleanup.checkpoint(project, task, phase="delivery", current_run=run, apply=True, requested_only=True)
        if not result["requested_complete"]:
            print(f"Review cleanup pending: {run}", file=sys.stderr)
        raise


def browser_page(page):
    """Defer native rasters on loopback. The saved HTML stays self-contained."""
    images = {}

    def defer(match):
        key = "image/" + secrets.token_urlsafe(16)
        images[key] = (match[1].decode("ascii"), match.span(2))
        return b'"fullImage":"' + key.encode("ascii") + b'"'

    # Keep only offsets into this snapshot. A request never names a file on disk.
    content = re.sub(rb'"fullImage":"data:(image/(?:png|jpeg|gif|webp|bmp));base64,([^"]+)"', defer, page)
    if images:
        content = content.replace(b"img-src data: blob:", b"img-src 'self' data: blob:", 1)
    return content, images


def serve(page, summary, gallery=None, *, idle_timeout=3600):
    """Serve a private review and its embedded images without directory access."""
    route = "/" + secrets.token_urlsafe(24) + "/"
    snapshot = page
    html, images = browser_page(snapshot)

    class ReviewHandler(BaseHTTPRequestHandler):
        timeout = 10

        def do_GET(self):
            nonlocal snapshot, html, images
            if self.headers.get("Host") != host or not self.path.startswith(route):
                self.send_error(404)
                return
            revision = gallery is not None and self.path == route + "revision"
            if gallery is not None:
                with gallery.lock:
                    gallery.refresh(check_graph=revision or self.path == route)
                    if snapshot is not gallery.page:
                        snapshot = gallery.page
                        html, images = browser_page(snapshot)
                    source, content, lookup = snapshot, gallery.revision.encode() if revision else html, images
            else:
                source, content, lookup = snapshot, html, images
            mime = ("text/plain" if revision else "text/html") + "; charset=utf-8"
            if self.path != route and not revision:
                image = lookup.get(self.path[len(route):])
                if image is None:
                    self.send_error(404)
                    return
                mime, (start, end) = image
                try:
                    content = base64.b64decode(memoryview(source)[start:end], validate=True)
                except ValueError:
                    self.send_error(404)
                    return
            if not content:
                self.send_error(404)
                return
            self.server.last_seen = time.monotonic()
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Frame-Options", "DENY")
            self.end_headers()
            try:
                self.wfile.write(content)
            except (BrokenPipeError, ConnectionResetError, TimeoutError):
                return

        def log_message(self, *args):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), ReviewHandler) as server:
        host = f"127.0.0.1:{server.server_port}"
        server.timeout = min(1, idle_timeout / 4)
        server.last_seen = time.monotonic()
        print(json.dumps(dict(summary, url="http://" + host + route, idleSeconds=idle_timeout)), flush=True)
        while time.monotonic() - server.last_seen < idle_timeout:
            server.handle_request()


def reconcile_serialized_sizes(project, isolated, receipt):
    """A Unity import can reserialize a cache asset in the isolated copy."""
    changes = {}
    for item in receipt["assets"]:
        name = exact_path(item["path"])
        if not name.startswith("Assets/") or not name.lower().endswith((".asset", ".mat")):
            continue
        source = project / name
        if not source.is_file() or source.stat().st_size == item["bytes"]:
            continue
        identities = []
        for root in (project, isolated):
            path = root / name
            meta = root / (name + ".meta")
            if path.resolve() != path or meta.resolve() != meta or not path.is_file():
                raise ValueError(f"Unexpected serialized asset location: {name}")
            match = META_GUID.search(meta.read_bytes())
            if not match:
                raise ValueError(f"Missing serialized asset identity: {name}")
            identities.append(match[1])
        if identities[0] != identities[1] or (isolated / name).stat().st_size != item["bytes"]:
            raise ValueError(f"Isolated import does not match the saved asset: {name}")
        changes[name] = item["bytes"]
        item["bytes"] = source.stat().st_size
    if changes:
        receipt["isolatedImportBytes"] = changes


def local_inventory(project, task, policy, build_target=None, build_profile=None):
    """Run the local Unity exporter in a disposable copy without registry lookups."""
    import unity_task_workspace as workspace
    launcher = [sys.executable, "-B", str(policy.resolve(strict=True))] if policy else ["unity"]
    with review_directory(project, task + "-inputs", False) as work:
        workspace.begin(project, work.parent, task + "-inputs")
        work.mkdir()
        try:
            sources = None
            if build_target == "WebGL":
                sources = {name: Path(__file__).with_name(name).read_bytes() for name in EDITOR_SOURCES}
                sources["UnityPlayerAssetReport.cs"] = b"#define QIN_WEBGL_REVIEW\n" + sources["UnityPlayerAssetReport.cs"]
            receipt = capture(project, work, launcher, editor_sources=sources, build_target=build_target,
                              build_profile=build_profile)
            if build_target and receipt.get("target") != build_target:
                raise ValueError(f"Requested {build_target}, but Unity reported {receipt.get('target')}.")
            reconcile_serialized_sizes(project, work / "Project", receipt)
            if build_target == "WebGL" and not receipt["issues"]:
                remote = work / "Project/ServerData/WebGL"
                webgl_delivery.attach(receipt, project, work / "WebGL", work / "packed.tsv",
                                      remote if remote.is_dir() else None,
                                      work / "Project/Library/com.unity.addressables/buildlayout.json")
        except (OSError, ValueError, RuntimeError) as error:
            details = []
            for log in (work / "launcher.log", work / "unity.log"):
                if log.is_file():
                    with log.open("rb") as stream:
                        stream.seek(max(0, log.stat().st_size - 2048))
                        details.append(stream.read().decode("utf-8", errors="replace"))
            raise RuntimeError(f"{error}\n" + "\n".join(details)) from error
        publish_complete_report(work / "verified.json", receipt)
        return receipt


def review_player(args, report, local=None):
    """Only use a complete Player snapshot for this exact set of saved Unity inputs."""
    project = Path(report["project"])
    if local is None and args.player_inventory is None:
        return None, "sources-only"
    receipt = read(args.player_inventory) if local is None else local
    if (not isinstance(receipt, dict) or not receipt.get("assets") or not receipt.get("target")
            or receipt.get("sourceChangedDuringCapture") is not False or receipt.get("sizeBasis") != "source-file"
            or receipt.get("sourceInputsFingerprint") != report["sourceInputsFingerprint"]):
        raise ValueError("The Player inventory is stale or belongs to another project.")
    view = project_view(receipt, None, args.title or project.name, args.language)
    view["projectId"] = None
    if "sceneGuids" not in receipt:
        view["sceneGuids"] = scene_guids(receipt, project)
    report["player"] = {k: view[k] for k in ("projectId", "target", "editorVersion", "capturedAt", "scenes", "sceneGuids")}
    report["player"]["addressableScenes"] = view.get("addressableScenes", [])
    if receipt.get("profilePath"):
        report["player"]["profilePath"] = view["profilePath"] = receipt["profilePath"]
    if "webgl" in receipt:
        report["player"]["coreBytes"] = webgl_delivery.validate(receipt["webgl"], receipt)
        report["player"]["webgl"] = view["webgl"] = receipt["webgl"]
        report["player"]["deliveryBytes"] = sum(f["bytes"] for f in receipt["webgl"]["files"])
    if receipt.get("isolatedImportBytes"):
        report["player"]["isolatedImportBytes"] = receipt["isolatedImportBytes"]
    inputs = {row["path"]: row for row in view["assets"]}
    report["player"]["bytes"] = sum(row["bytes"] for row in inputs.values())
    report.update(target=view["target"], packedBytes=report["player"].get("deliveryBytes", report["player"]["bytes"]))
    report["player"]["packages"] = [a.copy() for a in inputs.values() if a["path"].startswith("Packages/")]
    for row in report["rows"]:
        entry = inputs.get(row["path"])
        if entry and entry["bytes"] == row["bytes"]:
            row.update(packedBy=entry["includedBy"], sceneIndices=entry.get("sceneIndices", []))
            if "webgl" in view and row["image"]:
                for owner in row["incoming"]:
                    if owner.lower().endswith((".spriteatlas", ".spriteatlasv2")) and owner in inputs:
                        related = view["webgl"].setdefault("related", {}).setdefault(entry["path"], [])
                        if owner not in related:
                            related.append(owner)
    return view, "current"


def measure_layout(project, args, report):
    """Collect imported sizes, reverse edges and two prefab views without entering the game."""
    from probe_asset_use import capture as probe
    import unity_task_workspace as workspace

    paths = [r["path"] for r in report["rows"] if r["path"].startswith("Assets/")
             and Path(r["path"]).suffix.lower() in IMAGES]
    if not paths:
        return None
    task = args.task_id + "-layout"
    with review_directory(project, task, False) as work:
        workspace.begin(project, work.parent, task)
        options = argparse.Namespace(project=project, work=work, path=paths, layouts=True, full_graph=True,
                                     previews=0, frames=90, play_scene=None, camera=None, viewport=(540, 960),
                                     native_hash=False,
                                     inventory=False, build_target=report["target"], build_profile=report.get("player", {}).get("profilePath"),
                                     timeout=1500,
                                     unity_policy=args.unity_policy)
        return probe(options)


def attach_layout(report, probe):
    """Never import a different project's reverse graph, an incomplete scan or a stale GUID."""
    rows = {r["path"]: r for r in report["rows"] if r["path"].startswith("Assets/")
            and Path(r["path"]).suffix.lower() in IMAGES}
    native = unique(probe["rows"])
    if (probe.get("schema") != "unity-asset-probe/1" or probe.get("layoutProbe") != LAYOUT_VERSION
            or probe.get("fullGraph") is not True or probe.get("project") != report["project"]
            or probe.get("sourceInputsFingerprint") != report["sourceInputsFingerprint"]
            or probe.get("target") != report["target"] or probe.get("version") != report["player"]["editorVersion"]
            or probe.get("profilePath") != report["player"].get("profilePath")
            or native.keys() != rows.keys() or any(not r.get("guid") or r["guid"] != native[p].get("guid")
                                                   for p, r in rows.items())):
        raise ValueError("Need a current complete layout probe for this project, platform, Editor and GUID set.")
    for path, row in rows.items():
        record = native[path]
        # Never let a layout-only scan erase gameplay observations.
        previous = row.get("unity", {})
        observed = previous.get("observations", [])
        row["unity"] = dict(record, observations=observed + [o for o in record["observations"] if o not in observed])
        row["incoming"] = sorted(set(row["incoming"]).union(record["incoming"]))
    report["layoutProbe"] = dict(version=LAYOUT_VERSION, skipped=probe.get("skippedLayouts", 0),
                                 images=sum(bool(r.get("layouts")) for r in native.values()))


def add_layout(project, args, report):
    if args.probe:
        supplied = read(args.probe)
        if supplied.get("layoutProbe") == LAYOUT_VERSION:
            attach_layout(report, supplied)
            return True
        return False
    if not args.layout_probe or report.get("layoutProbe", {}).get("version") == LAYOUT_VERSION:
        return False
    try:
        probe = measure_layout(project, args, report)
        if not probe:
            return False
        attach_layout(report, probe)
        return True
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        # A failed optional probe must not turn an unmeasured image into an unused one.
        print(f"Layout probe unavailable. Keeping verified inventory only: {error}", file=sys.stderr)
        return False


def attach_play(report, probe):
    """Use a Play Mode receipt as sampled display evidence, never as full coverage."""
    scene = probe.get("scene")
    rows = {r["path"]: r for r in report["rows"]}
    native = unique(probe["rows"])
    if (probe.get("schema") != "unity-asset-probe/1" or not scene or not scene.endswith(".unity")
            or scene not in rows or not native or probe.get("sampledFrames", 0) < 1
            or probe.get("project") != report["project"] or probe.get("target") != report["target"]
            or probe.get("sourceInputsFingerprint") != report["sourceInputsFingerprint"]
            or probe.get("version") != report["player"]["editorVersion"]
            or probe.get("profilePath") != report["player"].get("profilePath")
            or any(p not in rows or not r.get("guid") or r["guid"] != rows[p].get("guid") for p, r in native.items())):
        raise ValueError("Need a current Play Mode capture for this project, scene, target and GUIDs.")
    for path, row in native.items():
        current = rows[path].get("unity") or {}
        if current and any(current.get(k) != row.get(k) for k in ("width", "height", "role")):
            raise ValueError(f"Play Mode import differs from the layout probe for {path}.")
    for path, row in native.items():
        target = rows[path]
        existing = target.get("unity") or row
        samples = existing.get("observations", [])
        target["unity"] = dict(existing, observations=samples + [o for o in row["observations"] if o not in samples])
        target["incoming"] = sorted(set(target["incoming"]).union(row["incoming"]))
    report.setdefault("playSamples", {})[scene] = probe["sampledFrames"]


def add_measurements(project, args, report):
    changed = add_layout(project, args, report)
    for path in args.play_probe:
        attach_play(report, read(path))
        changed = True
    return changed


def upgrade_layout(project, args, output, gallery):
    measure = (args.probe or args.play_probe or
               (args.layout_probe and gallery.view.get("layoutProbe", {}).get("version") != LAYOUT_VERSION))
    if not measure and not gallery.upgraded:
        return output, gallery
    report, view = read_review(output, project, verify_snapshot=True)
    changed = measure and add_measurements(project, args, report)
    if not changed and not gallery.upgraded:
        return output, gallery
    # Persist the installed package-only template as well as its re-ranked results.
    view = dict(gallery.view)
    view.pop("initialScene", None)
    if changed:
        for key in ("layoutProbe", "playSamples"):
            if key in report:
                view[key] = report[key]
        view["visualReview"] = visual_review.build(project, report["rows"], view)
    if source_fingerprint(project, direct=True) != report["sourceInputsFingerprint"]:
        raise ValueError("Game changed during layout checks. Reopen the asset review.")
    # Save a new three-file review. Leave the previous review intact for its current readers.
    with review_directory(project, args.task_id, True) as upgraded:
        args.out = upgraded
        save(args, report)
        render_page(upgraded / "index.html", view)
        return upgraded, Gallery(project, upgraded, args.initial_scene, idle_timeout=args.idle_timeout)


def saved_gallery(project, args):
    """Reuse only a complete, unchanged scene review in this exact Unity project's Cache."""
    cache = project / "Cache"
    if cache.resolve() != cache or not cache.is_dir():
        return None
    fingerprint = source_fingerprint(project, direct=True)
    candidates = []
    for run in cache.glob("temp-*"):
        review = run / "review"
        try:
            if (run.resolve() == run and review.resolve() == review
                    and all((review / name).is_file() and (review / name).resolve() == review / name
                            for name in FILES)):
                candidates.append(((review / "audit.json").stat().st_mtime_ns, review))
        except (OSError, RuntimeError):
            continue
    for _, review in sorted(candidates, reverse=True):
        try:
            gallery = Gallery(project, review, args.initial_scene, idle_timeout=args.idle_timeout,
                              expected=(fingerprint, args.build_target, args.title, args.language))
        except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError):
            continue
        if gallery.view.get("profilePath") != getattr(args, "build_profile", None):
            continue
        if source_fingerprint(project, direct=True) == fingerprint:
            return review, gallery
        break
    return None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True, help="Root containing Assets, Packages and ProjectSettings")
    parser.add_argument("--layout-probe", action=argparse.BooleanOptionalAction, default=None,
                        help="Inspect screen-space prefabs and dependencies in isolation (default for live WebGL)")
    parser.add_argument("--probe", type=Path, help="Native texture probes from these same Unity inputs and target")
    parser.add_argument("--play-probe", type=Path, action="append", default=[],
                        help="Add a matching Play Mode receipt, repeat for other scenes and device sizes")
    parser.add_argument("--bounds", type=Path, help="Compute texture budgets from current consumer measurements")
    parser.add_argument("--usage", type=Path, help="Snapshot-bound game review of peak display and zoom")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--local", action="store_true", help="Capture fresh scenes and Addressables from this project (default)")
    source.add_argument("--live", action="store_true", help="Open the whole platform, reusing matching build evidence")
    parser.add_argument("--build-profile", help="Use a specific WebGL Build Profile under Assets")
    parser.add_argument("--build-target", help="Unity build target in the isolated copy, for example Android")
    parser.add_argument("--idle-timeout", type=int, default=3600, help="Seconds without a page request or heartbeat")
    parser.add_argument("--unity-policy", type=Path, help="Project Unity CLI launcher for --local")
    parser.add_argument("--initial-scene", help="Scene to select on the live website")
    source.add_argument("--sources-only", action="store_true", help="Inspect source files without Unity or scene attribution")
    source.add_argument("--inventory", dest="player_inventory", type=Path, help="Complete matching Player inventory")
    parser.add_argument("--title", help="Display name of this game")
    parser.add_argument("--language", choices=("en", "zh"))
    parser.add_argument("--max-bytes", type=int, default=1000000)
    parser.add_argument("--edge", type=int, default=4092)
    parser.add_argument("--task-id", default=os.environ.get("CODEX_THREAD_ID") or os.environ.get("CLAUDE_CODE_SESSION_ID")
                        or "asset-review-" + uuid4().hex)
    parser.add_argument("--serve", action="store_true", help="Print a private loopback URL while the review is active")
    parser.add_argument("--keep", action="store_true", help="Keep the offline snapshot after serving")
    parser.set_defaults(inventory=None, probe=None, spec=None, path=None, scene_id=None, routes=None)
    args = parser.parse_args(argv)
    args.language = args.language or ("zh" if args.live else "en")
    # The selected Unity project owns every capture. Never infer an inventory from siblings.
    args.local = not (args.sources_only or args.player_inventory)
    if args.local and not args.build_target:
        args.build_target = "WebGL"
    if args.live:
        args.serve = args.keep = True
    if args.layout_probe is None:
        args.layout_probe = args.live and args.build_target == "WebGL"
    if args.play_probe and not args.local:
        parser.error("--play-probe needs a complete local or live review.")
    if args.sources_only and args.serve:
        parser.error("A source-only audit has no verified scene page. Use --live to open the game.")
    if args.idle_timeout <= 0:
        parser.error("Use a positive idle timeout.")
    if args.build_target and not args.local:
        parser.error("--build-target requires a fresh or live Unity project capture.")
    args.quick = args.sources_only and not args.probe
    if min(args.max_bytes, args.edge) <= 0:
        parser.error("Use positive byte and pixel thresholds.")
    try:
        project = args.project.resolve(strict=True)
        if not (project / "ProjectSettings/ProjectVersion.txt").is_file():
            parser.error("Select a Unity project root containing ProjectSettings/ProjectVersion.txt.")
        if args.build_profile and (not args.local or args.build_target != "WebGL"):
            parser.error("--build-profile requires a local WebGL review.")
        if args.build_profile or (args.live and args.build_target == "WebGL"):
            args.build_profile = web_profile(project, args.build_profile)
        if args.unity_policy and not args.local:
            parser.error("--unity-policy requires --local.")
        if args.initial_scene and not args.serve:
            parser.error("--initial-scene requires --serve.")
        if (args.live and not (args.bounds or args.usage)
                and (not args.probe or read(args.probe).get("layoutProbe") == LAYOUT_VERSION)
                and args.max_bytes == 1000000 and args.edge == 4092):
            existing = saved_gallery(project, args)
            if existing:
                output, gallery = upgrade_layout(project, args, *existing)
                summary = dict(output=str(output), index=str(output / "index.html"), kept=True,
                               playerStatus="current", playerBytes=gallery.player_bytes, coreBytes=gallery.core_bytes,
                               profile=gallery.view.get("profile"), playSamples=gallery.view.get("playSamples"),
                               deliveryBytes=gallery.delivery_bytes, reused=True, layoutProbe=gallery.view.get("layoutProbe"),
                               uiSharing=gallery.view.get("uiSharing", {}).get("counts"),
                               visualReview=gallery.view.get("visualReview", {}).get("counts"),
                               target=gallery.view["target"], previews=sum("preview" in a for a in gallery.assets.values()))
                serve(b"", summary, gallery, idle_timeout=args.idle_timeout)
                return 0
        local = local_inventory(project, args.task_id, args.unity_policy, args.build_target,
                                args.build_profile) if args.local else None
        keep = args.keep or not args.serve
        with review_directory(project, args.task_id, keep) as output:
            os.environ.update(TMP=str(output.parent), TEMP=str(output.parent), TMPDIR=str(output.parent))
            report = audit(args)
            probe_target = report["target"]
            player, state = review_player(args, report, local)
            if probe_target and player and probe_target != player["target"]:
                raise ValueError("Probe and Player inventory targets differ")
            report["playerStatus"] = state
            if player and args.player_inventory is None and add_measurements(project, args, report):
                for key in ("layoutProbe", "playSamples"):
                    if key in report:
                        player[key] = report[key]
            findings = analyze(report, read(args.usage), graph_ready=not args.quick)
            if args.bounds:
                attach(report, read(args.bounds))
            args.out = output
            summary = save(args, report)
            index = output / FILES[0]
            previews = write_review(report, index, title=args.title, language=args.language, player=player)
            gallery = (Gallery(project, output, args.initial_scene, idle_timeout=args.idle_timeout)
                       if args.serve and player else None)
            page = b"" if gallery else index.read_bytes()
            summary.update(uiSharing=player.get("uiSharing", {}).get("counts") if player else None,
                           visualReview=player.get("visualReview", {}).get("counts") if player else None,
                           layoutProbe=report.get("layoutProbe"), playSamples=report.get("playSamples"),
                           profile=player.get("profile") if player else None, target=report.get("target"),
                           reused=False, textures=findings, index=str(index), previews=previews, kept=keep, playerStatus=state,
                           playerBytes=sum(a["bytes"] for a in player["assets"]) if player else None,
                           coreBytes=report.get("player", {}).get("coreBytes"),
                           deliveryBytes=report.get("player", {}).get("deliveryBytes"))
            if not keep:
                serve(page, summary, gallery, idle_timeout=args.idle_timeout)
        if not args.serve:
            print(json.dumps(summary))
        elif keep:
            serve(page, summary, gallery, idle_timeout=args.idle_timeout)
    except KeyboardInterrupt:
        return 130
    except (OSError, ValueError, TypeError, KeyError, RuntimeError, ImportError, subprocess.SubprocessError) as error:
        parser.exit(2, f"Asset review stopped: {error}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
