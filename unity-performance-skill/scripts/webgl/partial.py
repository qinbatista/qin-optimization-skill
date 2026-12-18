"""Force an actual short HTTP response without altering WebGL files or browser routes."""
from functools import partial
from http.server import ThreadingHTTPServer
import json
from threading import Thread
import time


def check_partial(build, manifest, output, sha256, player, run, roles):
    if manifest["server"] != "Mockup":
        raise ValueError("Test only isolated Mockup packages")
    output.mkdir()
    for stem in roles:
        target = "/" + manifest["versions"][0]["urls"][stem + ".gz"]
        cuts = []

        class HalfResponse(player):
            def copyfile(self, source, stream):
                if self.path != target or cuts:
                    return super().copyfile(source, stream)
                length = source.seek(0, 2)
                source.seek(0)
                cuts.append(dict(expected=length, written=length // 2))
                stream.write(source.read(length // 2))
                stream.flush()
                time.sleep(.22)
                self.close_connection = True

        handler = partial(HalfResponse, directory=str(build / "Site"))
        with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                url = f"http://127.0.0.1:{server.server_port}/"
                run(url, stem)
                path = output / (stem + ".json")
                sample = json.loads(path.read_text(encoding="utf-8"))
                path.write_text(json.dumps(dict(sample, cuts=cuts, sha256=sha256), indent=2)+"\n", encoding="utf-8")
                if len(cuts) != 1 or not sample["ok"]:
                    raise ValueError(stem + " partial response did not recover")
            finally:
                server.shutdown()
                thread.join(timeout=5)
