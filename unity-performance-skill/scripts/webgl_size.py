"""Compare one Unity WebGL gzip build pair from final files or CI ls -l output."""

import argparse
import gzip
import hashlib
import re
import zlib
from pathlib import Path


PARTS = ("data.gz", "wasm.gz", "framework.js.gz")
LISTING = re.compile(
    r"(?:^|\s)-[rwxStTs-]{9}[.+@]?\s+\d+\s+\S+\s+\S+\s+(\d+)\s+"
    r"\S+\s+\S+\s+\S+\s+(.+?)\s*$"
)


def payload_digest(path):
    digest = hashlib.sha256()
    with gzip.open(path, "rb") as stream:
        if not stream.peek(1):
            raise ValueError(f"Empty payload: {path.name}")
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def measure(source, name=None):
    """Accept exactly one complete set from a Build directory or a single CI step."""
    groups = {}

    def record(filename, size, path=None):
        for part in PARTS:
            if not filename.endswith("." + part):
                continue
            prefix = filename[: -len(part) - 1]
            if name is not None and prefix != name:
                continue
            entries = groups.setdefault(prefix, {})
            if not prefix or size <= 0 or part in entries:
                raise ValueError(f"Empty or repeated entry: {filename}")
            entries[part] = (size, payload_digest(path) if path else None)

    if source.is_dir():
        for path in source.glob("*.gz"):
            if path.is_file():
                record(path.name, path.stat().st_size, path)
    else:
        with source.open(encoding="utf-8", errors="replace") as stream:
            for line in stream:
                match = LISTING.search(line)
                if match:
                    record(Path(match[2]).name, int(match[1]))

    if len(groups) != 1:
        raise ValueError(f"{source}: expected one gzip build, found {len(groups)}. Check --name or scope.")
    prefix, entries = next(iter(groups.items()))
    missing = [part for part in PARTS if part not in entries]
    if missing:
        raise ValueError(f"{source}: missing {', '.join(missing)} for {prefix}")
    return prefix, entries


def compare(before, after, name=None):
    if before.is_dir() != after.is_dir():
        raise ValueError("Compare two build directories or two CI listings separately.")
    old_name, old = measure(before, name)
    new_name, new = measure(after, name)
    if old_name != new_name:
        raise ValueError(f"Build names differ: {old_name} and {new_name}")
    rows = []
    for part in PARTS:
        a, b = old[part], new[part]
        content = "unknown" if a[1] is None else "same" if a[1] == b[1] else "changed"
        rows.append((part, a[0], b[0], b[0] - a[0], content))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--name", help="Exact build prefix if a listing contains multiple players")
    parser.add_argument("--same-content", action="store_true", help="Require identical decompressed files")
    args = parser.parse_args()
    try:
        rows = compare(args.before, args.after, args.name)
    except (ValueError, OSError, EOFError, zlib.error) as error:
        parser.error(str(error))
    print("file\tbefore_bytes\tafter_bytes\tdelta_bytes\tpayload_sha256")
    for part, a, b, delta, payload in rows:
        print(f"{part}\t{a}\t{b}\t{delta:+d}\t{payload}")
    old = sum(row[1] for row in rows)
    new = sum(row[2] for row in rows)
    print(f"total\t{old}\t{new}\t{new - old:+d}\t{(new - old) / old:+.2%}")
    for part, _, _, delta, _ in rows:
        if delta > 0:
            print(f"Explain growth: {part} +{delta} bytes")
    if args.same_content and any(row[4] != "same" for row in rows):
        parser.error("Identical payloads require two build directories with matching decoded SHA-256.")


if __name__ == "__main__":
    main()
