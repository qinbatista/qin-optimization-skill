"""Build the offline reference index from public, tracked owners and their consumers."""
import argparse
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from case_library import ROOT, catalog, relative

TARGET = ROOT / "site/catalog/data.js"


def documents():
    yield from (ROOT / name for name in ("README.md", "SKILL.md", "AGENTS.md"))
    for folder in [ROOT / "examples", ROOT / "references", *sorted(ROOT.glob("unity-*-skill"))]:
        yield from sorted(folder.rglob("*.md"))


def compile_index():
    catalog()
    projects = json.loads((ROOT / "references/projects.json").read_text(encoding="utf-8"))
    refs = {}
    paths = []

    def add(url, name, consumer):
        if urlsplit(url).scheme != "https" or not urlsplit(url).hostname:
            raise ValueError(f"Review URL in {consumer}")
        entry = refs.setdefault(url, {"title": name, "used": []})
        if consumer not in entry["used"]:
            entry["used"].append(consumer)

    def bind(owner, path, consumer, receiver="optimization"):
        if owner not in projects["owners"] or receiver and receiver not in projects["owners"]:
            raise ValueError(f"Unknown project in {path} -> {consumer}")
        relative(path.rstrip("/"))
        if owner == "optimization" and not (ROOT / path).exists():
            raise ValueError(f"Missing local source: {path}")
        if receiver:
            name = consumer.split("#")[0].rstrip("/")
            relative(name)
            if receiver == "optimization" and not (ROOT / name).exists():
                raise ValueError(f"Missing local target: {name}")
        row = [owner, path, receiver, consumer]
        if row not in paths:
            paths.append(row)

    for file in documents():
        text = file.read_text(encoding="utf-8")
        for name, url in re.findall(r"\[([^\[\]]+)\]\((https://[^)\s]+)\)", text):
            add(url, name.replace(chr(96), ""), file.relative_to(ROOT).as_posix())
            parsed = urlsplit(url)
            parts = parsed.path.strip("/").split("/", 4)
            if parsed.netloc == "github.com" and len(parts) == 5 and parts[2] in ("tree", "blob"):
                org, repo, kind, ref, name = parts
                owner = next((key for key, obj in projects["owners"].items()
                              if obj["repo"] == org + "/" + repo and obj["ref"] == ref), repo + "@" + ref)
                projects["owners"].setdefault(owner, {"repo": org + "/" + repo, "ref": ref})
                bind(owner, name.rstrip("/") + ("/" if kind == "tree" else ""), file.relative_to(ROOT).as_posix())
    for owner, path, receiver, consumer in projects["mappings"]:
        bind(owner, path, consumer, receiver)
    for item in projects["demos"]:
        entry = item["folder"] + "/" + item["entry"]
        if not item["cover"].startswith("https://"):
            bind("optimization", item["cover"], "references/index.html")
        bind(item["owner"], item["folder"] + "/", "scripts/case_library.py")
        bind(item["owner"], entry, "references/index.html")
        bind(item["owner"], item["guide"], "references/index.html")
        for name in item["code"]:
            bind(item["owner"], name + "/", "references/index.html")
        bind(item["owner"], entry, item["pack_entry"], "library")
    for key, project in projects["owners"].items():
        if any(src == key and dest == "library" for src, _, dest, _ in projects["mappings"]):
            add("https://github.com/" + project["repo"], project["repo"], "references/projects.json")
    for owner, src, route, builder in projects["pages"]:
        url = projects["owners"][owner]["site"] + route
        bind(owner, src, builder, owner)
        bind(owner, builder, url, None)
        add(url, Path(src).stem, "references/projects.json")
    for owner, names in projects["examples"].items():
        for name in names:
            bind(owner, "examples/" + name + "/", "references/index.html")
    inputs = json.loads((ROOT / "host-inputs.json").read_text(encoding="utf-8"))
    projects["owners"]["shared"] = {"repo": urlsplit(inputs["repository"]).path.strip("/"), "ref": inputs["revision"]}
    for name in inputs["sha256"]:
        if not (ROOT / name).is_file():
            raise ValueError(name)
        bind("shared", name, name)
    def source_link(owner, path, title, consumer):
        project = projects["owners"][owner]
        add(f'https://github.com/{project["repo"]}/blob/{project["ref"]}/{path}', title, consumer)

    for owner in ("car", "lantern", "optimization"):
        repo = projects["owners"][owner]["repo"]
        add("https://github.com/" + repo, repo, "site/shell.js")
    car = (ROOT / "site/lighting/app.js").read_text(encoding="utf-8")
    for name in re.findall(r"href = repo \+ '([^']+)'", car):
        path = "LightingBench/" + name
        bind("car", path, "site/lighting/app.js")
        source_link("car", path, name, "site/lighting/app.js")
    tools = (ROOT / "site/app.js").read_text(encoding="utf-8")
    for path in re.findall(r"'(unity-[\w-]+-skill/[^']+\.md(?:#[\w-]+)?)'", tools):
        bind("optimization", path.split("#")[0], "site/app.js")
        source_link("optimization", path, path.split("/")[-1], "site/app.js")
    cases = json.loads((ROOT / "site/cases.js").read_text(encoding="utf-8").split("const cases = ")[1].strip()[:-1])
    for case in cases:
        source_link("optimization", case["source"], case["tab"], "site/cases.js")
        for name in [case["source"].split("#")[0], *case["captures"]]:
            bind("optimization", name, "index.html#case=" + case["id"])
    return {"owners": projects["owners"], "demos": projects["demos"], "pages": projects["pages"],
            "paths": paths, "references": [{"url": u, **refs[u]} for u in sorted(refs)]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--query", help="Find a repository, path, URL or consumer")
    args = parser.parse_args()
    data = compile_index()
    if args.query:
        for row in data["paths"]:
            owner, name, receiver, consumer = row
            fields = [data["owners"][owner]["repo"], name, data["owners"][receiver]["repo"] if receiver else "Web", consumer]
            if args.query.casefold() in " ".join(fields).casefold():
                print(*fields, sep="\t")
        for ref in data["references"]:
            fields = [ref["title"], ref["url"], *ref["used"]]
            if args.query.casefold() in " ".join(fields).casefold():
                print(*fields, sep="\t")
        return
    payload = "const library = " + json.dumps(data, ensure_ascii=False, indent=2) + ";\n"
    if args.check:
        if TARGET.read_text(encoding="utf-8") != payload:
            parser.error("Refresh the site catalog after updating sources or references.")
    else:
        TARGET.parent.mkdir(exist_ok=True)
        TARGET.write_text(payload, encoding="utf-8")
    print(len(data["demos"]), "demos,", len(data["references"]), "URLs,", len(data["paths"]), "directory and file mappings")


if __name__ == "__main__":
    main()
