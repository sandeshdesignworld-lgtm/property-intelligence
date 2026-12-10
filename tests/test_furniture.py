"""Tests for space_intel.furniture (Stage 6)."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from space_intel import furniture as fn  # noqa: E402
from space_intel import data_loader as dl  # noqa: E402
from space_intel import validation as v  # noqa: E402


class TestFootprint(unittest.TestCase):
    def test_sqft_and_sqm(self):
        r = fn.furniture_footprint(7, 3, "ft")
        self.assertEqual(r["calculations"]["footprint_sqft"], 21.0)
        self.assertAlmostEqual(r["calculations"]["footprint_sqm"], 21 * 0.09290304, places=9)

    def test_missing_dimension(self):
        with self.assertRaises(v.ValidationError):
            fn.furniture_footprint(None, 3, "ft")

    def test_zero(self):
        with self.assertRaises(v.ValidationError):
            fn.furniture_footprint(0, 3, "ft")

    def test_negative(self):
        with self.assertRaises(v.ValidationError):
            fn.furniture_footprint(-2, 3, "ft")

    def test_nan(self):
        with self.assertRaises(v.ValidationError):
            fn.furniture_footprint(float("nan"), 3, "ft")

    def test_infinity(self):
        with self.assertRaises(v.ValidationError):
            fn.furniture_footprint(float("inf"), 3, "ft")

    def test_oversized(self):
        with self.assertRaises(v.ValidationError):
            fn.furniture_footprint(10 ** 400, 3, "ft")


class TestCheckFit(unittest.TestCase):
    def test_fits_as_given(self):
        r = fn.check_fit({"length": 6, "width": 3}, 10, 8, "ft")
        self.assertTrue(r["calculations"]["orientations"]["as_given"]["fits"])
        self.assertTrue(r["calculations"]["fits_in_any_orientation"])

    def test_fits_only_rotated(self):
        # Item 9x3 in a room 4 wide x 10 long: as-given fails, rotated fits.
        r = fn.check_fit({"length": 9, "width": 3}, 4, 10, "ft")
        self.assertFalse(r["calculations"]["orientations"]["as_given"]["fits"])
        self.assertTrue(r["calculations"]["orientations"]["rotated_90"]["fits"])
        self.assertTrue(r["calculations"]["fits_in_any_orientation"])

    def test_does_not_fit(self):
        r = fn.check_fit({"length": 20, "width": 20}, 10, 8, "ft")
        self.assertFalse(r["calculations"]["fits_in_any_orientation"])

    def test_exact_fit(self):
        r = fn.check_fit({"length": 10, "width": 8}, 10, 8, "ft")
        self.assertTrue(r["calculations"]["orientations"]["as_given"]["fits"])
        self.assertEqual(r["calculations"]["orientations"]["as_given"]["leftover_length_ft"], 0.0)

    def test_clearance_off_then_on(self):
        item = {"length": 9, "width": 7}
        self.assertTrue(fn.check_fit(item, 10, 8, "ft")["calculations"]["fits_in_any_orientation"])
        # With 1 ft clearance each side, needs 11x9 -> no longer fits.
        r = fn.check_fit(item, 10, 8, "ft", clearance=1)
        self.assertFalse(r["calculations"]["fits_in_any_orientation"])
        self.assertTrue(any("clearance of 1" in a.lower() for a in r["assumptions"]))

    def test_clearance_listed_only_when_used(self):
        r = fn.check_fit({"length": 6, "width": 3}, 10, 8, "ft")
        self.assertFalse(any("clearance" in a.lower() for a in r["assumptions"]))

    def test_mixed_units(self):
        # Room in metres, item in feet.
        r = fn.check_fit({"length": 6, "width": 3, "unit": "ft"}, 3, 2.5, "m")
        self.assertIn("fits_in_any_orientation", r["calculations"])

    def test_screening_caveat_present(self):
        r = fn.check_fit({"length": 6, "width": 3}, 10, 8, "ft")
        self.assertTrue(any("does not guarantee" in w.lower() for w in r["warnings"]))

    def test_missing_item_dimension(self):
        with self.assertRaises(v.ValidationError):
            fn.check_fit({"length": 6}, 10, 8, "ft")

    def test_negative_room(self):
        with self.assertRaises(v.ValidationError):
            fn.check_fit({"length": 6, "width": 3}, -10, 8, "ft")


class TestTotalFootprint(unittest.TestCase):
    def test_multi_item_total_and_share(self):
        items = [{"length": 7, "width": 3}, {"length": 4, "width": 3}]  # 21 + 12 = 33
        r = fn.total_footprint(items, 200)
        self.assertEqual(r["calculations"]["total_footprint_sqft"], 33.0)
        self.assertAlmostEqual(r["calculations"]["share_of_floor_pct"], 16.5, places=6)
        self.assertFalse(any("above the" in w.lower() for w in r["warnings"]))

    def test_threshold_warning(self):
        items = [{"length": 10, "width": 9}]  # 90 sqft
        r = fn.total_footprint(items, 200)  # 45% > 40%
        self.assertTrue(any("above the" in w.lower() for w in r["warnings"]))

    def test_custom_threshold(self):
        items = [{"length": 10, "width": 9}]  # 90 of 200 = 45%
        r = fn.total_footprint(items, 200, threshold=0.50)
        self.assertFalse(any("above the" in w.lower() for w in r["warnings"]))

    def test_threshold_assumption_listed(self):
        r = fn.total_footprint([{"length": 7, "width": 3}], 200)
        self.assertTrue(any("threshold is an assumption" in a.lower() for a in r["assumptions"]))

    def test_room_area_dict_unit(self):
        r = fn.total_footprint([{"length": 7, "width": 3}],
                               {"value": 18.58, "unit": "sqm"})  # ~200 sqft
        self.assertAlmostEqual(r["facts"]["room_floor_area_sqft"], 200, places=0)

    def test_empty_items(self):
        with self.assertRaises(v.ValidationError):
            fn.total_footprint([], 200)

    def test_invalid_item_in_list(self):
        with self.assertRaises(v.ValidationError):
            fn.total_footprint([{"length": 7, "width": 3}, {"length": 0, "width": 3}], 200)

    def test_from_dataset(self):
        items = dl.load_furniture_catalog()[:5]
        r = fn.total_footprint(items, 400)
        self.assertEqual(r["calculations"]["per_item"][0]["id"], items[0]["id"])

    def test_serialisable(self):
        import json
        json.dumps(fn.check_fit({"length": 6, "width": 3}, 10, 8, "ft"))
        json.dumps(fn.total_footprint([{"length": 7, "width": 3}], 200))


if __name__ == "__main__":
    unittest.main()
