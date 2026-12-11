"""Property Comparison Engine (Stage 4).

Responsibility (Feature 4): compare two or more Indian residential properties.
Each property is analysed with ``property_area.analyse_property`` (so the same
area/ratio/pricing rules apply), then this module builds per-basis rankings,
pairwise differences, and optional preference matching.

Principles:
  * Compare like with like only — never treat different area bases (carpet vs
    built-up vs super built-up vs advertised) as equivalent.
  * Missing values are never replaced with zero; a property is simply left out
    of the rankings it has no value for.
  * Ranking uses full-precision values; rounding is left to presentation.
  * No arbitrary overall score, and no claim that the cheapest property is
    universally best. Rankings are single-dimension and explained as such.

Input: a list of >= 2 property records (same shape accepted by
``analyse_property``, each also carrying a unique ``id`` and optional
``config``/BHK). Optional ``preferences`` dict: ``max_budget`` (INR),
``min_carpet_sqft``, ``bhk``.

Output: JSON-serialisable dict with keys properties, rankings, differences,
preferences, calculations, warnings, recommendations.
"""

import itertools
import math

from . import property_area
from . import validation as v

_RATIO_BASES = ("carpet_to_builtup", "carpet_to_super_builtup", "carpet_to_advertised")


def _finite(x):
    return isinstance(x, (int, float)) and math.isfinite(x)


def _absdiff(a, b):
    if a is None or b is None:
        return None
    return abs(a - b)


def _pct_vs(a, b):
    """Signed percentage of a relative to reference b: (a-b)/b*100."""
    if a is None or b is None or b == 0:
        return None
    result = (a - b) / b * 100
    return result if _finite(result) else None


def _metrics(record):
    """Return (metrics dict, per-property warnings) from analyse_property."""
    result = property_area.analyse_property(record)
    calc = result["calculations"]
    areas = calc["areas_sqft"]
    ratios = calc["ratios"]
    pricing = calc.get("pricing", {})
    price_fact = result["facts"]["price"]
    metrics = {
        "total_price": price_fact["amount"] if price_fact else None,
        "carpet": areas.get("carpet"),
        "builtup": areas.get("builtup"),
        "super_builtup": areas.get("super_builtup"),
        "advertised": areas.get("advertised"),
        "price_per_carpet_sqft": (
            pricing["price_per_carpet_sqft"]["value"]
            if "price_per_carpet_sqft" in pricing else None
        ),
        "carpet_to_builtup": ratios.get("carpet_to_builtup"),
        "carpet_to_super_builtup": ratios.get("carpet_to_super_builtup"),
        "carpet_to_advertised": ratios.get("carpet_to_advertised"),
    }
    return metrics, result["warnings"], result["assumptions"]


def _rank(pairs, descending):
    """Competition ranking (ties share a rank). pairs: list of (id, value)."""
    ordered = sorted(pairs, key=lambda t: t[1], reverse=descending)
    ranked, prev, rank = [], None, 0
    for i, (pid, value) in enumerate(ordered):
        if prev is None or value != prev:
            rank, prev = i + 1, value
        ranked.append({"id": pid, "value": value, "rank": rank})
    return ranked


def _ranking_for(props, metric, descending):
    pairs = [(p["id"], p["metrics"][metric]) for p in props
             if p["metrics"][metric] is not None]
    return _rank(pairs, descending)


def _winners(ranking):
    """IDs sharing rank 1 (handles ties)."""
    return [r["id"] for r in ranking if r["rank"] == 1]


