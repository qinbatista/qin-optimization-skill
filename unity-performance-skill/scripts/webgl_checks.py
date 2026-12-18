"""Release inventory and network/CPU replay policy for Qin's WebGL host."""
import argparse
import gzip
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import runpy
import zipfile

HERE = Path(__file__).resolve().parent
HOST = HERE / "webgl"


def read(path):
    return Path(path).read_text(encoding="utf-8")


PROFILE = json.loads(read(HOST / "profiles.json"))
MATRIX = tuple(name for row in PROFILE["matrix"] for name in row)
SUITES = {
    "archive": [("stress", [*MATRIX, "archive"], 460)],
    "matrix": [("stress", list(MATRIX), 390)],
    "quick": [("stress", ["normal", "cpu", "severe"], 160), ("download", ["transient", "wasm"], 110)],
    "cuts": [("partial", PROFILE["partial"], 160)],
    "rounds": [("rounds", [], 350)],
}
SUITES["full"] = [
    ("stress", list(PROFILE["stress"]), 900), ("download", PROFILE["download"], 200),
    ("link_changes", PROFILE["links"], 190), ("taps", [], 160), *SUITES["cuts"], *SUITES["rounds"],
]


def require(valid, message):
    if not valid:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def external_content(z, prefix, manifest, tier):
    effects = manifest.get("effects")
    ambient = 0
    resources = [name for name in z.namelist() if name.startswith(prefix+"fx-")]
    if effects:
        url = "fx-" + effects["sha256"][:18] + ".json"
        require(resources == [prefix + url] and effects["url"] == url, "Unexpected ambient file")
        raw = z.read(prefix + url)
        require(digest(raw) == effects["sha256"] and 0 < len(raw) == effects["bytes"] <= 32768,
                "Ambient content mismatch")
        ambient = len(raw)
    else:
        require(not resources, "Unlisted ambient effect")
    local = runpy.run_path(str(HERE / "local_bundles.py"))["archive_size"](z, prefix, tier)
    entries = (tier.get("addressables") or {}).get("files", [])
    items = sorted(item["sha"] for item in entries if item["path"].endswith(".bundle"))
    return dict(ambientBytes=ambient, addressableBytes=local, eventBundles=items,
                effectsSha256=effects["sha256"] if effects else None)


class DecodedPayloadError(ValueError):
    """The compressed artifact does not reconstruct the original input."""


def read_files(archive, prefix, tier):
    """Verify both wire and decoded payloads, independent of the game's shaders or art."""
    rows, urls, roles = tier["files"], tier["urls"], PROFILE["roles"]
    require(sorted(f["role"] for f in rows) == sorted(roles) and set(urls) == set(roles),
            "Missing or duplicate player role")
    actual = [n[len(prefix):] for n in archive.namelist() if n.startswith(prefix+"Build/") and not n.endswith("/")]
    require(sorted(actual) == sorted(urls.values()) and len(set(actual)) == len(roles),
            "Undeclared, missing or repeated build file")
    brotli = runpy.run_path(str(HERE / "web_player.py"))["brotli"]
    files = {}
    for row in rows:
        role = row["role"]
        url = urls[role]
        body = archive.read(prefix + url)
        require(len(body) == row["final"] and digest(body) == row["sha"], "Content mismatch: "+role)
        enc = row["encoding"]
        if role == "loader.js":
            require(enc == "identity" and url.endswith(".loader.js"), "Unexpected loader format")
            raw = body
        else:
            suffix = "br" if enc == "br" else "gz"
            require(enc in ("br", "gzip") and url.endswith("." + role[:-2] + suffix),
                    "Encoding does not match "+role)
            baseline = row["gzipBytes"]
            require(len(body) < baseline if enc == "br" else len(body) == baseline, "Wrong gzip comparison")
            raw = brotli(body, decode=True) if enc == "br" else gzip.decompress(body)
        if len(raw) != row["decodedBytes"] or digest(raw) != row["decodedSha"]:
            raise DecodedPayloadError("Decoded payload mismatch: " + url)
        if role == "data.gz":
            data = raw
        if role == "wasm.gz":
            require(raw.startswith(b"\0asm"), "Invalid Wasm header")
        files[role] = {key: row[key] for key in ("final", "encoding", "gzipBytes", "decodedBytes")}
    core = sum(files[k]["final"] for k in roles if k != "loader.js")
    require(core == tier["core"] and files["loader.js"]["final"] == tier["loader"], "Wrong player totals")
    return data, files


