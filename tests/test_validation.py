"""Tests for space_intel.validation."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from space_intel import validation as v  # noqa: E402

E = v.ValidationError


class TestRequireField(unittest.TestCase):
    def test_present(self):
        self.assertEqual(v.require_field({"a": 5}, "a"), 5)

    def test_missing(self):
        with self.assertRaises(E):
            v.require_field({}, "a")

    def test_not_a_mapping(self):
        with self.assertRaises(E):
            v.require_field([1, 2], "a")


class TestValidateNumber(unittest.TestCase):
    def test_int_and_float(self):
        self.assertEqual(v.validate_number(3), 3.0)
        self.assertEqual(v.validate_number(2.5), 2.5)

    def test_bool_rejected(self):
        with self.assertRaises(E):
            v.validate_number(True)

    def test_nan_rejected(self):
        with self.assertRaises(E):
            v.validate_number(float("nan"))

    def test_inf_rejected(self):
        with self.assertRaises(E):
            v.validate_number(float("inf"))

    def test_string_rejected(self):
        with self.assertRaises(E):
            v.validate_number("5")


class TestPositiveAndNonNegative(unittest.TestCase):
    def test_positive_ok(self):
        self.assertEqual(v.validate_positive(1.5, "width"), 1.5)

    def test_positive_zero_rejected(self):
        with self.assertRaises(E):
            v.validate_positive(0, "width")

    def test_positive_negative_rejected(self):
        with self.assertRaises(E):
            v.validate_positive(-2, "width")

    def test_non_negative_allows_zero(self):
        self.assertEqual(v.validate_non_negative(0, "expense"), 0.0)

    def test_non_negative_rejects_negative(self):
        with self.assertRaises(E):
            v.validate_non_negative(-0.01, "expense")


class TestPositiveInteger(unittest.TestCase):
    def test_ok(self):
        self.assertEqual(v.validate_positive_integer(3, "qty"), 3)

    def test_zero_rejected(self):
        with self.assertRaises(E):
            v.validate_positive_integer(0, "qty")

    def test_float_rejected(self):
        with self.assertRaises(E):
            v.validate_positive_integer(2.0, "qty")

    def test_bool_rejected(self):
        with self.assertRaises(E):
            v.validate_positive_integer(True, "qty")


class TestValidateUnit(unittest.TestCase):
    def test_normalises(self):
        self.assertEqual(v.validate_unit("Feet"), "ft")

    def test_kind_match(self):
        self.assertEqual(v.validate_unit("sqm", kind="area"), "sqm")

    def test_kind_mismatch(self):
        with self.assertRaises(E):
            v.validate_unit("ft", kind="area")

    def test_unsupported(self):
        with self.assertRaises(E):
            v.validate_unit("furlong")


class TestNonEmptyString(unittest.TestCase):
    def test_ok_trimmed(self):
        self.assertEqual(v.validate_non_empty_string("  Bedroom  ", "name"), "Bedroom")

    def test_blank_rejected(self):
        with self.assertRaises(E):
            v.validate_non_empty_string("   ", "name")

    def test_non_string_rejected(self):
        with self.assertRaises(E):
            v.validate_non_empty_string(5, "name")


if __name__ == "__main__":
    unittest.main()
