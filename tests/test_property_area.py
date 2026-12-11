"""Tests for space_intel.property_area (Stage 2)."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from space_intel import property_area as pa  # noqa: E402
from space_intel import validation as v  # noqa: E402


class TestValidProperty(unittest.TestCase):
    def test_full_property_sqft(self):
        r = pa.analyse_property({
            "unit": "sqft",
            "carpet": 450, "builtup": 560,
            "super_builtup": 650, "advertised": 650,
            "price": {"amount": 5000000, "currency": "INR"},
        })
        self.assertEqual(r["calculations"]["areas_sqft"]["carpet"], 450.0)
        # Values are kept at FULL precision (not rounded in the data layer).
        self.assertAlmostEqual(
            r["calculations"]["ratios"]["carpet_to_builtup"], 450 / 560, places=12
        )
        self.assertAlmostEqual(
            r["calculations"]["pricing"]["price_per_carpet_sqft"]["value"],
            5000000 / 450, places=6,
        )
        self.assertEqual(r["facts"]["price"]["currency"], "INR")

    def test_output_has_five_buckets(self):
        r = pa.analyse_property({"carpet": 400})
        for key in ("facts", "calculations", "assumptions",
                    "recommendations", "warnings"):
            self.assertIn(key, r)

    def test_advertised_not_equated_with_super(self):
        r = pa.analyse_property({"carpet": 400, "advertised": 600})
        joined = " ".join(r["assumptions"]).lower()
        self.assertIn("not assumed to equal super built-up", joined)


class TestMixedUnits(unittest.TestCase):
    def test_sqm_field_converted(self):
        # 52 sqm carpet; builtup given in sqft.
        r = pa.analyse_property({
            "unit": "sqft",
            "carpet": {"value": 52, "unit": "sqm"},
            "builtup": 600,
        })
        self.assertAlmostEqual(
            r["calculations"]["areas_sqft"]["carpet"], 559.72, places=1
        )
        self.assertAlmostEqual(r["calculations"]["areas_sqm"]["carpet"], 52.0, places=6)


class TestMissingOptionalFields(unittest.TestCase):
    def test_only_carpet(self):
        r = pa.analyse_property({"carpet": 500})
        self.assertEqual(list(r["calculations"]["areas_sqft"]), ["carpet"])
        self.assertEqual(r["calculations"]["ratios"], {})
        # Missing fields prompt recommendations, not invented values.
        recs = " ".join(r["recommendations"]).lower()
        self.assertIn("built-up area", recs)

    def test_no_carpet_warns(self):
        r = pa.analyse_property({"builtup": 600})
        self.assertTrue(any("carpet area was not provided" in w.lower()
                            for w in r["warnings"]))


class TestInvalidInputs(unittest.TestCase):
    def test_zero_area_rejected(self):
        with self.assertRaises(v.ValidationError):
            pa.analyse_property({"carpet": 0})

    def test_negative_area_rejected(self):
        with self.assertRaises(v.ValidationError):
            pa.analyse_property({"carpet": -10})

    def test_invalid_price_rejected(self):
        with self.assertRaises(v.ValidationError):
            pa.analyse_property({"carpet": 400, "price": {"amount": -5}})

    def test_unsupported_unit_rejected(self):
        with self.assertRaises(v.ValidationError):
            pa.analyse_property({"unit": "furlong", "carpet": 400})

    def test_non_dict_rejected(self):
        with self.assertRaises(v.ValidationError):
            pa.analyse_property([1, 2, 3])

    def test_non_inr_currency_rejected(self):
        # Correction A1: unsupported currency is rejected, never converted.
        with self.assertRaises(v.ValidationError):
            pa.analyse_property({"carpet": 400,
                                 "price": {"amount": 1000, "currency": "USD"}})


class TestLoadingPercent(unittest.TestCase):
    def test_loading_full_precision(self):
        r = pa.analyse_property({"carpet": 450, "builtup": 560,
                                 "super_builtup": 650, "advertised": 700})
        lp = r["calculations"]["loading_percent"]
        # (560-450)/450*100, kept at full precision (not pre-rounded).
        self.assertAlmostEqual(lp["builtup_loading_pct"]["value"],
                               (560 - 450) / 450 * 100, places=9)
        self.assertAlmostEqual(lp["super_builtup_loading_pct"]["value"],
                               (650 - 450) / 450 * 100, places=9)
        self.assertAlmostEqual(lp["advertised_loading_pct"]["value"],
                               (700 - 450) / 450 * 100, places=9)
        val = lp["builtup_loading_pct"]["value"]
        self.assertNotEqual(val, round(val, 2))

    def test_loading_basis_labelled_and_never_wasted(self):
        r = pa.analyse_property({"carpet": 450, "builtup": 560})
        basis = r["calculations"]["loading_percent"]["builtup_loading_pct"]["basis"]
        self.assertIn("extra area paid for beyond carpet", basis)
        self.assertNotIn("wast", basis.lower())

    def test_loading_only_when_both_values_exist(self):
        # Carpet + built-up only: just the built-up loading key.
        r = pa.analyse_property({"carpet": 450, "builtup": 560})
        lp = r["calculations"]["loading_percent"]
        self.assertEqual(set(lp), {"builtup_loading_pct"})

    def test_no_loading_without_carpet(self):
        r = pa.analyse_property({"builtup": 560, "super_builtup": 650})
        self.assertEqual(r["calculations"]["loading_percent"], {})

    def test_no_loading_when_only_carpet(self):
        r = pa.analyse_property({"carpet": 450})
        self.assertEqual(r["calculations"]["loading_percent"], {})


class TestInconsistentAreas(unittest.TestCase):
    def test_carpet_bigger_than_builtup_flagged(self):
        r = pa.analyse_property({"carpet": 600, "builtup": 500})
        self.assertTrue(any("larger than built-up" in w.lower()
                            for w in r["warnings"]))

    def test_consistent_no_flag(self):
        r = pa.analyse_property({"carpet": 450, "builtup": 560, "super_builtup": 650})
        self.assertFalse(any("larger than" in w.lower() for w in r["warnings"]))


class TestPrecisionAndBoundary(unittest.TestCase):
    def test_price_per_sqm_present(self):
        # Correction A2: key renamed to price_per_carpet_sqm.
        r = pa.analyse_property({"carpet": 450, "price": 5000000})
        self.assertIn("price_per_carpet_sqm", r["calculations"]["pricing"])
        self.assertNotIn("price_per_carpet_sqft_per_sqm",
                         r["calculations"]["pricing"])

    def test_extreme_input_no_uncaught_overflow(self):
        with self.assertRaises(v.ValidationError):
            pa.analyse_property({"carpet": 10 ** 400})

    def test_serialisable(self):
        import json
        r = pa.analyse_property({"carpet": 450, "builtup": 560, "price": 5000000})
        json.dumps(r)  # must not raise


class TestStage3Corrections(unittest.TestCase):
    def test_values_unrounded(self):
        # A3: a ratio like 450/560 keeps many decimals, not just 2.
        r = pa.analyse_property({"carpet": 450, "builtup": 560})
        ratio = r["calculations"]["ratios"]["carpet_to_builtup"]
        self.assertNotEqual(ratio, round(ratio, 2))

    def test_divide_guard_zero(self):
        # A4: division by zero is handled, not raised.
        warns = []
        self.assertIsNone(pa._divide(1, 0, "x", warns))
        self.assertTrue(warns)

    def test_divide_guard_non_finite(self):
        warns = []
        self.assertIsNone(pa._divide(1e308, 1e-308, "x", warns))
        self.assertTrue(warns)

    def test_unit_marked_assumed(self):
        # A5: distinguish supplied vs assumed units.
        r = pa.analyse_property({"carpet": 450})  # bare number -> default unit
        self.assertTrue(r["facts"]["areas"]["carpet"]["unit_assumed"])
        r2 = pa.analyse_property({"carpet": {"value": 450, "unit": "sqft"}})
        self.assertFalse(r2["facts"]["areas"]["carpet"]["unit_assumed"])

    def test_currency_marked_assumed(self):
        r = pa.analyse_property({"carpet": 450, "price": 5000000})
        self.assertTrue(r["facts"]["price"]["currency_assumed"])

    def test_no_rera_assertion(self):
        # A6: no asserted statutory "sale basis" claim.
        r = pa.analyse_property({"carpet": 450})
        text = " ".join(r["recommendations"]).lower()
        self.assertNotIn("sale basis", text)

    def test_verify_note_wording(self):
        # The carpet-area verify note points at relying on the figure or
        # signing an agreement, not "before publication".
        r = pa.analyse_property({"carpet": 450})
        text = " ".join(r["recommendations"])
        self.assertIn("before relying on the figure or signing an agreement", text)
        self.assertNotIn("before publication", text)
        # Meaning preserved: still a verify-the-definition recommendation.
        self.assertIn("Verify the definition with an authoritative source", text)


class TestStage5CurrencyFix(unittest.TestCase):
    def test_top_level_currency_honoured(self):
        # Dataset shape: price number + separate currency key.
        r = pa.analyse_property({"carpet": 450, "price": 5000000, "currency": "INR"})
        self.assertFalse(r["facts"]["price"]["currency_assumed"])

    def test_top_level_unsupported_rejected(self):
        with self.assertRaises(v.ValidationError):
            pa.analyse_property({"carpet": 450, "price": 5000000, "currency": "USD"})

    def test_conflicting_currencies_rejected(self):
        with self.assertRaises(v.ValidationError):
            pa.analyse_property({"carpet": 450,
                                 "price": {"amount": 5000000, "currency": "INR"},
                                 "currency": "USD"})

    def test_currency_without_price_warns(self):
        r = pa.analyse_property({"carpet": 450, "currency": "INR"})
        self.assertTrue(any("without a price" in w.lower() for w in r["warnings"]))


class TestStage1Regression(unittest.TestCase):
    def test_units_still_exact(self):
        from space_intel import units
        self.assertEqual(units.feet_to_metres(1), 0.3048)
        self.assertEqual(units.sqft_to_sqm(1), 0.09290304)

    def test_validation_positive_integer(self):
        self.assertEqual(v.validate_positive_integer(3), 3)


if __name__ == "__main__":
    unittest.main()
