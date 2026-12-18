"""Account for a single Unity WebGL build and compare embedded content before accepting a smaller download."""
import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import struct
import zipfile


ROLES = ("data", "wasm", "framework.js")


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      default=lambda b: {"bytes": sha(bytes(b))}).encode()


def clip_bytes(obj):
    # Compiling a different set of scripts can renumber the same MonoScript.
    # Preserve all curve data and replace only resolved script references.
    tree = obj.read_typetree()
    bindings = tree.get("m_ClipBindingConstant", {}).get("genericBindings", [])
    if bindings:
        refs = obj.read().m_ClipBindingConstant.genericBindings
        for binding, ref in zip(bindings, refs, strict=True):
            if ref.script.m_PathID:
                script = ref.script.read()
                binding["script"] = [script.m_AssemblyName, script.m_Namespace, script.m_ClassName]
    return canonical(tree)


def embedded(obj):
    """Return the content identity, independent of bundle compression and file offsets."""
    kind = obj.type.name
    if kind == "AnimationClip":
        return sha(clip_bytes(obj))
    if kind == "TextAsset":
        return sha(obj.get_raw_data())
    value = obj.read()
    if kind == "Font":
        return sha(bytes(value.m_FontData or []))
    if kind == "Texture2D":
        body = value.image_data
        if not body and value.m_CompleteImageSize:
            raise ValueError("Missing texture data: " + value.m_Name)
        settings = [value.m_Width, value.m_Height, value.m_TextureFormat, value.m_MipCount,
                    value.m_ColorSpace, sha(body or b"")]
    elif kind == "AudioClip":
        body = getattr(value, "m_AudioData", None)
        stream = getattr(value, "m_Resource", None)
        if stream and stream.m_Size:
            from UnityPy.helpers.ResourceReader import get_resource_data
            body = get_resource_data(stream.m_Source, obj.assets_file, stream.m_Offset, stream.m_Size)
            if len(body) != stream.m_Size:
                raise ValueError("Incomplete audio data: " + value.m_Name)
        if not body:
            raise ValueError("Missing audio data: " + value.m_Name)
        settings = [value.m_Channels, value.m_Frequency, value.m_Length, sha(bytes(body))]
    else:
        raise ValueError("Unsupported content type " + kind)
    return sha(canonical(settings))


def unity_sections(data):
    if len(data) < 20 or data[:16] != b"UnityWebData1.0\0":
        raise ValueError("Expected a UnityWebData1.0 player")
    end, = struct.unpack_from("<I", data, 16)
    pos = 20
    chunks = {}
    while pos < end:
        if pos + 12 > end or end > len(data):
            raise ValueError("Invalid UnityWebData directory")
        start, size, n = struct.unpack_from("<III", data, pos)
        pos += 12
        if pos+n > end or start < end or start+size > len(data):
            raise ValueError("UnityWebData entry out of range")
        name = data[pos:pos+n].decode().rsplit("/", 1)[-1]
        pos += n
        if name in ("data.unity3d", "global-metadata.dat"):
            if name in chunks:
                raise ValueError("Duplicate UnityWebData section " + name)
            chunks[name] = data[start:start+size]
    if not chunks.get("data.unity3d") or not chunks.get("global-metadata.dat"):
        raise ValueError("Expected embedded Unity bundle and IL2CPP metadata")
    return chunks["data.unity3d"], chunks["global-metadata.dat"]


def inventory(data):
    import UnityPy
    bundle, meta = unity_sections(data)
    signatures = {key: [] for key in ("Texture2D", "AnimationClip", "TextAsset", "AudioClip", "Font")}
    shaders, cubes = [], []
    for obj in UnityPy.load(bundle).objects:
        kind = obj.type.name
        if kind == "Shader":
            shaders.append(obj.read().m_ParsedForm.m_Name)
        elif kind == "Cubemap":
            cubes.append(obj.byte_size)
        elif kind in signatures:
            signatures[kind].append([obj.read().m_Name, embedded(obj)])
    if not any(signatures.values()):
        raise ValueError("No supported embedded content to compare")
    dependencies = [k for k in ("Newtonsoft.Json", "System.Data", "System.Xml")
                    if b"\0" + k.encode() + b".dll\0" in meta]
    return dict(shaderCount=len(shaders), shaders=sorted(shaders), cubemapBytes=sum(cubes),
                jsonDependencies=dependencies, metadataBytes=len(meta),
                content={key: dict(count=len(group), sha256=sha(canonical(sorted(group))))
                         for key, group in signatures.items()})


def read_build(names, read, decode_br):
    files = {}
    for role in ROLES:
        choices = [(name, ext) for name in names for ext in ("", ".gz", ".br")
                   if name.endswith("." + role + ext)]
        if len(choices) != 1:
            raise ValueError("Expected exactly one representation of " + role)
        name, ext = choices[0]
        body = read(name)
        raw = decode_br(body) if ext == ".br" else gzip.decompress(body) if ext else body
        if not raw or (role == "wasm" and not raw.startswith(b"\0asm")):
            raise ValueError("Unexpected payload " + role)
        if role == "data":
            info = inventory(raw)
        files[role] = dict(final=len(body), encoding={".gz": "gzip", ".br": "br", "": "identity"}[ext],
                           sha=sha(body), decodedBytes=len(raw), decodedSha=sha(raw))
    return dict(info, files=files, coreBytes=sum(f["final"] for f in files.values()))


def inspect(path, decode_br):
    if path.is_dir():
        files = [p.relative_to(path).as_posix() for p in path.rglob("*") if p.is_file() and not p.is_symlink()]
        return read_build(files, lambda name: (path/name).read_bytes(), decode_br)
    with zipfile.ZipFile(path) as source:
        result = read_build(source.namelist(), source.read, decode_br)
    return dict(result, zipBytes=path.stat().st_size, sha256=sha(path.read_bytes()))


def compare(before, after):
    changed = [k for k in sorted(set(before["content"]) | set(after["content"]))
               if before["content"].get(k) != after["content"].get(k)]
    rows = {k: [before[k], after[k]] for k in ("coreBytes", "zipBytes", "metadataBytes", "shaderCount", "cubemapBytes")
            if k in before and k in after}
    for role in sorted(before["files"]):
        rows[role] = [s["files"][role]["final"] for s in (before, after)]
    return dict(changedContent=changed, smallerCore=after["coreBytes"] < before["coreBytes"], currentThenNew=rows,
                removedShaders=sorted((Counter(before["shaders"]) - Counter(after["shaders"])).elements()),
                addedDependencies=sorted(set(after["jsonDependencies"]) - set(before["jsonDependencies"])))


def main():
    import web_player
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", type=Path, help="Single Unity WebGL Build folder or ZIP")
    parser.add_argument("--before", type=Path, help="Same content and target before compression")
    args = parser.parse_args()
    def load(path):
        return inspect(path, lambda b: web_player.brotli(b, decode=True))
    result = {"candidate": load(args.candidate)}
    if args.before:
        result["current"] = load(args.before)
        result["comparison"] = compare(result["current"], result["candidate"])
    print(json.dumps(result, indent=2, ensure_ascii=False))
    if args.before and result["comparison"]["changedContent"]:
        raise SystemExit("Embedded content changed. Keep the baseline and review each difference.")


if __name__ == "__main__":
    main()
