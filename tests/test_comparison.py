"""Tests for space_intel.comparison (Stage 4)."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from space_intel import comparison as cmp  # noqa: E402
from space_intel import data_loader as dl  # noqa: E402
from space_intel import validation as v  # noqa: E402


def P(pid, **kw):
    kw["id"] = pid
    return kw


class TestNormalComparison(unittest.TestCase):
    def test_dataset_compare(self):
        r = cmp.compare(dl.load_properties())
        self.assertEqual(r["calculations"]["property_count"], 20)
        self.assertIn("lowest_price_per_carpet_sqft", r["rankings"])
        # No overall score key anywhere.
        self.assertNotIn("score", r)

    def test_rank1_is_lowest_price(self):
        props = [P("A", carpet=500, price=5000000),
                 P("B", carpet=500, price=4000000),
                 P("C", carpet=500, price=6000000)]
        r = cmp.compare(props)
        top = [x for x in r["rankings"]["lowest_total_price"] if x["rank"] == 1]
        self.assertEqual([x["id"] for x in top], ["B"])

    def test_structure_keys(self):
        r = cmp.compare([P("A", carpet=500, price=5000000),
                         P("B", carpet=600, price=5000000)])
        for k in ("properties", "rankings", "differences", "preferences",
                  "calculations", "warnings", "recommendations"):
            self.assertIn(k, r)


class TestFiveSections(unittest.TestCase):
    FIVE = {"facts", "calculations", "assumptions", "recommendations", "warnings"}

    def test_normal_has_all_five(self):
        r = cmp.compare([P("A", carpet=500, price=5000000),
                         P("B", carpet=600, price=6000000)])
        self.assertTrue(self.FIVE.issubset(r))
        # Existing keys preserved.
        for k in ("rankings", "differences", "preferences", "properties"):
            self.assertIn(k, r)

    def test_single_bad_but_valid_record(self):
        # Carpet larger than built-up is valid input but flagged.
        r = cmp.compare([P("A", carpet=600, builtup=500), P("B", carpet=500, builtup=600)])
        self.assertTrue(self.FIVE.issubset(r))

    def test_missing_optional_values(self):
        r = cmp.compare([P("A", carpet=500), P("B", carpet=600)])  # no price
        self.assertTrue(self.FIVE.issubset(r))

    def test_facts_echo_inputs(self):
        prefs = {"max_budget": 9000000, "bhk": "2BHK"}
        r = cmp.compare([P("A", carpet=500, price=5000000),
                         P("B", carpet=600, price=6000000)], prefs)
        self.assertEqual(r["facts"]["property_ids"], ["A", "B"])
        self.assertEqual(r["facts"]["property_count"], 2)
        self.assertEqual(r["facts"]["preferences"], prefs)  # echoed unchanged

    def test_facts_preferences_none(self):
        r = cmp.compare([P("A", carpet=500), P("B", carpet=600)])
        self.assertEqual(r["facts"]["preferences"], "none supplied")

    def test_assumptions_deduped(self):
        # Assumptions are never repeated verbatim.
        r = cmp.compare([P("A", carpet=500), P("B", carpet=600)])
        self.assertEqual(len(r["assumptions"]), len(set(r["assumptions"])))


class TestAssumptionCollapse(unittest.TestCase):
    def test_shared_assumptions_collapse_to_all(self):
        # A and B (both bare numbers, no unit) raise identical assumptions, so
        # each distinct one is shown once as "Applies to all N properties:".
        r = cmp.compare([P("A", carpet=500), P("B", carpet=600)])
        self.assertTrue(r["assumptions"], "expected some assumptions")
        for a in r["assumptions"]:
            self.assertTrue(a.startswith("Applies to all 2 properties: "), a)
        # No per-property prefix survives when the text is common to all.
        self.assertFalse(any(a.startswith("A: ") or a.startswith("B: ")
                             for a in r["assumptions"]))

    def test_differing_assumptions_keep_prefixes(self):
        # A supplies a unit (no default-unit assumption); B does not. The
        # default-unit note is B's alone and keeps its prefix; the
        # advertised-distinct note is common to both and collapses.
        r = cmp.compare([P("A", carpet=500, unit="sqft"), P("B", carpet=600)])
        joined = "\n".join(r["assumptions"])
        self.assertIn("B: Assumed carpet area is given in sqft", joined)
        self.assertFalse(any(a.startswith("A: Assumed carpet area is given")
                             for a in r["assumptions"]))
        self.assertTrue(any(a.startswith("Applies to all 2 properties: ")
                            and "distinct figure" in a for a in r["assumptions"]))


class TestMixedUnits(unittest.TestCase):
    def test_sqm_and_sqft(self):
        props = [P("A", carpet=500, unit="sqft", price=5000000),
                 P("B", carpet={"value": 46.45, "unit": "sqm"}, unit="sqft", price=5000000)]
        r = cmp.compare(props)
        carpets = {p["id"]: p["metrics"]["carpet"] for p in r["properties"]}
        self.assertAlmostEqual(carpets["B"], 500.0, places=0)


class TestMissingInfo(unittest.TestCase):
    def test_missing_price_excluded_from_price_ranking(self):
        props = [P("A", carpet=500, price=5000000),
                 P("B", carpet=500)]  # no price
        r = cmp.compare(props)
        ids = [x["id"] for x in r["rankings"]["lowest_total_price"]]
        self.assertEqual(ids, ["A"])
        # Missing never substituted with zero.
        self.assertIsNone(
            {p["id"]: p for p in r["properties"]}["B"]["metrics"]["total_price"])

    def test_difference_notes_missing(self):
        props = [P("A", carpet=500, price=5000000), P("B", carpet=500)]
        notes = r_notes = cmp.compare(props)["differences"][0]["notes"]
        self.assertTrue(any("price" in n for n in notes))

    def test_inconsistent_data_flagged(self):
        props = [P("A", carpet=600, builtup=500), P("B", carpet=500, builtup=600)]
        r = cmp.compare(props)
        self.assertTrue(any("larger than built-up" in w.lower() for w in r["warnings"]))


class TestTies(unittest.TestCase):
    def test_equal_prices_share_rank(self):
        props = [P("A", carpet=500, price=5000000),
                 P("B", carpet=500, price=5000000),
                 P("C", carpet=500, price=6000000)]
        ranking = cmp.compare(props)["rankings"]["lowest_total_price"]
        ranks = {x["id"]: x["rank"] for x in ranking}
        self.assertEqual(ranks["A"], ranks["B"])
        self.assertEqual(ranks["C"], 3)  # competition ranking skips 2


class TestInvalidInput(unittest.TestCase):
    def test_fewer_than_two(self):
        with self.assertRaises(v.ValidationError):
            cmp.compare([P("A", carpet=500)])

    def test_duplicate_ids(self):
        with self.assertRaises(v.ValidationError):
            cmp.compare([P("A", carpet=500), P("A", carpet=600)])

    def test_invalid_record(self):
        with self.assertRaises(v.ValidationError):
            cmp.compare([P("A", carpet=-5), P("B", carpet=500)])

    def test_missing_id(self):
        with self.assertRaises(v.ValidationError):
            cmp.compare([{"carpet": 500}, {"carpet": 600}])


class TestPreferences(unittest.TestCase):
    def setUp(self):
        self.props = [
            P("A", config="2BHK", carpet=500, price=4000000),
            P("B", config="3BHK", carpet=900, price=9000000),
            P("C", config="2BHK", carpet=650, price=5500000),
        ]

    def test_budget_filter(self):
        r = cmp.compare(self.props, {"max_budget": 6000000})
        self.assertEqual(set(r["preferences"]["per_criterion"]["max_budget"]), {"A", "C"})

    def test_min_carpet_filter(self):
        r = cmp.compare(self.props, {"min_carpet_sqft": 600})
        self.assertEqual(set(r["preferences"]["per_criterion"]["min_carpet_sqft"]), {"B", "C"})

    def test_bhk_filter(self):
        r = cmp.compare(self.props, {"bhk": "2BHK"})
        self.assertEqual(set(r["preferences"]["per_criterion"]["bhk"]), {"A", "C"})

    def test_combined_match(self):
        r = cmp.compare(self.props, {"max_budget": 6000000, "min_carpet_sqft": 600, "bhk": "2BHK"})
        self.assertEqual(r["preferences"]["matches"], ["C"])

    def test_recommendation_names_matching_ids(self):
        # Text recommendation lists the matching IDs, not just a count.
        r = cmp.compare(self.props, {"max_budget": 6000000, "bhk": "2BHK"})
        rec = " ".join(r["recommendations"])
        self.assertIn("match all applied preferences: A, C.", rec)

    def test_matching_ids_present_in_json_additively(self):
        r = cmp.compare(self.props, {"max_budget": 6000000, "bhk": "2BHK"})
        calc = r["calculations"]
        # Additive keys, alongside the existing counts.
        self.assertEqual(calc["property_count"], 3)
        self.assertEqual(calc["preference_matching_ids"], ["A", "C"])
        self.assertEqual(calc["preference_match_count"], 2)
        # The original preferences.matches list is still there, unchanged.
        self.assertEqual(r["preferences"]["matches"], ["A", "C"])

    def test_additive_keys_absent_without_preferences(self):
        r = cmp.compare([P("A", carpet=500), P("B", carpet=600)])
        self.assertNotIn("preference_matching_ids", r["calculations"])
        self.assertNotIn("preference_match_count", r["calculations"])


class TestLowestPpsfTie(unittest.TestCase):
    def test_bundled_four_way_tie_is_genuine(self):
        # PROP-001/007/013/019 are each priced at exactly INR 6500 per carpet
        # sq ft in the bundled data, so they genuinely share rank 1. This is
        # not a ranking bug; the equality is in the data.
        r = cmp.compare(dl.load_properties())
        ranking = r["rankings"]["lowest_price_per_carpet_sqft"]
        rank1 = [x for x in ranking if x["rank"] == 1]
        self.assertEqual(sorted(x["id"] for x in rank1),
                         ["PROP-001", "PROP-007", "PROP-013", "PROP-019"])
        for x in rank1:
            self.assertEqual(x["value"], 6500.0)

    def test_missing_data_warns_on_pref(self):
        props = [P("A", carpet=500), P("B", carpet=600, price=5000000)]
        r = cmp.compare(props, {"max_budget": 6000000})
        self.assertTrue(any("cannot apply max_budget" in w for w in r["warnings"]))


class TestPrecisionBoundary(unittest.TestCase):
    def test_values_unrounded(self):
        props = [P("A", carpet=450, price=5000000), P("B", carpet=560, price=5000000)]
        ppsf = {p["id"]: p["metrics"]["price_per_carpet_sqft"] for p in cmp.compare(props)["properties"]}
        self.assertAlmostEqual(ppsf["A"], 5000000 / 450, places=6)
        self.assertNotEqual(ppsf["A"], round(ppsf["A"], 2))

    def test_serialisable(self):
        import json
        json.dumps(cmp.compare(dl.load_properties()[:3]))

    def test_pct_reference_basis(self):
        props = [P("A", carpet=500, price=6000000), P("B", carpet=500, price=5000000)]
        d = cmp.compare(props)["differences"][0]
        self.assertEqual(d["reference"], "B")
        self.assertAlmostEqual(d["price_pct_vs_b"], 20.0, places=6)  # 6M vs 5M = +20%


if __name__ == "__main__":
    unittest.main()
