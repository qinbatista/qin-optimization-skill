"""Run one local player at a time in the offscreen WebKit test host."""
import argparse
import base64
from contextlib import contextmanager
import gzip
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import os
from pathlib import Path
import statistics
import subprocess
import threading
from urllib.parse import unquote, urlsplit

HERE = Path(__file__).resolve().parent


def artifact(player):
    files = sorted((player / "Build").glob("*"))
    # Count optional release metadata as part of the actual shipped directory.
    payload = [p for p in files if p.name != "version.json"]
    endings = (".loader.js", ".data.gz", ".framework.js.gz", ".wasm.gz")
    if (len(payload) != len(endings) or any(sum(p.name.endswith(ext) for p in payload) != 1 for ext in endings)
            or any(p.is_symlink() or not p.is_file() for p in files)):
        raise ValueError("Expected a complete gzip WebGL Build with one loader")
    digest = hashlib.sha256()
    download = unpacked = 0
    for path in files:
        data = path.read_bytes()
        digest.update(data)
        download += len(data)
        unpacked += len(gzip.decompress(data)) if path.suffix == ".gz" else len(data)
    return dict(download=download, unpacked=unpacked, sha256=digest.hexdigest())


@contextmanager
def serve(player, html):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            name = unquote(urlsplit(self.path).path)
            if name in ("/", "/probe.js"):
                data = html if name == "/" else (HERE / "probe.js").read_bytes()
                mime = "text/html" if name == "/" else "application/javascript"
            else:
                path = (player / name.lstrip("/")).resolve()
                if not path.is_relative_to(player) or not path.is_file():
                    self.send_error(404)
                    return
                data = path.read_bytes()
                mime = mimetypes.guess_type(name.removesuffix(".gz"))[0] or "application/octet-stream"
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Content-Security-Policy", "default-src 'self' 'unsafe-inline' 'unsafe-eval' blob: data:")
            self.send_header("Cache-Control", "no-store")
            if name.endswith(".gz"):
                self.send_header("Content-Encoding", "gzip")
            self.end_headers()
            self.wfile.write(data)

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}/"
        finally:
            server.shutdown()
            thread.join()


def run(host, player, html, output, size=(1280, 720)):
    output.mkdir(parents=True, exist_ok=False)
    record = dict(artifact(player), load=os.getloadavg(), cpu=os.cpu_count())
    with serve(player, html) as url:
        result = subprocess.run([host, url, "100", *map(str, size)], capture_output=True, timeout=110, check=True)
        sample = json.loads(result.stdout)
    if sample.get("failure") or sample.get("errors"):
        raise ValueError((sample.get("failure"), sample.get("errors")))
    for row in sample["results"]:
        if (row["width"], row["height"]) != size or not row["draws"] or row["unknown"]:
            raise ValueError(row)
        key = row["key"]
        if not key.isidentifier():
            raise ValueError(key)
        (output / (key + ".png")).write_bytes(base64.b64decode(sample["images"][key], validate=True))
    record["results"] = sample["results"]
    (output / "sample.json").write_text(json.dumps(record, indent=2) + "\n")
    return record


def replay(host, players, output, rounds):
    if rounds < 3:
        raise ValueError("Use at least three rotating rounds")
    for i in range(rounds):
        for j in range(len(players)):
            k = (i + j) % len(players)
            print("Round", i, "version", k, "load", os.getloadavg(), flush=True)
            run(host, players[k].resolve(), (HERE / "board.html").read_bytes(), output / f"{i}-{k}")
    for k in range(len(players)):
        samples = [json.loads((output / f"{i}-{k}/sample.json").read_text()) for i in range(rounds)]
        if len({s["sha256"] for s in samples}) != 1:
            raise ValueError("Player changed between rounds")
        fps = [s["results"][0]["fps"] for s in samples]
        print(k, "FPS", fps, "median", statistics.median(fps))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("host", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("players", type=Path, nargs=3)
    parser.add_argument("--rounds", type=int, default=3)
    args = parser.parse_args()
    replay(args.host.resolve(), args.players, args.output, args.rounds)
