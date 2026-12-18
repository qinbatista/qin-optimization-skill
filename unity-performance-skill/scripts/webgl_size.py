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


def registered_modules(path):
    """Read actual IL2CPP registration calls, excluding declarations and comments."""
    calls = re.findall(r"^[ \t]*RegisterModule_(\w+)\(\);[ \t]*$",
                       path.read_text(encoding="utf-8-sig"), re.MULTILINE)
    if not calls or len(calls) != len(set(calls)):
        raise ValueError(f"{path}: expected one UnityClassRegistration.cpp with unique module calls")
    return set(calls)


def check_growth(rows, reasons, budget):
    """A review covers the observed increase of one file in this pair."""
    growth = {part: delta for part, _, _, delta, _ in rows if delta > 0}
    for argument in reasons:
        key, _, reason = argument.partition("=")
        part, _, amount = key.partition(":")
        if not reason.strip() or part not in growth or amount != str(growth[part]):
            raise ValueError(f"Expected one explanation for an observed increase, got {argument!r}")
        print(f"Reviewed growth: {part} +{growth.pop(part)} bytes: {reason.strip()}")
    errors = [f"{part} +{delta} bytes" for part, delta in growth.items()]
    if budget is not None:
        over = sum(row[2] for row in rows) - budget
        if over > 0:
            errors.append(f"first package exceeds budget by {over} bytes")
    if errors:
        raise ValueError("Size check failed: " + ", ".join(errors))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--name", help="Exact build prefix if a listing contains multiple players")
    parser.add_argument("--strict", action="store_true",
                        help="Fail on unreviewed file growth, a missed budget or a reused input")
    parser.add_argument("--explain", action="append", default=[], metavar="FILE:BYTES=REASON",
                        help="With --strict, document one verified increase for this comparison")
    parser.add_argument("--same-content", action="store_true", help="Require identical decompressed files")
    parser.add_argument("--budget-bytes", type=int, help="Report remaining headroom for the gzip triple")
    parser.add_argument("--registrations", type=Path, nargs=2, metavar=("BEFORE_CPP", "AFTER_CPP"),
                        help="Compare the two builds' UnityClassRegistration.cpp files")
    args = parser.parse_args()
    if args.budget_bytes is not None and args.budget_bytes <= 0:
        parser.error("Use a positive byte budget.")
    if args.explain and not args.strict:
        parser.error("--explain requires --strict.")
    try:
        if args.strict and args.before.samefile(args.after):
            raise ValueError("Strict comparison requires independent inputs.")
        rows = compare(args.before, args.after, args.name)
        if args.registrations:
            if args.registrations[0].samefile(args.registrations[1]):
                raise ValueError("Save a separate registration file for each build before rebuilding.")
            old_modules, new_modules = map(registered_modules, args.registrations)
    except (ValueError, OSError, EOFError, zlib.error) as error:
        parser.error(str(error))
    print("file\tbefore_bytes\tafter_bytes\tdelta_bytes\tpayload_sha256")
    for part, a, b, delta, payload in rows:
        print(f"{part}\t{a}\t{b}\t{delta:+d}\t{payload}")
    old = sum(row[1] for row in rows)
    new = sum(row[2] for row in rows)
    print(f"total\t{old}\t{new}\t{new - old:+d}\t{(new - old) / old:+.2%}")
    if args.budget_bytes is not None:
        data_before, data_after = next((a, b) for part, a, b, *_ in rows if part == "data.gz")
        print(f"wasm+framework_bytes\t{old - data_before}\t{new - data_after}")
        print(f"budget_minus_final_data_bytes\t{args.budget_bytes - data_after:+d}")
        print(f"budget_minus_final_total_bytes\t{args.budget_bytes - new:+d}")
    if args.registrations:
        print("native_removed\t" + (", ".join(sorted(old_modules - new_modules)) or "none"))
        print("native_added\t" + (", ".join(sorted(new_modules - old_modules)) or "none"))
    if args.strict:
        try:
            check_growth(rows, args.explain, args.budget_bytes)
        except ValueError as error:
            parser.error(str(error))
    else:
        for part, _, _, delta, _ in rows:
            if delta > 0:
                print(f"Explain growth: {part} +{delta} bytes")
    if args.same_content and any(row[4] != "same" for row in rows):
        parser.error("Identical payloads require two build directories with matching decoded SHA-256.")


if __name__ == "__main__":
    main()
