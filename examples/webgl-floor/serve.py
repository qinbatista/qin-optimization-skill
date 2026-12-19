"""Serve one of the five-file probes on loopback, with its native content encoding."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
import zipfile

MIME = {"index.html": "text/html; charset=utf-8", "Build/Web.wasm": "application/wasm",
        "Build/Web.data": "application/octet-stream", "Build/Web.loader.js": "application/javascript",
        "Build/Web.framework.js": "application/javascript"}
ENCODING = {".br": "br", ".gz": "gzip"}


def read_archive(path):
    files = {}
    seen = set()
    with zipfile.ZipFile(path) as archive:
        for info in archive.infolist():
            name = info.filename
            suffix = Path(name).suffix
            code = ENCODING.get(suffix)
            role = name.removesuffix(suffix) if code else name
            if role not in MIME or role in seen or bool(code) == (role == "index.html"):
                raise ValueError(f"Unexpected or duplicate file {name}")
            if not 0 < info.file_size <= 32 * 1024 * 1024:
                raise ValueError(f"Unexpected size {name}")
            seen.add(role)
            files["/" + name] = (archive.read(info), MIME[role], code)
    if seen != set(MIME):
        raise ValueError("Missing probe files")
    return files


def server(files, port=0):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            path = urlsplit(self.path).path
            if path == "/":
                path = "/index.html"
            if path not in files:
                self.send_error(404)
                return
            data, mime, encoding = files[path]
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(data)))
            if encoding:
                self.send_header("Content-Encoding", encoding)
            self.end_headers()
            self.wfile.write(data)
            self.server.visits.append((path, len(data)))

    http = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    http.visits = []
    return http


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--port", type=int, default=0)
    args = parser.parse_args()
    with server(read_archive(args.archive), args.port) as site:
        print(f"http://127.0.0.1:{site.server_port}/", flush=True)
        try:
            site.serve_forever()
        except KeyboardInterrupt:
            pass
