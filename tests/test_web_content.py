"""Portable byte fixtures for the single-player content check."""
import gzip
from pathlib import Path
import struct
import sys
import unittest
from types import SimpleNamespace as Row
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"unity-performance-skill/scripts"))
import web_content as content
import web_player


def webgl_bundle(version=9, *, second_offset=16, file_size=24, codec=3, flags=0x243,
                 block_size=19, file_offset=0, blocks=2, files=1):
    """Two independently padded blocks and a directory spanning their boundary."""
    from lz4.block import compress

    first, second = b"abcde", b"content across bins"
    packed = compress(second, store_size=False)
    directory = struct.pack(">IQQI", files, file_offset, file_size, 4) + b"level0\0"
    if version == 8:
        payload = first + second
        table = bytes(16) + struct.pack(">IIIH", 1, len(payload), len(payload), 0) + directory
        info, flags = table, 0x40
    else:
        payload = first.ljust(16, b"\0") + packed.ljust(32, b"\0")
        table = (bytes(16) + struct.pack(">I", blocks)
                 + struct.pack(">IIHQ", len(first), len(first), 0, 0)
                 + struct.pack(">IIHQ", block_size, len(packed), codec, second_offset) + directory)
        info = compress(table, store_size=False)
    prefix = b"UnityFS\0" + struct.pack(">I", version) + b"5.x.x\x006000.7.0f1\0"
    padded = info if version == 8 else info.ljust((len(info) + 15) // 16 * 16, b"\0")
    header = prefix + struct.pack(">QIII", 64 + len(padded) + len(payload), len(info), len(table), flags)
    return header.ljust(64, b"\0") + padded + payload


def clip(script_id, cls="Actor", frame=4):
    ref = Row(m_PathID=script_id, read=lambda: Row(m_AssemblyName="A", m_Namespace="N", m_ClassName=cls))
    return Row(type=Row(name="AnimationClip"),
               read=lambda: Row(m_ClipBindingConstant=Row(genericBindings=[Row(script=ref)])),
               read_typetree=lambda: {"m_ClipBindingConstant": {"genericBindings": [{"script": script_id}]},
                                      "curves": [{"frame": frame, "path": "arm"}]})


class WebContent(unittest.TestCase):
    def test_unityfs9_preserves_serialized_bytes_and_legacy_input(self):
        import UnityPy

        legacy = webgl_bundle(version=8)
        self.assertIs(content.bundle_for_unitypy(legacy), legacy)
        view = content.bundle_for_unitypy(webgl_bundle())
        self.assertEqual(view, legacy)
        bundle, = UnityPy.load(view).files.values()
        self.assertEqual(bundle.files["level0"].bytes, b"abcdecontent across bins")

    def test_unityfs9_rejects_damaged_or_unsupported_layouts(self):
        bundle = webgl_bundle()
        for broken in (bundle[:-1], bundle + b"\0", bundle[:-1] + b"\1",
                       bundle[:64] + bytes(16) + bundle[80:]):
            with self.assertRaises(ValueError):
                content.bundle_for_unitypy(broken)
        for change in (dict(second_offset=5), dict(second_offset=32), dict(block_size=18),
                       dict(codec=4), dict(flags=0x2c3), dict(version=10), dict(file_size=23),
                       dict(file_size=25), dict(file_offset=1), dict(blocks=2**32-1), dict(files=2)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                content.bundle_for_unitypy(webgl_bundle(**change))
        with patch.dict(sys.modules, {"lz4.block": None}), self.assertRaises(ImportError):
            content.bundle_for_unitypy(bundle)

    def test_normalize_script_number_only(self):
        original = content.embedded(clip(3))
        self.assertEqual(original, content.embedded(clip(17)))
        self.assertNotEqual(original, content.embedded(clip(3, cls="Other")))
        self.assertNotEqual(original, content.embedded(clip(3, frame=8)))

    def test_smaller_payload_cannot_mask_art_or_clip_changes(self):
        tex = Row(m_Width=128, m_Height=64, m_MipCount=1, m_ColorSpace=1,
                  m_TextureFormat=47, image_data=b"actual blocks", m_CompleteImageSize=13, m_Name="hero")
        def sample(size, frame):
            image = content.embedded(Row(type=Row(name="Texture2D"), read=lambda: tex))
            return dict(coreBytes=size, files={}, shaders=["base"], jsonDependencies=[],
                        content={"image": image, "clip": content.embedded(clip(1, frame=frame))})
        current = sample(900, 2)
        self.assertEqual(content.compare(current, sample(800, 2))["changedContent"], [])
        tex.m_Width //= 2
        self.assertEqual(content.compare(current, sample(700, 3))["changedContent"], ["clip", "image"])
        tex.m_Width *= 2
        tex.image_data = b"altered bytes"
        self.assertEqual(content.compare(current, sample(800, 2))["changedContent"], ["image"])
        tex.image_data = b""
        with self.assertRaises(ValueError):
            sample(700, 2)

    def test_mixed_transport_and_duplicate_representation(self):
        raw = b"\0asm" + bytes(range(256)) * 128
        files = {"demo.wasm.br": web_player.brotli(raw), "demo.data.gz": gzip.compress(b"bundle", mtime=0),
                 "demo.framework.js": b"bootstrap"}
        with patch.object(content, "inventory", return_value={}) as inventory:
            def inspect():
                return content.read_build(list(files), files.__getitem__, lambda b: web_player.brotli(b, decode=True))
            facts = inspect()
            inventory.assert_called_once_with(b"bundle")
            self.assertEqual(facts["coreBytes"], sum(map(len, files.values())))
            self.assertEqual(facts["files"]["wasm"]["decodedSha"], content.sha(raw))
            files["demo.data.br"] = b"another"
            with self.assertRaises(ValueError):
                inspect()
            del files["demo.data.br"], files["demo.wasm.br"]
            with self.assertRaises(ValueError):
                inspect()

    def test_invalid_webdata_fails_closed(self):
        a, b = b"data.unity3d", b"il2cpp/Metadata/global-metadata.dat"
        end = 44 + len(a) + len(b)
        def player(bundle):
            return (b"UnityWebData1.0\0" + struct.pack("<IIII", end, end, len(bundle), len(a)) + a +
                    struct.pack("<III", end + len(bundle), 2, len(b)) + b + bundle + b"BC")
        raw = player(b"A")
        self.assertEqual(content.unity_sections(raw), (b"A", b"BC"))
        for invalid in [b"", raw[:-1], raw.replace(b"data.unity3d", b"XXXX.unity3d")]:
            with self.assertRaises(ValueError):
                content.unity_sections(invalid)
        with self.assertRaisesRegex(ValueError, "No supported embedded content"):
            content.inventory(player(webgl_bundle()))

    def test_audio_and_fonts_are_content(self):
        for kind, fields, key in (("Font", {}, "m_FontData"),
                                  ("AudioClip", dict(m_Channels=1, m_Frequency=24000, m_Length=1), "m_AudioData")):
            def fingerprint(body):
                return content.embedded(Row(type=Row(name=kind), read=lambda: Row(**fields, **{key: body})))
            self.assertNotEqual(fingerprint(b"one"), fingerprint(b"two"))