def _package(archive, expected=None):
    """Inspect the exact single-tier ZIP before starting a replay or promoting the candidate."""
    archive = Path(archive)
    require(archive.is_file() and not archive.is_symlink(), "Expected an ordinary ZIP file")
    with archive.open("rb") as stream:
        sha = hashlib.file_digest(stream, "sha256").hexdigest()
    require(not expected or expected == sha, "ZIP differs from the selected release")
    with zipfile.ZipFile(archive) as z:
        names = z.namelist()
        require(len(names) == len(set(names)) and z.testzip() is None, "Duplicate or damaged ZIP member")
        require(all(not PurePosixPath(n).is_absolute() and '..' not in PurePosixPath(n).parts
                    and '\\' not in n and ':' not in n for n in names), "Invalid ZIP path")
        releases = [n for n in names if n.endswith('/release.json') or n == 'release.json']
        require(len(releases) == 1, "Expected one WebGL manifest")
        manifest = json.loads(z.read(releases[0]))
        prefix = releases[0][:-len("release.json")] + "Site/"
        require(len(manifest["versions"]) == 1, "Expected one quality tier")
        tier, = manifest["versions"]
        require(tier["id"] == manifest["defaultTier"], "Wrong tier identity")
        external = external_content(z, prefix, manifest, tier)
        ambient, local = external["ambientBytes"], external["addressableBytes"]
        costs = dict(sha256=sha, zipBytes=archive.stat().st_size, ambientBytes=ambient, localGroupBytes=local)
        return manifest, prefix, costs


def delivery(archive, lighting, server, *, expected=None, tier="lite"):
    """Read ZIP and deferred byte totals, including older receivers with minimal manifests."""
    manifest, prefix, costs = _package(archive, expected)
    require(prefix == Path(archive).stem+"/Site/" and manifest["defaultTier"] == tier and
            manifest.get("lighting", lighting) == lighting and manifest.get("server", "Mockup") == server,
            "Archive identity, lighting, service or tier differs")
    return costs


def inventory(archive, expected=None):
    """Audit an actual release before starting browser measurements."""
    manifest, prefix, costs = _package(archive, expected)
    with zipfile.ZipFile(archive) as z:
        require(manifest["profile"] == PROFILE["target"] and len(manifest["versions"]) == 1,
                "Expected the WebGL release profile and a single tier")
        tier, = manifest["versions"]
        require(tier["id"] == manifest["defaultTier"] and tier["id"] in PROFILE["tiers"],
                "Wrong Data Saver tier")
        require(manifest["playerEvidence"]["sizeFlags"] is True, "Missing compiled size flags")
        page = z.read(prefix+"index.html")
        _, verified = read_files(z, prefix, tier)
        files = {role: dict(bytes=f["final"], encoding=f["encoding"], file=tier["urls"][role],
                            decodedBytes=f["decodedBytes"], gzipBytes=f["gzipBytes"])
                 for role, f in verified.items()}
        initial = len(page) + sum(item["bytes"] for item in files.values())
        require(initial == tier["cold"], "Page and runtime byte count differs from manifest")
        return dict(platform=PROFILE["platform"], unity=manifest["unity"], profile=manifest["profile"],
                    tier=tier["id"], server=manifest["server"], lighting=manifest["lighting"],
                    indexSha256=digest(page), htmlBytes=len(page), runtime=files, initialBytes=initial,
                    ambientFile=(manifest.get("effects") or {}).get("url"),
                    coreBytes=initial - len(page) - files["loader.js"]["bytes"], **costs)


def verify_effects(sample):
    profile = sample["profile"]
    require(sample["ok"] and sample["idle"]["frames"] and sample.get("spin", {}).get("frames"),
            "Missing real draw samples or failed first action")
    if profile.get("reopen"):
        require(sample["warm"]["binaryTransfer"] <= PROFILE["warmBodyLimit"], "Warm player re-downloaded")
    if profile.get("cores") == 2 or profile.get("saveData") or sample["cold"].get("hint") == "network":
        require(not sample["fxRequests"] and sample["idle"]["mode"] == "particle",
                "Constrained session requested optional effects")
    if profile.get("delay", 0) >= 80 and sample["cold"]["mode"] == "vfx":
        require(sample["idle"]["mode"] == "particle" and sample["idle"]["reason"] == "frame-budget",
                "No frame-budget fallback after sustained stalls")
    if profile.get("disconnect") or sample["idle"]["mode"] == "particle":
        require(not sample.get("localRequests"), "Deferred group requested on the resident route")


def partial(build, manifest, output, sha256, player, run):
    runner = runpy.run_path(str(HOST / "partial.py"))["check_partial"]
    runner(build, manifest, output, sha256, player, run, PROFILE["partial"])


