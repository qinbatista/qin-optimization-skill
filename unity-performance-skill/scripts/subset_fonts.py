"""Create player fonts from approved UTF-8 strings, without modifying source fonts."""
import hashlib
from pathlib import Path
import tempfile


def subset_fonts(sources, target, corpus, notices):
    from fontTools import subset
    from fontTools.ttLib import TTFont

    sources, notices, target = list(map(Path, sources)), list(map(Path, notices)), Path(target)
    names = [p.name.casefold() for p in sources + notices]
    if (not sources or not notices or len(set(names)) != len(names) or
            any(p.suffix.lower() != '.ttf' for p in sources) or
            any(p.suffix.lower() != '.txt' or not p.read_bytes().strip() for p in notices)):
        raise ValueError('Supply uniquely named TrueType fonts and nonempty license text files')
    if target.exists() or target.is_symlink():
        raise FileExistsError(target)
    wanted = {ord(c) for c in corpus if c.isprintable()} | set(range(32, 127))
    result = dict(requested=len(wanted), fonts={})
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        output = Path(tmp) / 'fonts'
        output.mkdir()
        for file in sources:
            out = output / file.name
            with TTFont(file, recalcTimestamp=False) as face:
                missing = wanted - face.getBestCmap().keys()
                if missing:
                    raise ValueError(f'{file.name} missing ' + ' '.join(f'U+{c:04X}' for c in sorted(missing)))
                options = subset.Options()
                options.hinting = False
                builder = subset.Subsetter(options=options)
                builder.populate(unicodes=wanted)
                builder.subset(face)
                face.save(out)
            with TTFont(out) as check:
                if not wanted <= check.getBestCmap().keys() or out.stat().st_size >= file.stat().st_size:
                    raise ValueError('Incomplete or larger subset ' + file.name)
            result['fonts'][file.name] = dict(original=file.stat().st_size, subset=out.stat().st_size,
                sha256=hashlib.sha256(out.read_bytes()).hexdigest(), covered=len(wanted))
        for notice in notices:
            (output / notice.name).write_bytes(notice.read_bytes())
        output.rename(target)
    return result
