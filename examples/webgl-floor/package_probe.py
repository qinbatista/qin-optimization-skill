"""Measure Unity WebGL entities independently of outer ZIP framing."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import zipfile

from serve import read_archive, server

SOURCE = Path(__file__).resolve().parent
HOST = Path.home() / ".agents/skills/qin-unity-skills"
OWNER = HOST / "Cache/remote-qin-optimization-skill/unity-performance-skill"
LOCAL = SOURCE.parent.parent / "unity-performance-skill"
helper = Path(os.environ.get("QIN_PERFORMANCE", LOCAL if LOCAL.is_dir() else OWNER))
sys.path.insert(0, str(helper / "scripts"))
import web_player as player
from web_content import unity_sections


def digest(payload):
    return hashlib.sha256(payload).hexdigest()


def write(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n")


def shell(names):
    config = dict(dataUrl=names["data"], frameworkUrl=names["framework"], codeUrl=names["wasm"],
                  companyName="Qin", productName="SlotFloor", productVersion="1")
    return ('<!doctype html><meta charset=utf-8><title>Slot floor</title><link rel=icon href="data:,">'
            '<style>body{margin:0;background:#121f36}canvas{width:100vw;height:100vh;display:block}</style>'
            '<canvas id=unity-canvas width=1280 height=720></canvas><script src="' + names["loader"] +
            '"></script><script>createUnityInstance(document.querySelector("canvas"),' +
            json.dumps(config, separators=(",", ":")) +
            ').then(()=>window.probe="ready",e=>{window.probe="failed";console.error(e)})</script>').encode()


def package(root, key):
    files, names, payload = {}, {}, {}
    for role in ("wasm", "data", "framework.js", "loader.js"):
        loader = role == "loader.js"
        path = root / "Web/Build" / ("Web." + role + ("" if loader else ".gz"))
        initial = path.read_bytes()
        raw = initial if loader else gzip.decompress(initial)
        gz = gzip.compress(raw, compresslevel=9, mtime=0) if loader else initial
        short = role.split(".")[0]
        if role == "data":
            native, metadata = unity_sections(raw)
            write(root / "parts.json", {"data.unity3d": len(native), "global-metadata.dat": len(metadata)})
        if loader:
            br = player.brotli(raw)
            suffix, encoded = (role + ".br", br) if len(br) < len(gz) else (role + ".gz", gz)
        else:
            suffix, encoded = player.choose_transport(role + ".gz", raw, gz)
        decoded = player.brotli(encoded, decode=True) if suffix.endswith(".br") else gzip.decompress(encoded)
        if decoded != raw:
            raise ValueError("Transport round trip failed for " + role)
        name = "Build/Web." + suffix
        payload[name] = encoded
        names[short] = name
        files[short] = dict(raw=len(raw), gzip=len(gz), delivery=len(encoded), path=name,
                            sha256=digest(raw), wireSha256=digest(encoded))
    payload["index.html"] = shell(names)
    archive = root / (key + ".zip")
    with zipfile.ZipFile(archive, "w") as output:
        for name, data in sorted(payload.items()):
            entry = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            method = zipfile.ZIP_DEFLATED if name.endswith(".html") else zipfile.ZIP_STORED
            output.writestr(entry, data, compress_type=method)
    core = ("data", "framework", "wasm")
    report = dict(key=key, files=files, html=len(payload["index.html"]),
                  core=sum(files[r]["delivery"] for r in core),
                  gzipCore=sum(files[r]["gzip"] for r in core),
                  cold=sum(map(len, payload.values())), zip=archive.stat().st_size,
                  sha256=digest(archive.read_bytes()))
    write(root / "measures.json", report)
    print(key, report["cold"], report["zip"], flush=True)


def verify(root, key, variant):
    metrics = json.loads((root / "measures.json").read_text())
    archive = root / (key + ".zip")
    if digest(archive.read_bytes()) != metrics["sha256"]:
        raise ValueError("The archive has changed")
    files = read_archive(archive)
    with server(files) as site:
        thread = threading.Thread(target=site.serve_forever, daemon=True)
        thread.start()
        try:
            subprocess.run([str(player.node_runtime()), str(SOURCE / "verify.cjs"),
                            f"http://127.0.0.1:{site.server_port}/", str(root / "view"), variant], check=True)
        finally:
            site.shutdown()
            thread.join()
    visits = site.visits
    expected = sorted((path, len(data)) for path, (data, _, _) in files.items())
    if sorted(visits) != expected or sum(n for _, n in visits) != metrics["cold"]:
        raise ValueError("Expected each of the five measured responses exactly once")
    report = json.loads((root / "view.json").read_text())
    report.update(bytes=metrics["cold"], visits=visits)
    write(root / "view.json", report)
