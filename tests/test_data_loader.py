"""Tests for space_intel.data_loader (Stage 3)."""

import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from space_intel import data_loader as dl  # noqa: E402


def _tmp_json(payload):
    fd, path = tempfile.mkstemp(suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        if isinstance(payload, str):
            fh.write(payload)
        else:
            json.dump(payload, fh)
    return path


class TestValidDatasets(unittest.TestCase):
    def test_counts(self):
        self.assertEqual(len(dl.load_properties()), 20)
        self.assertEqual(len(dl.load_rooms()), 20)
        self.assertEqual(len(dl.load_furniture_catalog()), 30)

    def test_unique_ids(self):
        for loader in (dl.load_properties, dl.load_rooms, dl.load_furniture_catalog):
            ids = [r["id"] for r in loader()]
            self.assertEqual(len(ids), len(set(ids)))

    def test_furniture_labelled_synthetic(self):
        self.assertTrue(all(r["synthetic"] is True for r in dl.load_furniture_catalog()))


class TestUnsupportedPaths(unittest.TestCase):
    def test_unknown_name(self):
        with self.assertRaises(dl.DataError):
            dl.load("secrets")

    def test_traversal_name_rejected(self):
        # Not a whitelist key -> rejected, so no traversal is possible.
        with self.assertRaises(dl.DataError):
            dl.load("../../etc/passwd")


class TestMissingFile(unittest.TestCase):
    def test_missing(self):
        with self.assertRaises(dl.DataError):
            dl._load_and_validate("does_not_exist.json", "properties")


class TestMalformedJson(unittest.TestCase):
    def test_bad_json(self):
        path = _tmp_json("{not valid json")
        try:
            with self.assertRaises(dl.DataError):
                dl._load_and_validate(path, "properties")
        finally:
            os.remove(path)

    def test_not_a_list(self):
        path = _tmp_json({"id": "x"})
        try:
            with self.assertRaises(dl.DataError):
                dl._load_and_validate(path, "properties")
        finally:
            os.remove(path)


class TestDuplicateIds(unittest.TestCase):
    def test_duplicate(self):
        path = _tmp_json([
            {"id": "ROOM-1", "room_type": "bedroom", "length": 10, "width": 9, "unit": "ft"},
            {"id": "ROOM-1", "room_type": "kitchen", "length": 8, "width": 7, "unit": "ft"},
        ])
        try:
            with self.assertRaises(dl.DataError):
                dl._load_and_validate(path, "rooms")
        finally:
            os.remove(path)


class TestInvalidRecords(unittest.TestCase):
    def test_property_no_area(self):
        path = _tmp_json([{"id": "P1", "config": "2BHK", "unit": "sqft"}])
        try:
            with self.assertRaises(dl.DataError):
                dl._load_and_validate(path, "properties")
        finally:
            os.remove(path)

    def test_room_zero_dimension(self):
        path = _tmp_json([{"id": "R1", "room_type": "bedroom", "length": 0, "width": 9, "unit": "ft"}])
        try:
            with self.assertRaises(dl.DataError):
                dl._load_and_validate(path, "rooms")
        finally:
            os.remove(path)

    def test_furniture_not_labelled(self):
        path = _tmp_json([{"id": "F1", "name": "Bed", "category": "bed",
                           "length": 6, "width": 3, "unit": "ft"}])
        try:
            with self.assertRaises(dl.DataError):
                dl._load_and_validate(path, "furniture")
        finally:
            os.remove(path)

    def test_record_not_object(self):
        path = _tmp_json([["not", "an", "object"]])
        try:
            with self.assertRaises(dl.DataError):
                dl._load_and_validate(path, "rooms")
        finally:
            os.remove(path)


if __name__ == "__main__":
    unittest.main()
