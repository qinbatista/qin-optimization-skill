"""Exercise the shipped WebGL measurement tool without a network or game project."""

import gzip
import io
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "unity-performance-skill/scripts"))
import webgl_size


class WebSizeTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)

    def listing(self, name, sizes):
        path = self.root / name
        lines = [f"build\tstep\t2026-01-01T12:00:00Z -rw-r--r-- 1 ci ci {size} Jan 1 12:00 Build/player.{part}\n"
                 for part, size in zip(webgl_size.PARTS, sizes)]
        path.write_text("".join(lines) + "-rw-r--r-- 1 ci ci 50 Jan 1 12:00 player.loader.js\n")
        return path

    def player(self, folder, level):
        build = self.root / folder
        build.mkdir()
        for part in webgl_size.PARTS:
            payload = (part + " abcde").encode() * 4096
            (build / f"player.{part}").write_bytes(gzip.compress(payload, compresslevel=level, mtime=0))
        (build / "locales.bundle.gz").write_bytes(b"unrelated")
        return build

    def invoke(self, *args):
        output = io.StringIO()
        with patch.object(sys, "argv", ["webgl_size.py", *map(str, args)]), redirect_stdout(output), redirect_stderr(output):
            webgl_size.main()
        return output.getvalue()

    def test_listing_flags_one_larger_file_despite_net_saving(self):
        a = self.listing("before", (500, 900, 100))
        b = self.listing("after", (430, 910, 100))
        output = self.invoke(a, b)
        self.assertIn("total\t1500\t1440\t-60\t-4.00%", output)
        self.assertIn("wasm.gz +10 bytes", output)
        with self.assertRaises(SystemExit):
            self.invoke(a, b, "--same-content")

    def test_strict_rejects_hidden_growth_and_stale_explanations(self):
        a = self.listing("baseline", (500, 900, 100))
        b = self.listing("candidate", (430, 910, 100))
        reason = ("--explain", "wasm.gz:10=fixture adds ten bytes")
        for flags in ((), ("--explain", "data.gz:10=wrong file"),
                      ("--explain", "wasm.gz:9=stale"), ("--explain", "wasm.gz:10= "),
                      reason * 2, (*reason, "--budget-bytes", 1439)):
            with self.subTest(flags=flags), self.assertRaises(SystemExit):
                self.invoke(a, b, "--strict", *flags)
        out = self.invoke(a, b, "--strict", *reason, "--budget-bytes", 1440)
        self.assertIn("Reviewed growth: wasm.gz +10 bytes: fixture adds ten bytes", out)
        with self.assertRaises(SystemExit):
            self.invoke(a, b, *reason)
        with self.assertRaises(SystemExit):
            self.invoke(a, a, "--strict")

    def test_strict_checks_every_component_on_final_files(self):
        a = self.player("baseline", 1)
        b = self.player("candidate", 9)
        self.invoke(a, b, "--strict", "--same-content")
        with self.assertRaises(SystemExit):
            self.invoke(b, a, "--strict")
        with self.assertRaises(SystemExit):
            self.invoke(b, a, "--strict", "--explain",
                        f"data.gz:{webgl_size.compare(b, a)[0][3]}=compression level changed")

    def test_native_calls_and_fixed_data_budget(self):
        a = self.listing("before", (500, 900, 100))
        b = self.listing("after", (430, 910, 100))
        left, right = self.root / "a.cpp", self.root / "b.cpp"
        left.write_text("RegisterModule_Core();\n\tRegisterModule_PhysicsBackendPhysX();\n")
        right.write_text("void RegisterModule_PhysicsBackendPhysX();\n// RegisterModule_Never();\n"
                         "RegisterModule_Core();\nRegisterModule_Extra();\n")
        output = self.invoke(a, b, "--budget-bytes", 1200, "--registrations", left, right)
        for row in ("wasm+framework_bytes\t1000\t1010", "budget_minus_final_data_bytes\t+770",
                    "budget_minus_final_total_bytes\t-240", "native_removed\tPhysicsBackendPhysX",
                    "native_added\tExtra"):
            self.assertIn(row + "\n", output)
        self.assertIn("budget_minus_final_data_bytes\t-30", self.invoke(a, b, "--budget-bytes", 400))
        self.assertNotIn("native_removed", self.invoke(a, b))
        with self.assertRaises(SystemExit):
            self.invoke(a, b, "--budget-bytes", 0)
        with self.assertRaises(SystemExit):
            self.invoke(a, b, "--registrations", left, left)
        for invalid in ("void RegisterModule_Core();\n", left.read_text() * 2):
            right.write_text(invalid)
            with self.assertRaises(SystemExit):
                self.invoke(a, b, "--registrations", left, right)

    def test_timestamp_change_is_distinct_from_a_changed_payload(self):
        a = self.player("first", 9)
        b = self.player("second", 9)
        first = a / "player.wasm.gz"
        second = b / first.name
        # MTIME occupies four bytes at offset 4 in the gzip header.
        encoded = bytearray(second.read_bytes())
        encoded[4:8] = (42).to_bytes(4, "little")
        second.write_bytes(encoded)
        self.assertNotEqual(first.read_bytes(), second.read_bytes())
        self.assertEqual(first.stat().st_size, second.stat().st_size)
        self.invoke(a, b, "--strict", "--same-content")
        self.assertEqual(webgl_size.compare(a, b)[1][3:], (0, "same"))
        second.write_bytes(gzip.compress(b"different payload", mtime=42))
        with self.assertRaises(SystemExit):
            self.invoke(a, b, "--strict", "--same-content")

    def test_directory_repack_checks_every_decoded_payload(self):
        a = self.player("before", 0)
        b = self.player("after", 9)
        rows = webgl_size.compare(a, b)
        self.assertTrue(all(delta < 0 and state == "same" for _, _, _, delta, state in rows))
        self.assertTrue(all(size == (a / f"player.{part}").stat().st_size for part, size, *_ in rows))
        self.invoke(a, b, "--same-content")
        path = b / "player.data.gz"
        path.write_bytes(gzip.compress(b"changed"))
        with self.assertRaises(SystemExit):
            self.invoke(a, b, "--same-content")
        path.write_bytes(path.read_bytes()[:-5])
        with self.assertRaises(SystemExit):
            self.invoke(a, b)

    def test_incomplete_duplicate_or_ambiguous_inputs(self):
        a = self.listing("before", (1, 2, 3))
        contents = a.read_text()
        b = self.listing("after", (1, 2))
        with self.assertRaises(ValueError):
            webgl_size.measure(b)
        b.write_text(contents * 2)
        with self.assertRaises(ValueError):
            webgl_size.measure(b)
        b.write_text(contents + contents.replace("player.", "demo."))
        with self.assertRaises(ValueError):
            webgl_size.measure(b)
        self.assertEqual(webgl_size.measure(b, "player"), webgl_size.measure(a))
        b.write_text(contents.replace("player.", "demo."))
        with self.assertRaises(ValueError):
            webgl_size.compare(a, b)
        with self.assertRaises(ValueError):
            webgl_size.compare(a, self.player("build", 1))
