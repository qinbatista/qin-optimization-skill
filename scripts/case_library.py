"""Fetch one pinned public demo and preview it without starting a Unity project."""
import argparse
import hashlib
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "unity-code-skill/scripts"))
from hidden_process import hidden_process_options


def relative(path):
    if (not path or "\\" in path or ":" in path or path.startswith("/") or
            any(part.lower() in {"", ".", "..", ".git"} for part in path.split("/"))):
        raise ValueError(f"Expected a repository-relative path: {path!r}")
    return PurePosixPath(path)


def catalog():
    registry = json.loads((ROOT / "references/projects.json").read_text(encoding="utf-8"))
    routes = {}
    for case in registry["demos"]:
        owner = registry["owners"][case["owner"]]
        if not re.fullmatch(r"[\w.-]+/[\w.-]+", owner["repo"]) or not re.fullmatch(r"[a-f0-9]{40}", owner["ref"]):
            raise ValueError("Each demo requires a public GitHub owner, repository and full commit.")
        relative(case["folder"])
        if any(c in case["folder"] for c in "*?[]"):
            raise ValueError("Use a literal demo directory")
        if case.get("renderer") == "examples/car-lighting/index.html":
            data = (ROOT / "site/lighting/data.js").read_text(encoding="utf-8")
            if not data.startswith(f'const recordingRevision = "{owner["ref"]}";'):
                raise ValueError("Use the same car revision for measurements and recordings")
        relative(case["entry"])
        if case["id"] not in case["views"]:
            raise ValueError("Missing default view")
        if not set(case["links"]).issubset(case["views"].values()):
            raise ValueError("Unknown demo shortcut")
        for name, suffix in case["views"].items():
            if name in routes or not re.fullmatch(r"[a-z0-9-]+", name) or not re.fullmatch(r"([?#][\w=-]+)?", suffix):
                raise ValueError(f"Invalid or duplicated view {name}")
            routes[name] = (case, owner, suffix)
    return routes


def snapshot(folder):
    paths = {}
    checksum = hashlib.sha256()
    for item in sorted(folder.rglob("*"), key=lambda p: p.relative_to(folder).as_posix()):
        if item.is_symlink() or item.resolve() != item or not (item.is_file() or item.is_dir()):
            raise ValueError(f"Linked or special file: {item}")
        if item.is_dir():
            continue
        name = item.relative_to(folder).as_posix()
        checksum.update(name.encode("utf-8") + b"\0")
        with item.open("rb") as stream:
            checksum.update(hashlib.file_digest(stream, "sha256").digest())
        paths["/" + name] = item
    return checksum.hexdigest(), paths


def verify(folder, case):
    checksum, files = snapshot(folder)
    if "/" + case["entry"] not in files or checksum != case["sha256"]:
        raise ValueError(f"Unexpected demo files at {folder}. Preserve them and use a fresh workspace.")
    return files


def download(target, case, owner):
    """Request only one directory. Never run setup scripts or reuse a user's clone."""
    repo = "https://github.com/" + owner["repo"] + ".git"
    revision, folder = owner["ref"], case["folder"]
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_LFS_SKIP_SMUDGE": "1"}
    for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY"):
        env.pop(key, None)
    with tempfile.TemporaryDirectory(dir=target.parent, prefix=".fetch-") as tmp:
        def git(*args):
            result = subprocess.run(["git", "-c", "core.autocrlf=false", "-c", "core.hooksPath=.git/disabled",
                                     "--literal-pathspecs", *args], cwd=tmp, env=env, check=True,
                                    timeout=240, stdout=subprocess.PIPE, **hidden_process_options())
            return result.stdout

        git("init", "--quiet", "--template=")
        git("remote", "add", "origin", repo)
        git("fetch", "--quiet", "--depth=1", "--no-tags", "--filter=blob:none", "origin", revision)
        if git("rev-parse", "FETCH_HEAD^{commit}").decode().strip() != revision:
            raise ValueError("Unexpected Git commit")
        members = git("ls-tree", "-rz", revision, "--", folder).split(b"\0")[:-1]
        if not members or any(not row.startswith((b"100644 blob ", b"100755 blob ")) for row in members):
            raise ValueError("Expected a directory of regular files")
        # A full sparse checkout batches the missing blobs into one transfer.
        # A pathspec checkout can make a separate round trip per movie or frame.
        git("sparse-checkout", "set", "--no-cone", "/" + folder + "/")
        git("checkout", "--detach", "--quiet", revision)
        staged = Path(tmp).resolve() / folder
        verify(staged, case)
        if target.exists() or target.is_symlink():
            raise FileExistsError(target)
        staged.rename(target)


