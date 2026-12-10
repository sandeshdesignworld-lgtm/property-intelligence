"""Tests for space_intel.cli (Stage 8)."""

import contextlib
import io
import json
import os
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from space_intel import cli  # noqa: E402

_SRC = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src"))


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(argv)
    return code, out.getvalue(), err.getvalue()


class TestValidSubcommands(unittest.TestCase):
    def test_area(self):
        code, out, _ = run(["area", "--carpet", "650", "--builtup", "800", "--price", "8500000"])
        self.assertEqual(code, 0)
        self.assertIn("=== FACTS ===", out)
        self.assertIn("=== WARNINGS ===", out)

    def test_compare_bundled(self):
        code, out, _ = run(["compare", "--max-budget", "9000000", "--bhk", "2BHK"])
        self.assertEqual(code, 0)
        self.assertIn("CALCULATIONS", out)

    def test_room(self):
        code, out, _ = run(["room", "--length", "12", "--width", "10", "--unit", "ft", "--height", "10"])
        self.assertEqual(code, 0)
        self.assertIn("RECOMMENDATIONS", out)

    def test_furniture_fit(self):
        code, out, _ = run(["furniture", "--mode", "fit", "--item-length", "7",
                            "--item-width", "3", "--room-length", "10", "--room-width", "8", "--unit", "ft"])
        self.assertEqual(code, 0)
        self.assertIn("WARNINGS", out)

    def test_furniture_total_dataset(self):
        code, out, _ = run(["furniture", "--mode", "total", "--dataset", "--floor-area", "400"])
        self.assertEqual(code, 0)

    def test_budget(self):
        code, out, _ = run(["budget", "--total", "1000000", "--carpet", "500"])
        self.assertEqual(code, 0)
        self.assertIn("ASSUMPTIONS", out)


class TestJsonOutput(unittest.TestCase):
    def test_json_parses(self):
        code, out, _ = run(["area", "--carpet", "650", "--price", "8500000", "--json"])
        self.assertEqual(code, 0)
        data = json.loads(out)  # must parse
        self.assertIn("calculations", data)

    def test_budget_json(self):
        code, out, _ = run(["budget", "--total", "1000000", "--json"])
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(len(data["calculations"]["allocations"]), 8)


class TestErrorHandling(unittest.TestCase):
    def test_bad_input_exit_code(self):
        code, _, err = run(["area", "--carpet", "-5"])
        self.assertEqual(code, 2)
        self.assertTrue(err.startswith("error:"))
        self.assertNotIn("Traceback", err)

    def test_unsupported_currency(self):
        code, _, err = run(["budget", "--total", "100000", "--currency", "USD"])
        self.assertEqual(code, 2)
        self.assertIn("INR", err)

    def test_missing_file(self):
        code, _, err = run(["compare", "--input", "no_such_file_12345.json"])
        self.assertEqual(code, 2)
        self.assertIn("not found", err.lower())

    def test_path_traversal(self):
        code, _, err = run(["compare", "--input", os.path.join("..", "..", "etc", "passwd")])
        self.assertEqual(code, 2)
        self.assertTrue("traversal" in err.lower() or "unsafe" in err.lower()
                        or "not found" in err.lower())

    def test_unknown_subcommand(self):
        with self.assertRaises(SystemExit):
            run(["frobnicate"])

    def test_missing_required_mode(self):
        with self.assertRaises(SystemExit):
            run(["furniture", "--item-length", "7"])  # --mode is required


class TestVersion(unittest.TestCase):
    def test_version_flag_prints_0_1_0(self):
        out = io.StringIO()
        with self.assertRaises(SystemExit) as ctx, contextlib.redirect_stdout(out):
            cli.main(["--version"])
        self.assertEqual(ctx.exception.code, 0)
        self.assertIn("0.1.0", out.getvalue())


class TestModuleEntryPoint(unittest.TestCase):
    def test_dash_m_version(self):
        env = dict(os.environ)
        env["PYTHONPATH"] = _SRC + os.pathsep + env.get("PYTHONPATH", "")
        proc = subprocess.run(
            [sys.executable, "-m", "space_intel.cli", "--version"],
            capture_output=True, text=True, env=env)
        self.assertEqual(proc.returncode, 0)
        self.assertIn("space_intel 0.1.0", (proc.stdout + proc.stderr))


if __name__ == "__main__":
    unittest.main()
