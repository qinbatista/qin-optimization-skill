import gzip
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"unity-performance-skill/scripts"))
import web_player as player


class WebPlayer(unittest.TestCase):
    def test_transfer(self):
        raw = bytes(range(256)) * 300
        compressed = gzip.compress(raw, mtime=3)
        role = "wasm.gz"
        extension, payload = player.choose_transport(role, raw, compressed)
        self.assertEqual(extension, "wasm.br")
        self.assertEqual(player.brotli(payload, decode=True), raw)
        self.assertLess(len(payload), len(compressed))
        for policy in [dict(gzip_only=True), dict(encoder=lambda *args, **kwargs: b"invalid")]:
            self.assertEqual((role, compressed), player.choose_transport(role, raw, compressed, **policy))
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder)/extension
            file.write_bytes(payload)
            offsets = player.stream_offsets(file, len(raw))
            self.assertEqual((offsets[0], offsets[-1], len(offsets)), (0, len(raw), 65))

    def test_explicit_stripping(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "Assets").mkdir()
            (root / "Assets/demo.uxml").touch()
            player.trim_receiver(root, {})
            with self.assertRaises(ValueError):
                player.trim_receiver(root, {"player": {"uguiOnly": True}})
        spec = {"tiers": [{"id":"large"}, {"id":"lite"}]}
        self.assertEqual(player.select_tiers(spec)["tiers"], [{"id":"lite"}])
        self.assertEqual(len(spec["tiers"]), 2)
