"""Tests for space_intel.rooms (Stage 5)."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from space_intel import rooms  # noqa: E402
from space_intel import data_loader as dl  # noqa: E402
from space_intel import validation as v  # noqa: E402


class TestValidRoom(unittest.TestCase):
    def test_basic_area_and_perimeter(self):
        r = rooms.analyse_room({"room_type": "bedroom", "length": 12, "width": 10, "unit": "ft"})
        c = r["calculations"]
        self.assertEqual(c["floor_area_sqft"], 120.0)
        self.assertEqual(c["perimeter_ft"], 44.0)
        self.assertAlmostEqual(c["floor_area_sqm"], 120 * 0.09290304, places=9)

    def test_height_volume_and_walls(self):
        r = rooms.analyse_room({"length": 12, "width": 10, "height": 10, "unit": "ft"})
        c = r["calculations"]
        self.assertEqual(c["volume_cuft"], 1200.0)
        self.assertEqual(c["gross_wall_area_sqft"], 440.0)
        self.assertTrue(any("ignores doors" in w.lower() for w in r["warnings"]))

    def test_area_vs_carpet_note(self):
        r = rooms.analyse_room({"length": 10, "width": 10, "unit": "ft"})
        self.assertTrue(any("not the statutory property carpet area" in x.lower()
                            for x in r["recommendations"]))


class TestProportions(unittest.TestCase):
    def test_square(self):
        r = rooms.analyse_room({"length": 10, "width": 10, "unit": "ft"})
        self.assertEqual(r["calculations"]["proportion_class"], "near-square")
        self.assertEqual(r["calculations"]["aspect_ratio"], 1.0)

    def test_rectangular(self):
        r = rooms.analyse_room({"length": 14, "width": 10, "unit": "ft"})  # 1.4
        self.assertEqual(r["calculations"]["proportion_class"], "rectangular")

    def test_elongated(self):
        r = rooms.analyse_room({"length": 20, "width": 8, "unit": "ft"})  # 2.5
        self.assertEqual(r["calculations"]["proportion_class"], "elongated")

    def test_configurable_thresholds(self):
        r = rooms.analyse_room({"length": 14, "width": 10, "unit": "ft"},
                               thresholds={"near_square": 1.5, "rectangular": 2.0})
        self.assertEqual(r["calculations"]["proportion_class"], "near-square")


class TestUnits(unittest.TestCase):
    def test_metres(self):
        r = rooms.analyse_room({"length": 4, "width": 3, "unit": "m"})
        # 12 sqm -> sqft
        self.assertAlmostEqual(r["calculations"]["floor_area_sqft"],
                               units_area := 12 / 0.09290304, places=6)

    def test_inches(self):
        r = rooms.analyse_room({"length": 120, "width": 120, "unit": "in"})  # 10ft x 10ft
        self.assertAlmostEqual(r["calculations"]["floor_area_sqft"], 100.0, places=6)

    def test_default_unit_assumed(self):
        r = rooms.analyse_room({"length": 10, "width": 10})
        self.assertTrue(any("default unit" in a.lower() for a in r["assumptions"]))


class TestMissingAndInvalid(unittest.TestCase):
    def test_missing_height_ok(self):
        r = rooms.analyse_room({"length": 10, "width": 10, "unit": "ft"})
        self.assertNotIn("volume_cuft", r["calculations"])
        self.assertIsNone(r["facts"]["height"])

    def test_zero_dimension(self):
        with self.assertRaises(v.ValidationError):
            rooms.analyse_room({"length": 0, "width": 10, "unit": "ft"})

    def test_negative_dimension(self):
        with self.assertRaises(v.ValidationError):
            rooms.analyse_room({"length": 10, "width": -2, "unit": "ft"})

    def test_missing_length(self):
        with self.assertRaises(v.ValidationError):
            rooms.analyse_room({"width": 10, "unit": "ft"})

    def test_extreme_input(self):
        with self.assertRaises(v.ValidationError):
            rooms.analyse_room({"length": 10 ** 400, "width": 10, "unit": "ft"})

    def test_unknown_type_becomes_other(self):
        r = rooms.analyse_room({"room_type": "pooja room", "length": 6, "width": 6, "unit": "ft"})
        self.assertEqual(r["facts"]["room_type"], "other")


class TestMultipleRooms(unittest.TestCase):
    def test_totals(self):
        r = rooms.analyse_rooms([
            {"id": "R1", "length": 10, "width": 10, "unit": "ft"},
            {"id": "R2", "length": 12, "width": 10, "unit": "ft"},
        ])
        self.assertEqual(r["calculations"]["room_count"], 2)
        self.assertEqual(r["calculations"]["total_floor_area_sqft"], 220.0)

    def test_duplicate_ids(self):
        with self.assertRaises(v.ValidationError):
            rooms.analyse_rooms([
                {"id": "R1", "length": 10, "width": 10, "unit": "ft"},
                {"id": "R1", "length": 9, "width": 9, "unit": "ft"},
            ])

    def test_missing_id(self):
        with self.assertRaises(v.ValidationError):
            rooms.analyse_rooms([{"length": 10, "width": 10, "unit": "ft"}])

    def test_empty_list(self):
        with self.assertRaises(v.ValidationError):
            rooms.analyse_rooms([])


class TestFiveSections(unittest.TestCase):
    FIVE = {"facts", "calculations", "assumptions", "recommendations", "warnings"}

    def test_normal_has_all_five(self):
        r = rooms.analyse_rooms([{"id": "R1", "length": 10, "width": 10, "unit": "ft"}])
        self.assertTrue(self.FIVE.issubset(r))
        self.assertIn("rooms", r)  # existing key preserved

    def test_single_bad_but_valid_record(self):
        # Elongated room is valid but notable.
        r = rooms.analyse_rooms([{"id": "R1", "length": 30, "width": 6, "unit": "ft"}])
        self.assertTrue(self.FIVE.issubset(r))

    def test_missing_optional_values(self):
        r = rooms.analyse_rooms([{"id": "R1", "length": 10, "width": 10, "unit": "ft"}])  # no height/name
        self.assertTrue(self.FIVE.issubset(r))
        self.assertIsNone(r["facts"]["rooms"][0]["height"])

    def test_facts_echo_inputs(self):
        r = rooms.analyse_rooms([
            {"id": "R1", "name": "Master", "length": 12, "width": 10, "height": 10, "unit": "ft"}])
        f = r["facts"]["rooms"][0]
        self.assertEqual(f, {"id": "R1", "name": "Master", "length": 12,
                             "width": 10, "height": 10, "unit": "ft"})
        self.assertEqual(r["facts"]["room_count"], 1)


class TestSyntheticDataset(unittest.TestCase):
    def test_dataset_loads_and_analyses(self):
        data = dl.load_rooms()
        r = rooms.analyse_rooms(data)
        self.assertEqual(r["calculations"]["room_count"], 20)
        self.assertGreater(r["calculations"]["total_floor_area_sqft"], 0)

    def test_serialisable(self):
        import json
        json.dumps(rooms.analyse_rooms(dl.load_rooms()))


if __name__ == "__main__":
    unittest.main()