def resolve(workspace, case, owner):
    root = workspace.resolve(strict=True)
    if not root.is_dir() or root == ROOT or ROOT in root.parents:
        raise ValueError("Run from a separate task workspace outside the Skill")
    target = root / (case["id"] + "-" + owner["ref"][:12])
    if target.is_symlink() or target.resolve() != target:
        raise ValueError("Refusing a linked destination")
    if not target.exists():
        download(target, case, owner)
    return target, verify(target, case)


def preview(target, files, case):
    """Use the Skill's teaching UI over an unmodified upstream recording directory."""
    if "renderer" not in case:
        return target / case["entry"], files
    template = ROOT / relative(case["renderer"])
    document = template.read_text(encoding="utf-8")
    site = "https://qinbatista.github.io/qin-optimization-skill/"
    scripts = []

    def embed(match):
        path = (template.parent / match.group(1)).resolve()
        if ROOT / "site" not in path.parents:
            raise ValueError("Expected a local viewer dependency")
        content = path.read_text(encoding="utf-8")
        if path.suffix == ".css":
            return "<style>" + content + "</style>"
        if path.name == "shell.js":
            content = content.replace("document.currentScript.src", json.dumps(site + "site/shell.js"))
        scripts.append("<script>" + content + "</script>")
        return ""

    document = re.sub(r'<link rel="icon" [^>]+>', '', document)
    document = re.sub(r'<(?:link rel="stylesheet" href|script defer src)="([^"]+)">(?:</script>)?', embed, document)
    document = document.replace('<html ', '<html data-media="' + escape(target.name) + '/media/" ', 1)
    document = document.replace('href="../../references/', 'href="' + site + 'references/')
    payload = document.replace("</body>", "\n".join(scripts) + "\n</body>").encode()
    entry = target.with_name(target.name + "-" + hashlib.sha256(payload).hexdigest()[:12] + ".html")
    if entry.is_symlink() or (entry.exists() and entry.read_bytes() != payload):
        raise ValueError("Local viewer changed. Use a fresh workspace.")
    if not entry.exists():
        with entry.open("xb") as output:
            output.write(payload)
    media = {"/" + target.name + name: file for name, file in files.items() if name.startswith("/media/")}
    media["/" + entry.name] = entry
    return entry, media


class DemoHandler(BaseHTTPRequestHandler):
    def do_HEAD(self):
        self.respond(False)

    def do_GET(self):
        self.respond(True)

    def respond(self, body):
        path = unquote(urlsplit(self.path).path)
        item = self.server.files.get(path)
        if (self.headers.get("Host") != self.server.authority or not item or
                item.resolve() != item or not item.is_file()):
            self.send_error(404)
            return
        with item.open("rb") as stream:
            self.send_response(200)
            self.send_header("Content-Type", mimetypes.guess_type(item.name)[0] or "application/octet-stream")
            self.send_header("Content-Length", str(os.fstat(stream.fileno()).st_size))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            if body:
                try:
                    shutil.copyfileobj(stream, self.wfile)
                except (BrokenPipeError, ConnectionResetError):
                    pass

    def log_message(self, *args):
        pass


def serve(files, entry, suffix):
    with ThreadingHTTPServer(("127.0.0.1", 0), DemoHandler) as server:
        server.files = files
        server.authority = f"127.0.0.1:{server.server_port}"
        print("http://" + server.authority + "/" + entry + suffix, flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


def main():
    routes = catalog()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("list", "info", "fetch", "serve"))
    parser.add_argument("view", nargs="?", choices=sorted(routes))
    parser.add_argument("--run", type=Path, help="Existing disposable workspace outside the Skill")
    args = parser.parse_args()
    if args.action == "list":
        for name, (case, owner, suffix) in routes.items():
            print(name, owner["repo"], case["folder"] + "/" + case["entry"], case["site"] + suffix, sep="\t")
        return
    if not args.view:
        parser.error("Select a view from list")
    case, owner, suffix = routes[args.view]
    if args.action == "info":
        print(json.dumps({"repository": owner, "demo": case, "view": args.view, "suffix": suffix}, indent=2))
        return
    if not args.run:
        parser.error("Pass --run with an existing disposable workspace")
    try:
        target, files = resolve(args.run, case, owner)
        entry, files = preview(target, files, case)
        if args.action == "fetch":
            print(entry.as_uri() + suffix)
        else:
            serve(files, next(name[1:] for name, file in files.items() if file == entry), suffix)
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
