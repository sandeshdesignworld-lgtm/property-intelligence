"""Tests for space_intel.budget (Stage 7)."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from space_intel import budget as b  # noqa: E402
from space_intel import validation as v  # noqa: E402


class TestDefaultSplit(unittest.TestCase):
    def test_sums_to_total(self):
        r = b.allocate(1000000)
        self.assertAlmostEqual(r["calculations"]["total_allocated_inr"], 1000000, places=6)
        self.assertEqual(r["facts"]["categories_source"], "default")

    def test_percentages_sum_100(self):
        r = b.allocate(1000000)
        self.assertAlmostEqual(sum(a["percent"] for a in r["calculations"]["allocations"]),
                               100.0, places=9)

    def test_default_labelled_assumption(self):
        r = b.allocate(1000000)
        self.assertTrue(any("assumption" in a.lower() for a in r["assumptions"]))

    def test_known_amount(self):
        r = b.allocate(1000000)
        amounts = {a["name"]: a["amount_inr"] for a in r["calculations"]["allocations"]}
        self.assertEqual(amounts["furniture"], 200000.0)  # 20%
        self.assertEqual(amounts["kitchen"], 200000.0)    # 20%

    def test_default_names_match_reference_note(self):
        note = os.path.join(os.path.dirname(__file__), "..",
                            "references", "budget_categories.md")
        with open(note, encoding="utf-8") as fh:
            text = fh.read().lower()
        code_names = {n for n, _ in b.DEFAULT_SPLIT}
        for name in code_names:
            self.assertIn(name, text)
        # The eight expected names, from the reference note.
        self.assertEqual(code_names, {"furniture", "kitchen", "wardrobes",
                                      "lighting", "painting", "flooring",
                                      "decor", "contingency"})


class TestCustomSplit(unittest.TestCase):
    def test_custom_dict(self):
        r = b.allocate(500000, categories={"furniture": 60, "decor": 40})
        amounts = {a["name"]: a["amount_inr"] for a in r["calculations"]["allocations"]}
        self.assertEqual(amounts["furniture"], 300000.0)
        self.assertEqual(r["facts"]["categories_source"], "custom")

    def test_custom_list_of_dicts(self):
        r = b.allocate(100000, categories=[{"name": "a", "percent": 50},
                                           {"name": "b", "percent": 50}])
        self.assertEqual(len(r["calculations"]["allocations"]), 2)

    def test_bad_sum_rejected(self):
        with self.assertRaises(v.ValidationError):
            b.allocate(100000, categories={"a": 50, "b": 40})

    def test_negative_percent_rejected(self):
        with self.assertRaises(v.ValidationError):
            b.allocate(100000, categories={"a": 110, "b": -10})

    def test_duplicate_name_rejected(self):
        with self.assertRaises(v.ValidationError):
            b.allocate(100000, categories=[{"name": "A", "percent": 50},
                                           {"name": "a", "percent": 50}])

    def test_empty_name_rejected(self):
        with self.assertRaises(v.ValidationError):
            b.allocate(100000, categories=[{"name": "", "percent": 100}])


class TestBudgetAndCurrency(unittest.TestCase):
    def test_negative_budget(self):
        with self.assertRaises(v.ValidationError):
            b.allocate(-100)

    def test_zero_budget(self):
        with self.assertRaises(v.ValidationError):
            b.allocate(0)

    def test_non_inr_rejected(self):
        with self.assertRaises(v.ValidationError):
            b.allocate({"amount": 100000, "currency": "USD"})

    def test_conflicting_currencies(self):
        with self.assertRaises(v.ValidationError):
            b.allocate({"amount": 100000, "currency": "INR"}, currency="USD")

    def test_currency_assumed(self):
        r = b.allocate(100000)
        self.assertTrue(r["facts"]["currency_assumed"])

    def test_currency_supplied(self):
        r = b.allocate({"amount": 100000, "currency": "inr"})
        self.assertFalse(r["facts"]["currency_assumed"])
        self.assertEqual(r["facts"]["currency"], "INR")


class TestWarnings(unittest.TestCase):
    def test_contingency_below_5(self):
        r = b.allocate(100000, categories={"furniture": 98, "contingency": 2})
        self.assertTrue(any("contingency" in w.lower() for w in r["warnings"]))

    def test_single_above_50(self):
        r = b.allocate(100000, categories={"furniture": 60, "decor": 40})
        self.assertTrue(any("above 50" in w.lower() for w in r["warnings"]))

    def test_planning_caveat(self):
        r = b.allocate(100000)
        self.assertTrue(any("not financial advice" in x.lower() for x in r["recommendations"]))


class TestCarpetArea(unittest.TestCase):
    def test_missing_carpet_reported(self):
        r = b.allocate(1000000)
        self.assertIsNone(r["calculations"]["budget_per_carpet_sqft"])
        self.assertTrue(any("not provided" in w.lower() for w in r["warnings"]))
        for a in r["calculations"]["allocations"]:
            self.assertIsNone(a["cost_per_carpet_sqft"])

    def test_per_sqft_maths(self):
        r = b.allocate(1000000, carpet_area=500)
        self.assertEqual(r["calculations"]["budget_per_carpet_sqft"], 2000.0)
        furn = next(a for a in r["calculations"]["allocations"] if a["name"] == "furniture")
        self.assertEqual(furn["cost_per_carpet_sqft"], 200000.0 / 500)  # 20% of 1,000,000

    def test_carpet_area_with_unit(self):
        r = b.allocate(1000000, carpet_area={"value": 46.45, "unit": "sqm"})
        self.assertAlmostEqual(r["facts"]["carpet_area_sqft"], 500.0, places=0)


class TestPrecision(unittest.TestCase):
    def test_full_precision_not_prerounded(self):
        # 1,000,000 over carpet 450 -> 2222.22..., must keep more than 2 decimals.
        r = b.allocate(1000000, carpet_area=450)
        pps = r["calculations"]["budget_per_carpet_sqft"]
        self.assertAlmostEqual(pps, 1000000 / 450, places=6)
        self.assertNotEqual(pps, round(pps, 2))

    def test_serialisable(self):
        import json
        json.dumps(b.allocate(1000000, carpet_area=500))


if __name__ == "__main__":
    unittest.main()