def revisit(package, cold, warm):
    """Account for effects independently when cached binaries change the startup decision."""
    if not warm:
        return None
    require(warm["visibleMs"] > 0 and warm["files"] and warm["cores"] == cold["cores"],
            "Missing re-entry data or changed CPU hint")
    files = warm["files"]
    binary = sum(f["transfer"] for f in files if f["file"].endswith((".gz", ".br")))
    require(binary >= 0 and warm.get("binaryTransfer", binary) == binary, "Invalid cache transfer total")
    optional = [f for f in files if f["file"].startswith("fx-")]
    require(len(optional) <= 1 and all(f["file"] == package["ambientFile"]
            and f["bytes"] == package["ambientBytes"] and f["transfer"] >= 0 for f in optional),
            "Unlisted, repeated or changed ambient content on re-entry")
    if warm["cores"] <= 2 or warm["hint"] in ("network", "save-data", "device"):
        require(not optional and warm["mode"] == "particle", "Constrained revisit loaded effects")
    return dict(effects=warm["mode"], reason=warm["reason"], hint=warm["hint"],
                observedLink=warm.get("actualLink"), binaryTransfer=binary,
                ambientTransfer=sum(f["transfer"] for f in optional),
                ambientBody=sum(f["bytes"] for f in optional if f["transfer"] > 0))


def summarize(package, folder, cases):
    """Reconcile each actual browser result with its named profile and tested archive."""
    folder = Path(folder)
    require({f.stem for f in folder.glob("*.json")} == set(cases), "Missing or extra stress result")
    rows, identities = {}, set()
    for name in cases:
        s = json.loads(read(folder / (name + ".json")))
        require(s["sha256"] == package["sha256"] and s["name"] == name and s["mode"] == package["lighting"]
                and s["profile"] == PROFILE["stress"][name], "Wrong package or conditions for " + name)
        verify_effects(s)
        cold, warm, idle, action = s["cold"], s.get("warm", {}), s["idle"], s["spin"]
        require(s["beforeAction"] == 0 and not s["errors"] and s["transfer"]["bundleRequests"] <= 1,
                "Early or repeated optional content, or player errors")
        require(0 < cold["readyMs"] <= cold["visibleMs"] and 0 <= s["acceptMs"] <= s["settleMs"],
                "Invalid first frame or input timings")
        require(all(isinstance(a.get(k), (int, float)) and math.isfinite(a[k]) and a[k] > 0
                    for a in (idle, action) for k in ("fps", "p95")), "Missing FPS or frame intervals")
        require(s["transfer"]["ambient"] <= package["ambientBytes"]
                and s["transfer"]["local"] <= package["localGroupBytes"],
                "Unaccounted optional payload")
        returned = revisit(package, cold, warm)
        if name in MATRIX:
            identities.add((s["browser"], s["viewport"]["width"], s["viewport"]["height"], cold["cores"]))
            require(returned is not None, "Missing matrix revisit")
            for item in package["runtime"].values():
                found = [f for f in cold["files"] if f["file"] == Path(item["file"]).name]
                require(len(found) == 1 and found[0]["bytes"] == item["bytes"], "Cold request mismatch")
        rows[name] = dict(networkMbps=s["profile"].get("mbps"), latencyMs=s["profile"].get("rtt"),
                          cpuSlowdown=s["profile"].get("cpu", 1), cores=cold["cores"],
                          readyMs=cold["readyMs"], visibleMs=cold["visibleMs"], revisitMs=warm.get("visibleMs"),
                          warmTransfer=returned["binaryTransfer"] if returned else None, revisit=returned,
                          coldHint=cold.get("hint"), observedLink=cold.get("actualLink"),
                          acceptMs=s["acceptMs"], settledMs=s["settleMs"],
                          idleFps=idle["fps"], idleP95Ms=idle["p95"], actionFps=action["fps"],
                          actionP95Ms=action["p95"], stalls=action["stalls"], effects=idle["mode"],
                          reason=idle["reason"], firstUse=s["transfer"])
    require(len(identities) <= 1, "Browser, viewport or reported cores changed across the matrix")
    return dict(package=package, matrix=PROFILE["matrix"] if set(MATRIX).issubset(rows) else [],
                environment=sorted(identities), cases=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, nargs="?")
    parser.add_argument("--suite", choices=SUITES, default="matrix")
    parser.add_argument("--stress", type=Path, help="Browser results from the receiver's stress folder")
    parser.add_argument("--sha256", help="Expected release SHA-256")
    args = parser.parse_args()
    if not args.archive:
        if args.stress or args.sha256:
            parser.error("Supply the selected ZIP")
        result = dict(profile=PROFILE, steps=SUITES[args.suite])
    else:
        result = inventory(args.archive, args.sha256)
        if args.stress:
            steps = {name: names for name, names, _ in SUITES[args.suite]}
            if "stress" not in steps:
                parser.error("The selected suite has no stress test")
            result = summarize(result, args.stress, steps["stress"])
    print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    main()
