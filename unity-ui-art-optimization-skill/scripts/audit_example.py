"""Create the public audit fixture under the tagged run, outside the receiving game."""

from pathlib import Path
import shutil

from PIL import Image

from audit_ui import prepare, workspace
from replay import ART

IMPORTER = """fileFormatVersion: 2
guid: {guid}
TextureImporter:
  serializedVersion: 13
  mipmaps:
    enableMipMap: 0
    sRGBTexture: 1
  textureSettings:
    serializedVersion: 2
    filterMode: 1
    wrapU: 1
    wrapV: 1
  nPOTScale: 0
  textureType: 8
  spriteMode: 1
  spritePixelsToUnits: 100
  alphaIsTransparency: 0
  platformSettings:
  - serializedVersion: 4
    buildTarget: DefaultTexturePlatform
    maxTextureSize: 2048
    textureFormat: -1
    textureCompression: 0
    overridden: 0
"""


def create(root):
    root.mkdir()
    art = root / "Assets/Resources"
    art.mkdir(parents=True)
    (root / "Packages").mkdir()
    (root / "Packages/manifest.json").write_text(
        '{"dependencies":{"com.unity.ugui":"2.0.0","com.unity.modules.imageconversion":"1.0.0",'
        '"com.unity.modules.physics":"1.0.0","com.unity.modules.assetbundle":"1.0.0"}}')
    (root / "ProjectSettings").mkdir()
    (root / "ProjectSettings/ProjectVersion.txt").write_text("m_EditorVersion: 6000.3.6f1\n")
    for name in ("back.png", "frame.png", "rounded.png"):
        shutil.copyfile(ART / name, art / name)
    shutil.copyfile(ART / "rounded.png", art / "duplicate.png")
    pattern = Image.new("RGBA", (128, 128), "#183858")
    for y in range(0, 128, 16):
        for x in range(0, 128, 16):
            pattern.paste("#58b8d8", (x + 5, y + 5, x + 11, y + 11))
    pattern.save(art / "pattern.png")
    # A neutral rim and two selectable states. Only one has an extra highlight.
    with Image.open(art / "frame.png") as frame:
        color = Image.new("RGBA", frame.size, "#3487be")
        color.putalpha(frame.getchannel("A"))
        color.save(art / "blue.png")
        color.putpixel((0, 0), (255, 255, 255, 255))
        color.save(art / "highlight.png")
    for index, path in enumerate(sorted(art.glob("*.png")), 1):
        Path(str(path) + ".meta").write_text(IMPORTER.format(guid=f"a{index:031x}"))


if __name__ == "__main__":
    run, folder = workspace()
    source = run / "Example"
    create(source)
    prepare(source, run, folder)
