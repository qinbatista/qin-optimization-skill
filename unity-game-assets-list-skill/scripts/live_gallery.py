"""Refresh known local sources in a verified Unity platform gallery."""

from hashlib import sha256
import json
from pathlib import Path
import re
import secrets
from threading import Lock

from player_gallery import json_script, page_template, project_view, restrict_to_packages, thumbnail
from webgl_delivery import package_paths, validate
from player_assets import source_fingerprint
import ui_sharing
import visual_review
import review_priorities


WATCH = """
<script>
const panes = document.querySelectorAll("main .grid[id]");
const store = (key, value) => {
  try {
    if (value === undefined) return sessionStorage.getItem(location.pathname + key);
    sessionStorage.setItem(location.pathname + key, value);
  } catch {}
};
for (const pane of panes) {
  const y = Number(store(pane.id));
  if (y > 0) pane.scrollTop = y;
  store(pane.id, "0");
}
async function checkFiles() {
  try {
    const response = await fetch("revision", {cache: "no-store"});
    if (response.ok && await response.text() !== "__REV__") {
      for (const pane of panes) store(pane.id, String(pane.scrollTop));
      return location.reload();
    }
  } catch {}
  setTimeout(checkFiles, __POLL__);
}
setTimeout(checkFiles, __POLL__);
</script>
"""


DATA_MARKER = '<script type="application/json" id="data">'


def read_review(review, root=None, *, expected=None, verify_snapshot=False):
    """Read the embedded data as JSON, without running cached web content."""
    report = json.loads((review / "audit.json").read_bytes())
    if report["playerStatus"] != "current" or (root is not None and Path(report["project"]) != root):
        raise ValueError("Capture and review this project's current Player inventory first.")
    page = (review / "index.html").read_text(encoding="utf-8")
    marker = DATA_MARKER
    if page.count(marker) != 1:
        raise ValueError("Expected one embedded scene inventory.")
    view = json.loads(page.split(marker, 1)[1].split("</script>", 1)[0])
    if not view.get("standalone") or not view["assets"]:
        raise ValueError("Expected a populated Player gallery.")
    if expected or verify_snapshot:
        if not view.get("platformReview") or view.get("sceneOnly"):
            raise ValueError("Refresh the old scene-only snapshot to include all platform inputs.")
        fingerprint, target, title, locale = expected or (None, None, None, view["locale"])
        player = report["player"]
        if (report["schema"] != "unity-asset-audit/1" or report.get("scene")
                or (fingerprint and report["sourceInputsFingerprint"] != fingerprint) or player.get("projectId")
                or report["target"] != view["target"] or (target and target != report["target"])
                or (title and view["title"] != title) or view["locale"] != locale
                or any(player.get(k) != view.get(k) for k in
                       ("target", "capturedAt", "scenes", "addressableScenes", "sceneGuids"))):
            raise ValueError("The saved page and current local inputs do not match.")
        project_view(dict(view, schema="unity-player-assets/1"), None, view["title"], locale)
        sources = {r["path"]: (r["bytes"], r["sceneIndices"], r["packedBy"])
                   for r in report["rows"] if r["packedBy"]}
        sources.update({a["path"]: (a["bytes"], a.get("sceneIndices", []), a["includedBy"])
                        for a in player["packages"] if a["path"].startswith("Packages/")})
        cards = {a["path"]: (a["bytes"], a.get("sceneIndices", []), a["includedBy"]) for a in view["assets"]}
        # The audit retains all build inputs. New galleries publish only the recorded subset.
        if sum(a[0] for a in sources.values()) != player["bytes"]:
            raise ValueError("The Player input total does not match its audit.")
        if view.get("packageOnly"):
            paths = package_paths(view)
            sources = {name: row for name, row in sources.items() if name in paths}
        if cards != sources:
            raise ValueError("The saved platform cards do not match their audit.")
        if view.get("webgl") != player.get("webgl") or (expected and target == "WebGL" and
                not view.get("webgl", {}).get("byLocation")):
            raise ValueError("Refresh the WebGL build evidence.")
        if "webgl" in view and validate(view["webgl"], dict(
                view, sourceInputsFingerprint=report["sourceInputsFingerprint"])) != player["coreBytes"]:
            raise ValueError("The saved WebGL measurement differs from its audit.")
    return report, view


