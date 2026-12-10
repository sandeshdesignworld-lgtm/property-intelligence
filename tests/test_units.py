"""Tests for space_intel.units."""

import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from space_intel import units  # noqa: E402


class TestLengthConversions(unittest.TestCase):
    def test_feet_to_metres_exact(self):
        self.assertEqual(units.feet_to_metres(1), 0.3048)

    def test_metres_to_feet(self):
        self.assertAlmostEqual(units.metres_to_feet(0.3048), 1.0, places=12)

    def test_inches_to_feet_exact(self):
        self.assertAlmostEqual(units.inches_to_feet(12), 1.0, places=12)

    def test_feet_to_inches_exact(self):
        self.assertAlmostEqual(units.feet_to_inches(1), 12.0, places=12)

    def test_zero_boundary(self):
        self.assertEqual(units.feet_to_metres(0), 0.0)

    def test_round_trip_feet(self):
        for x in (1, 3.5, 100, 0.001):
            self.assertAlmostEqual(units.metres_to_feet(units.feet_to_metres(x)), x, places=9)

    def test_generic_length_inches_to_feet(self):
        self.assertAlmostEqual(units.convert_length(24, "inches", "ft"), 2.0, places=12)

    def test_generic_length_rejects_area_unit(self):
        with self.assertRaises(ValueError):
            units.convert_length(1, "ft", "sqm")


class TestAreaConversions(unittest.TestCase):
    def test_sqft_to_sqm_exact(self):
        self.assertEqual(units.sqft_to_sqm(1), 0.09290304)

    def test_sqm_to_sqft(self):
        self.assertAlmostEqual(units.sqm_to_sqft(0.09290304), 1.0, places=12)

    def test_round_trip_area(self):
        for x in (1, 450, 1234.56):
            self.assertAlmostEqual(units.sqm_to_sqft(units.sqft_to_sqm(x)), x, places=6)

    def test_generic_area(self):
        self.assertAlmostEqual(units.convert_area(100, "sqft", "sqm"), 9.290304, places=9)

    def test_generic_area_rejects_length_unit(self):
        with self.assertRaises(ValueError):
            units.convert_area(1, "sqft", "ft")


class TestNormalizeUnit(unittest.TestCase):
    def test_aliases(self):
        self.assertEqual(units.normalize_unit("Feet"), "ft")
        self.assertEqual(units.normalize_unit(" square metres "), "sqm")
        self.assertEqual(units.normalize_unit("M2"), "sqm")

    def test_unsupported(self):
        with self.assertRaises(ValueError):
            units.normalize_unit("furlong")

    def test_kind(self):
        self.assertEqual(units.unit_kind("ft"), "length")
        self.assertEqual(units.unit_kind("sqft"), "area")


class TestInvalidNumbers(unittest.TestCase):
    def test_bool_rejected(self):
        with self.assertRaises(ValueError):
            units.feet_to_metres(True)

    def test_nan_rejected(self):
        with self.assertRaises(ValueError):
            units.feet_to_metres(float("nan"))

    def test_inf_rejected(self):
        with self.assertRaises(ValueError):
            units.sqft_to_sqm(float("inf"))

    def test_string_rejected(self):
        with self.assertRaises(ValueError):
            units.feet_to_metres("3")


class TestRounding(unittest.TestCase):
    def test_default_two_places(self):
        self.assertEqual(units.round_display(0.123456), 0.12)

    def test_custom_places(self):
        self.assertEqual(units.round_display(1.23456, 3), 1.235)

    def test_returns_float(self):
        self.assertIsInstance(units.round_display(5), float)


if __name__ == "__main__":
    unittest.main()
