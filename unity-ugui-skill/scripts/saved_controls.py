"""Locate saved RectTransform owners for text references. Never infer screen pixels."""

from collections import defaultdict
import re

DOCUMENT = re.compile(rb"^--- !u!(\d+) &(-?\d+)")
OWNER = re.compile(rb"^  m_GameObject: \{fileID: (-?\d+)\}")
PAIR = re.compile(rb"^  m_(AnchorMin|AnchorMax|SizeDelta): \{x: ([\d.eE+-]+), y: ([\d.eE+-]+)\}")


def annotate_controls(project, sites):
    by_file = defaultdict(lambda: defaultdict(list))
    for site in sites:
        if site["file"].endswith((".prefab", ".unity")):
            by_file[site["file"]][site["line"]].append(site)
    for file, wanted in by_file.items():
        names, rects, references = {}, {}, []
        kind = owner = None
        with (project / file).open("rb") as stream:
            for number, line in enumerate(stream, 1):
                if line.startswith(b"---"):
                    kind = owner = None
                    if match := DOCUMENT.match(line):
                        kind, identity = match.groups()
                elif kind == b"1" and line.startswith(b"  m_Name:"):
                    names[identity] = line.partition(b":")[2].decode("utf-8", "replace").strip()
                elif match := OWNER.match(line):
                    owner = match[1]
                    if kind == b"224":
                        rects[owner] = {}
                elif kind == b"224" and owner and (match := PAIR.match(line)):
                    rects[owner][match[1]] = [float(match[2]), float(match[3])]
                if number in wanted and kind == b"114" and owner:
                    references.extend((site, owner) for site in wanted[number])
        for site, owner in references:
            if owner not in rects or owner not in names:
                continue
            rect = rects[owner]
            site.update(gameObject=names[owner], gameObjectId=owner.decode())
            # A stretched RectTransform's delta is relative to its parent, never its size.
            if b"AnchorMin" in rect and rect[b"AnchorMin"] == rect.get(b"AnchorMax") and b"SizeDelta" in rect:
                site["savedSizeDelta"] = rect[b"SizeDelta"]