class Gallery:
    def __init__(self, root, review, scene=None, *, expected=None, idle_timeout=3600):
        self.poll_ms = min(4000, idle_timeout * 400)
        report, self.view = read_review(review, root, expected=expected)
        self.upgraded = False
        if self.view.get("platformReview"):
            legacy = not self.view.get("packageOnly")
            restrict_to_packages(self.view)
            paths = {a["path"] for a in self.view["assets"]}
            ui = self.view.get("uiSharing", {})
            if (legacy or ui.get("schema") != ui_sharing.SCHEMA
                    or any(group["path"] not in paths for group in ui.get("groups", []))):
                self.view["uiSharing"] = ui_sharing.for_gallery(root, self.view)
                self.upgraded = True
            analysis = self.view.get("visualReview", {})
            if (self.upgraded or analysis.get("schema") != visual_review.SCHEMA
                    or analysis.get("projectWide") is not False
                    or analysis.get("ranking") != review_priorities.REVISION
                    or any(not item.get("packed") or item["path"] not in paths for item in analysis["sources"])
                    or any((row["kind"] == "exact" and "sameBytes" not in row)
                           or row["kind"] == "cleanup"
                           or any(not m.get("packed") or m["path"] not in paths for m in row["members"])
                           for row in analysis["proposals"])):
                # Recompute groups before ranking. Dropping individual members changes the evidence.
                self.view["visualReview"] = visual_review.build(root, report["rows"], self.view)
                self.upgraded = True
        marker = DATA_MARKER
        self.player_bytes = sum(a["bytes"] for a in self.view["assets"])
        self.core_bytes = report.get("player", {}).get("coreBytes")
        self.delivery_bytes = report.get("player", {}).get("deliveryBytes")
        # Only data crosses the cache boundary. Serve the installed template and scripts.
        self.top, body = page_template(self.view).split(marker, 1)
        self.bottom = body.split("</script>", 1)[1]
        self.top = self.top.replace("default-src 'none';", "default-src 'none'; connect-src 'self';")
        if scene:
            paths = self.view["scenes"] + self.view.get("addressableScenes", [])
            matches = [path for path in paths if scene in (path, Path(path).stem)]
            if len(matches) != 1:
                raise ValueError("Select a unique scene name or the full Unity scene path.")
            self.view["initialScene"] = matches[0]
        self.files = {r["path"]: (r.get("guid"), r.get("sha256")) for r in report["rows"]}
        self.lock = Lock()
        self.assets = {a["path"]: a for a in self.view["assets"]}
        self.root = root
        self.states = {}
        # A saved UI owner need not be present as a separate Player entry.
        self.ui_sources = {}
        for group in self.view.get("uiSharing", {}).get("groups", []):
            for use in group["uses"]:
                name = use["file"]
                if (name not in self.assets and name not in self.ui_sources and name.startswith("Assets/")
                        and ".." not in Path(name).parts and (root / name).resolve() == root / name):
                    self.ui_sources[name] = self.ui_stamp(name)
        # Unpacked atlas descriptors can supply crop coordinates for packed images.
        self.visual_sources = {}
        if self.view.get("visualReview"):
            for name in self.files:
                if (name.startswith("Assets/") and ".." not in Path(name).parts and (root / name).resolve() == root / name
                        and name.lower().endswith((".atlas.txt", ".atlas", ".atlas-source.txt"))):
                    for path in (name, name + ".meta"):
                        if name not in self.assets and (root / path).resolve() == root / path:
                            self.visual_sources[path] = self.ui_stamp(path)
        # New scripts, bundles and metadata can invalidate a previously empty reverse graph.
        self.graph_snapshot = report.get("sourceInputsFingerprint") if (self.view.get("layoutProbe") or self.view.get("playSamples")) else None
        self.build_changed = False
        self.page = None
        self.refresh()

    def ui_stamp(self, name):
        try:
            stat = (self.root / name).stat()
            return stat.st_mtime_ns, stat.st_ctime_ns, stat.st_size
        except OSError:
            return None

    def refresh(self, *, check_graph=True):
        """Update known Assets entries. Scene membership always comes from the native scan."""
        dirty = self.page is None
        if check_graph and self.graph_snapshot and self.page is not None:
            try:
                current = source_fingerprint(self.root, direct=True)
            except (ValueError, OSError):
                current = None
            if current != self.graph_snapshot:
                self.graph_snapshot = None
                self.view.pop("layoutProbe", None)
                self.view.pop("playSamples", None)
                self.view.pop("visualReview", None)
                self.view.pop("uiSharing", None)
                self.build_changed = dirty = True
        if self.ui_sources and any(self.ui_stamp(name) != stamp for name, stamp in self.ui_sources.items()):
            self.ui_sources.clear()
            self.view.pop("uiSharing", None)
            self.view.pop("visualReview", None)
            dirty = True
        if self.visual_sources and any(self.ui_stamp(name) != stamp for name, stamp in self.visual_sources.items()):
            self.visual_sources.clear()
            self.view.pop("visualReview", None)
            dirty = True
        for entry in self.view["assets"]:
            name = entry["path"]
            if not name.startswith("Assets/"):
                continue  # Package entries belong to Unity's resolved Player snapshot.
            if name not in self.files or ".." in Path(name).parts:
                raise ValueError("Unknown asset path in saved review.")
            source = self.root / name
            meta = source.with_name(source.name + ".meta")
            try:
                info, side = source.stat(), meta.stat()
                stamp = (info.st_mtime_ns, info.st_ctime_ns, info.st_size, side.st_mtime_ns, side.st_ctime_ns)
                if self.states.get(name) == stamp:
                    continue
                guid, expected = self.files[name]
                if (not source.is_file() or not meta.is_file()
                        or source.resolve() != source or meta.resolve() != meta):
                    raise FileNotFoundError(name)
                match = re.search(r"^guid: ([a-f0-9]{32})$", meta.read_text(encoding="utf-8-sig"), re.MULTILINE)
                if not match or (guid and match[1] != guid):
                    raise FileNotFoundError(name)
                # The quick image audit can omit GUIDs for other file types. Pin their first live identity.
                if not guid:
                    self.files[name] = (match[1], expected)
                item = dict(entry, bytes=info.st_size)
                changed = name in self.states or info.st_size != entry["bytes"]
                if not changed and expected and "preview" in entry:
                    with source.open("rb") as stream:
                        changed = sha256(stream.read()).hexdigest() != expected
                native = bool(self.view.get("platformReview"))
                if changed or (native and "preview" in entry and "fullImage" not in entry):
                    self.build_changed |= changed
                    item.pop("preview", None)
                    item.pop("fullImage", None)
                    item.pop("dimensions", None)
                    item.update(thumbnail(source, info.st_size, compact=True, native=native) or {})
                self.assets[name] = item
                self.states[name] = stamp
                dirty = True
            except (OSError, UnicodeError):
                self.build_changed = True
                self.states[name] = None
                dirty |= self.assets.pop(name, None) is not None
        if dirty:
            self.revision = secrets.token_hex(12)
            current = dict(self.view, assets=[self.assets[a["path"]] for a in self.view["assets"]
                                              if a["path"] in self.assets])
            if self.build_changed:
                current.pop("webgl", None)
                current.pop("uiSharing", None)
                current.pop("visualReview", None)
                if current.get("packageOnly") and current.get("target") == "WebGL":
                    current["assets"] = []
                current["buildChanged"] = True
            data = json_script(current)
            script = WATCH.replace("__REV__", self.revision).replace("__POLL__", str(self.poll_ms))
            self.page = (self.top + '<script type="application/json" id="data">' + data + "</script>"
                         + self.bottom.replace("</body>", script + "</body>")).encode()