def compare(properties, preferences=None):
    """Compare >= 2 property records. See module docstring for the shape."""
    if not isinstance(properties, list):
        raise v.ValidationError("Properties must be provided as a list.")
    if len(properties) < 2:
        raise v.ValidationError("At least two properties are needed to compare.")

    warnings = []
    # Map each distinct assumption text to the ordered list of property IDs
    # that raised it, so identical assumptions can be collapsed afterwards.
    assumption_ids = {}
    props = []
    seen = set()
    for i, record in enumerate(properties):
        if not isinstance(record, dict):
            raise v.ValidationError(f"Property at index {i} must be a set of fields.")
        pid = v.validate_non_empty_string(record.get("id"), "id")
        if pid in seen:
            raise v.ValidationError(f"Duplicate property ID '{pid}'.")
        seen.add(pid)
        try:
            metrics, prop_warnings, prop_assumptions = _metrics(record)
        except v.ValidationError as exc:
            raise v.ValidationError(f"Property '{pid}': {exc}") from None
        config = record.get("config")
        for w in prop_warnings:
            warnings.append(f"{pid}: {w}")
        for a in prop_assumptions:  # group per-property assumptions by text
            ids = assumption_ids.setdefault(a, [])
            if pid not in ids:
                ids.append(pid)
        props.append({"id": pid, "config": config, "metrics": metrics})

    # Collapse assumptions shared by every property into one line; keep
    # per-property prefixes only where the text is not common to all.
    assumptions = []
    for text, ids in assumption_ids.items():
        if len(ids) == len(props):
            assumptions.append(f"Applies to all {len(props)} properties: {text}")
        else:
            assumptions.extend(f"{pid}: {text}" for pid in ids)

    # --- Rankings (one dimension each; like-for-like only) -------------------
    rankings = {
        "lowest_total_price": _ranking_for(props, "total_price", descending=False),
        "lowest_price_per_carpet_sqft": _ranking_for(
            props, "price_per_carpet_sqft", descending=False),
        "highest_carpet_area": _ranking_for(props, "carpet", descending=True),
    }
    for basis in _RATIO_BASES:
        rankings["highest_" + basis] = _ranking_for(props, basis, descending=True)

    # --- Pairwise differences (reference basis stated explicitly) ------------
    differences = []
    for a, b in itertools.combinations(props, 2):
        ma, mb = a["metrics"], b["metrics"]
        notes = []
        for label, key in (("price", "total_price"),
                           ("carpet area", "carpet"),
                           ("price per carpet sq ft", "price_per_carpet_sqft")):
            if ma[key] is None or mb[key] is None:
                notes.append(f"{label} not comparable (missing for one property).")
        differences.append({
            "a": a["id"], "b": b["id"], "reference": b["id"],
            "price_abs_diff": _absdiff(ma["total_price"], mb["total_price"]),
            "carpet_abs_diff_sqft": _absdiff(ma["carpet"], mb["carpet"]),
            "price_per_sqft_abs_diff": _absdiff(
                ma["price_per_carpet_sqft"], mb["price_per_carpet_sqft"]),
            "price_pct_vs_b": _pct_vs(ma["total_price"], mb["total_price"]),
            "carpet_pct_vs_b": _pct_vs(ma["carpet"], mb["carpet"]),
            "price_per_sqft_pct_vs_b": _pct_vs(
                ma["price_per_carpet_sqft"], mb["price_per_carpet_sqft"]),
            "notes": notes,
        })

    # --- Optional preferences ------------------------------------------------
    prefs = preferences or {}
    if not isinstance(prefs, dict):
        raise v.ValidationError("Preferences must be a set of fields.")
    applied = {}
    if prefs.get("max_budget") is not None:
        applied["max_budget"] = v.validate_positive(prefs["max_budget"], "max_budget")
    if prefs.get("min_carpet_sqft") is not None:
        applied["min_carpet_sqft"] = v.validate_positive(
            prefs["min_carpet_sqft"], "min_carpet_sqft")
    if prefs.get("bhk") is not None:
        applied["bhk"] = v.validate_non_empty_string(prefs["bhk"], "bhk")

    per_criterion = {k: [] for k in applied}
    matches = []
    for p in props:
        m = p["metrics"]
        ok = True
        if "max_budget" in applied:
            if m["total_price"] is None:
                ok = False
                warnings.append(f"{p['id']}: cannot apply max_budget (no price).")
            elif m["total_price"] <= applied["max_budget"]:
                per_criterion["max_budget"].append(p["id"])
            else:
                ok = False
        if "min_carpet_sqft" in applied:
            if m["carpet"] is None:
                ok = False
                warnings.append(f"{p['id']}: cannot apply min_carpet_sqft (no carpet area).")
            elif m["carpet"] >= applied["min_carpet_sqft"]:
                per_criterion["min_carpet_sqft"].append(p["id"])
            else:
                ok = False
        if "bhk" in applied:
            if not p["config"]:
                ok = False
                warnings.append(f"{p['id']}: cannot apply bhk (no config).")
            elif str(p["config"]).strip().upper() == applied["bhk"].strip().upper():
                per_criterion["bhk"].append(p["id"])
            else:
                ok = False
        if applied and ok:
            matches.append(p["id"])

    # --- Explainable recommendations (no overall score, no "universally best") -
    recommendations = []
    cheapest_ppsf = _winners(rankings["lowest_price_per_carpet_sqft"])
    biggest = _winners(rankings["highest_carpet_area"])
    if cheapest_ppsf:
        recommendations.append(
            f"Lowest price per carpet sq ft: {', '.join(cheapest_ppsf)}. "
            "This is one dimension only, not an overall 'best' verdict."
        )
    if biggest:
        recommendations.append(f"Largest carpet area: {', '.join(biggest)}.")
    recommendations.append(
        "Each ranking covers a single metric and a single area basis. Weigh "
        "price, carpet area, ratios and your own preferences together; the "
        "cheapest property is not automatically the best choice."
    )
    if applied:
        recommendations.append(
            f"{len(matches)} of {len(props)} properties match all applied "
            f"preferences: {', '.join(matches)}." if matches else
            "No property matched all applied preferences; see per-criterion lists."
        )

    return {
        "facts": {
            "property_count": len(props),
            "property_ids": [p["id"] for p in props],
            "preferences": preferences if preferences else "none supplied",
        },
        "properties": props,
        "rankings": rankings,
        "differences": differences,
        "preferences": {"applied": applied, "matches": matches,
                        "per_criterion": per_criterion},
        "calculations": {
            "property_count": len(props),
            "pair_count": len(differences),
            # Additive: the IDs matching all applied preferences (and their
            # count), mirrored here alongside the counts for easy consumption.
            # Only present when at least one preference was applied.
            **({"preference_match_count": len(matches),
                "preference_matching_ids": list(matches)} if applied else {}),
        },
        "assumptions": assumptions,
        "warnings": warnings,
        "recommendations": recommendations,
    }
