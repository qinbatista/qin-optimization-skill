"""Publish a local Addressables tree atomically with its WebGL player, preserving relative paths."""
import hashlib
import json
from pathlib import Path
import re


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _descriptor(files):
    names = [f["path"] for f in files]
    if len(set(names)) != len(names) or names != sorted(names):
        raise ValueError("Duplicate or unordered Addressables paths")
    for item in files:
        if (not re.fullmatch(r"aa/(?:settings\.json|catalog\.(?:bin|json|hash)|WebGL/[A-Za-z0-9_][A-Za-z0-9_.-]*\.bundle)", item["path"])
                or type(item["bytes"]) is not int or item["bytes"] <= 0 or not re.fullmatch("[a-f0-9]{64}", item["sha"])):
            raise ValueError("Unexpected StreamingAssets entry " + item["path"])
    if ("aa/settings.json" not in names or len(set(names) & {"aa/catalog.bin", "aa/catalog.json"}) != 1
            or not any(n.endswith(".bundle") for n in names)):
        raise ValueError("Incomplete local Addressables build")
    version = _sha(json.dumps(files, sort_keys=True, separators=(",", ":")).encode())[:20]
    return dict(root="StreamingAssets/" + version, files=files, bytes=sum(f["bytes"] for f in files))


def package(source, site, *, required=False):
    """Only accept a complete, local WebGL player output. Do not lift arbitrary source assets."""
    if source.resolve() != source:
        raise ValueError("Redirected StreamingAssets input")
    rows = []
    for path in sorted(source.rglob("*")):
        if path.is_symlink():
            raise ValueError("Redirected Addressables entry")
        if path.is_dir():
            continue
        name = path.relative_to(source).as_posix()
        if name == "aa/AddressablesLink/link.xml":
            continue  # Linker input, never fetched by the player.
        if not path.is_file():
            raise ValueError("Unexpected Addressables node")
        data = path.read_bytes()
        rows.append(dict(path=name, sha=_sha(data), bytes=len(data)))
    if not rows and not required:
        return None
    result = _descriptor(rows)
    for url, item in entries(result):
        target = site/url
        if target.resolve() != target:
            raise ValueError("Redirected Addressables destination")
        target.parent.mkdir(parents=True, exist_ok=True)
        data = (source/item["path"]).read_bytes()
        if _sha(data) != item["sha"] or (target.exists() and target.read_bytes() != data):
            raise ValueError("Changed Addressables payload")
        if not target.exists():
            with target.open("xb") as stream:
                stream.write(data)
    return result


def entries(descriptor):
    if descriptor is None:
        return
    if descriptor != _descriptor(descriptor["files"]):
        raise ValueError("Addressables version mismatch")
    for item in descriptor["files"]:
        yield descriptor["root"] + "/" + item["path"], item


def checked(site, manifest):
    paths = {}
    for tier in manifest["versions"]:
        for url, item in entries(tier.get("addressables")):
            path = site/url
            if (path.resolve() != path or not path.is_file() or path.stat().st_size != item["bytes"]
                    or _sha(path.read_bytes()) != item["sha"]):
                raise ValueError("Addressables integrity failure " + url)
            paths[url] = path
    return paths


def archive_size(archive, prefix, tier):
    expected = dict(entries(tier.get("addressables")))
    files = [p[len(prefix):] for p in archive.namelist() if p.startswith(prefix+"StreamingAssets/")]
    if sorted(files) != sorted(expected):
        raise ValueError("Addressables archive inventory mismatch")
    total = 0
    for name, meta in expected.items():
        raw = archive.read(prefix+name)
        if len(raw) != meta["bytes"] or _sha(raw) != meta["sha"]:
            raise ValueError("Addressables archive content mismatch")
        total += len(raw)
    return total


def retire(site, old, current):
    keep = set(checked(site, current))
    for tier in old.get("versions", []):
        try:
            files = list(entries(tier.get("addressables")))
        except (KeyError, TypeError, ValueError):
            continue
        for url, item in files:
            path = site / url
            if (url not in keep and path.resolve() == path and path.is_file()
                    and _sha(path.read_bytes()) == item["sha"]):
                path.unlink()
                for parent in path.parents:
                    if parent == site or parent == site/"StreamingAssets":
                        break
                    try:
                        parent.rmdir()
                    except OSError:
                        break
