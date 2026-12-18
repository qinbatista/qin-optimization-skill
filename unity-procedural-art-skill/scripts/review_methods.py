"""Coverage rules for whole-game optimization and focused rechecks."""
from collections import Counter
import os
from pathlib import Path
import subprocess

from trace_effect import IMAGE_INPUTS
from audit_assets import digest, exact_path, physical

METHODS = ("repeat", "compression", "nineSlice", "reuse", "split", "shader", "animation", "delivery")
VERDICTS = {"use", "keep", "reject", "framework"}


def importer_hash(project, name):
    source = physical(project, name)
    meta = Path(str(source) + ".meta")
    return digest(meta) if meta.is_file() and meta.resolve() == meta else None


def git_images(project):
    """Read staged, unstaged and untracked art. Include importer-only changes."""
    def query(*args):
        result = subprocess.run(["git", "-C", str(project), *args], capture_output=True, timeout=60)
        if result.returncode:
            raise ValueError("Cannot inspect Git inputs. Supply exact --asset paths or a saved --before review.")
        return result.stdout

    if Path(os.fsdecode(query("rev-parse", "--show-toplevel").rstrip(b"\r\n"))).resolve() != project:
        raise ValueError("Use --asset paths for a Unity project nested in another checkout")
    paths = set()
    for args in (("diff", "--no-renames", "--name-only", "-z", "HEAD"),
                 ("ls-files", "-z", "--others", "--exclude-standard")):
        for raw in query(*args, "--", "Assets", "Packages").split(b"\0"):
            path = os.fsdecode(raw).removesuffix(".meta")
            if Path(path).suffix.lower() in IMAGE_INPUTS:
                paths.add(exact_path(path))
    if not paths:
        raise ValueError("No changed images detected. Use --asset to recheck an existing image.")
    return sorted(paths)


def review_scope(images, independent, report, requested=(), initial=None):
    """Scan the complete project for comparisons but limit detailed work to the receiving scope."""
    retired = report.get("removed", [])
    all_paths = [*images, *independent, *retired]
    requested = {exact_path(path.removesuffix(".meta")) for path in requested}
    inherited = initial.get("focus", []) if initial else []
    if initial and requested and not inherited:
        raise ValueError("A whole-project review cannot narrow at handoff. Start a focused baseline.")
    names = requested.union(inherited)
    unknown = names - images.keys() - set(retired)
    if unknown:
        raise ValueError(f"Unknown image paths. Include --before for removed files: {sorted(unknown)}")
    if not names:
        return [], all_paths
    # Include extra helpers and changes even when the caller repeats only the original name.
    names.update(name for name, row in images.items() if row.get("change"))
    names.update(retired)
    return sorted(names), [path for path in all_paths if path in names]


def page_records(directory, images):
    pages = {}
    for row in images.values():
        name = row["sheet"]
        if name not in pages:
            pages[name] = dict(sha256=digest(directory / name), first=row["number"], last=row["number"])
        pages[name]["last"] = row["number"]
    return pages


def concrete(value):
    if not isinstance(value, str):
        return False
    text = value.strip().lower()
    return len(text) >= 3 and text not in {"n/a", "pending", "todo", "unknown", "skip", "none", "...", "待检查"}


def overview_issues(directory, images, report, decisions):
    if "pages" not in report or "overview" not in decisions:
        raise ValueError("Recreate this review with the current whole-sheet and method checks")
    pages = page_records(directory, images)
    if pages != report["pages"]:
        raise ValueError("Review sheets changed. Regenerate the complete overview.")
    notes = decisions["overview"]
    if not isinstance(notes, dict) or pages.keys() != notes.keys():
        raise ValueError("Expected one observation per numbered sheet")
    return [name for name, note in notes.items() if not concrete(note)]


def method_issues(item, counts):
    """A tested change needs both its method outcome and the shared A/B evidence."""
    methods = item.get("methods")
    if not isinstance(methods, dict) or set(methods) != set(METHODS):
        return ["complete every method in " + ", ".join(METHODS)]
    issues, reasons, tried = [], set(), set()
    for method in METHODS:
        value = methods[method]
        verdict, _, why = value.strip().partition(" ") if isinstance(value, str) else ("", "", "")
        if verdict not in VERDICTS or not concrete(why):
            issues.append(method)
            continue
        if why.strip().casefold() in reasons:
            issues.append("give a distinct reason for " + method)
        reasons.add(why.strip().casefold())
        tried.add(verdict)
        counts.setdefault(method, Counter())[verdict] += 1
    if ("use" in tried) != (item["decision"] == "optimized"):
        issues.append("match use to the optimized decision")
    if item["decision"] == "reverted" and "reject" not in tried:
        issues.append("identify the rejected method")
    if not concrete(item.get("recheck")):
        issues.append("recheck")
    return issues
