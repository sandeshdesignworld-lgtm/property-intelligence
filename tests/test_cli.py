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
from space_intel import __version__  # noqa: E402

_SRC = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src"))
_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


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
    def test_version_flag_prints_version(self):
        out = io.StringIO()
        with self.assertRaises(SystemExit) as ctx, contextlib.redirect_stdout(out):
            cli.main(["--version"])
        self.assertEqual(ctx.exception.code, 0)
        self.assertIn(__version__, out.getvalue())


class TestModuleEntryPoint(unittest.TestCase):
    def test_dash_m_version(self):
        env = dict(os.environ)
        env["PYTHONPATH"] = _SRC + os.pathsep + env.get("PYTHONPATH", "")
        proc = subprocess.run(
            [sys.executable, "-m", "space_intel.cli", "--version"],
            capture_output=True, text=True, env=env)
        self.assertEqual(proc.returncode, 0)
        self.assertIn(f"space_intel {__version__}", (proc.stdout + proc.stderr))


class TestConsoleScript(unittest.TestCase):
    def test_entry_point_target_callable(self):
        # The console script "space-intel" points at space_intel.cli:main.
        self.assertTrue(callable(cli.main))

    def test_entry_point_declared_in_pyproject(self):
        # The declared target must match the callable above.
        with open(os.path.join(_ROOT, "pyproject.toml"), encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("space-intel = \"space_intel.cli:main\"", text)


class TestSummary(unittest.TestCase):
    def test_area_text_has_summary_at_top(self):
        code, out, _ = run(["area", "--carpet", "650", "--super", "950",
                            "--advertised", "950", "--price", "8500000"])
        self.assertEqual(code, 0)
        self.assertIn("=== SUMMARY ===", out)
        # Summary appears before the five standard sections.
        self.assertLess(out.index("=== SUMMARY ==="), out.index("=== FACTS ==="))

    def test_summary_absent_from_json_but_loading_present(self):
        code, out, _ = run(["area", "--carpet", "650", "--advertised", "950",
                            "--price", "8500000", "--json"])
        self.assertEqual(code, 0)
        self.assertNotIn("SUMMARY", out)
        data = json.loads(out)
        self.assertIn("loading_percent", data["calculations"])
        self.assertIn("advertised_loading_pct", data["calculations"]["loading_percent"])

    def test_no_summary_when_no_such_values(self):
        # Carpet area alone yields no ratios/pricing/loading, so no SUMMARY.
        code, out, _ = run(["area", "--carpet", "650"])
        self.assertEqual(code, 0)
        self.assertNotIn("=== SUMMARY ===", out)


class TestSummaryByCommand(unittest.TestCase):
    """SUMMARY (text only) is produced for each result shape (Stage 0.1.2)."""

    def _summary_block(self, out):
        self.assertIn("=== SUMMARY ===", out)
        return out[out.index("=== SUMMARY ==="):out.index("=== FACTS ===")]

    def test_room_summary(self):
        code, out, _ = run(["room", "--length", "12", "--width", "10",
                            "--unit", "ft", "--height", "10"])
        self.assertEqual(code, 0)
        block = self._summary_block(out)
        self.assertIn("Floor area is about 120.0 sq ft", block)
        self.assertIn("near-square", block)
        self.assertIn("not the statutory property carpet area", block)

    def test_room_summary_not_in_json(self):
        code, out, _ = run(["room", "--length", "12", "--width", "10", "--json"])
        self.assertEqual(code, 0)
        self.assertNotIn("SUMMARY", out)
        json.loads(out)  # still valid JSON

    def test_furniture_fit_summary(self):
        code, out, _ = run(["furniture", "--mode", "fit", "--item-length", "7",
                            "--item-width", "3", "--room-length", "10",
                            "--room-width", "8", "--unit", "ft"])
        self.assertEqual(code, 0)
        block = self._summary_block(out)
        self.assertIn("2-D screen", block)
        self.assertIn("Screening only", block)

    def test_furniture_fit_no_fit_summary(self):
        # Item larger than the room: does-not-fit line.
        code, out, _ = run(["furniture", "--mode", "fit", "--item-length", "20",
                            "--item-width", "20", "--room-length", "10",
                            "--room-width", "8", "--unit", "ft"])
        self.assertEqual(code, 0)
        self.assertIn("does not fit in either orientation", self._summary_block(out))

    def test_furniture_total_summary(self):
        code, out, _ = run(["furniture", "--mode", "total", "--dataset",
                            "--floor-area", "400"])
        self.assertEqual(code, 0)
        block = self._summary_block(out)
        self.assertIn("% of the floor", block)
        self.assertTrue("threshold" in block)

    def test_budget_summary(self):
        code, out, _ = run(["budget", "--total", "1000000", "--carpet", "500"])
        self.assertEqual(code, 0)
        block = self._summary_block(out)
        self.assertIn("Total interior budget INR 1,000,000.", block)
        self.assertIn("per carpet sq ft", block)
        self.assertIn("Largest category:", block)
        self.assertIn("Contingency is 13% of the budget.", block)

    def test_budget_summary_not_in_json(self):
        code, out, _ = run(["budget", "--total", "1000000", "--carpet", "500", "--json"])
        self.assertEqual(code, 0)
        self.assertNotIn("SUMMARY", out)
        data = json.loads(out)
        self.assertEqual(len(data["calculations"]["allocations"]), 8)

    def test_compare_summary(self):
        code, out, _ = run(["compare", "--max-budget", "9000000", "--bhk", "2BHK"])
        self.assertEqual(code, 0)
        block = self._summary_block(out)
        self.assertIn("Comparing 20 properties", block)
        self.assertIn("Lowest price per carpet sq ft:", block)
        self.assertIn("(tie)", block)  # the genuine four-way tie at 6500
        self.assertIn("Match all applied preferences:", block)


class TestFactsHideNulls(unittest.TestCase):
    """Task: hide null-valued keys in the text facts section only (Stage 0.1.2)."""

    def test_room_text_hides_null_id_and_name(self):
        # No --name/--id given, so facts.id and facts.name are null.
        code, out, _ = run(["room", "--length", "12", "--width", "10"])
        self.assertEqual(code, 0)
        facts = out[out.index("=== FACTS ==="):out.index("=== CALCULATIONS ===")]
        self.assertNotIn('"id"', facts)
        self.assertNotIn('"name"', facts)
        self.assertIn('"room_type"', facts)  # present (non-null) keys remain

    def test_json_still_contains_null_keys(self):
        # Task 6 is text-only; JSON keeps the explicit nulls.
        code, out, _ = run(["room", "--length", "12", "--width", "10", "--json"])
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertIn("id", data["facts"])
        self.assertIsNone(data["facts"]["id"])
        self.assertIsNone(data["facts"]["name"])

    def test_false_and_zero_not_hidden(self):
        # Only null is hidden; a present False stays (area facts carry booleans).
        code, out, _ = run(["area", "--carpet", "650", "--price", "8500000",
                            "--currency", "INR"])
        self.assertEqual(code, 0)
        facts = out[out.index("=== FACTS ==="):out.index("=== CALCULATIONS ===")]
        self.assertIn('"currency_assumed": false', facts)


if __name__ == "__main__":
    unittest.main()
