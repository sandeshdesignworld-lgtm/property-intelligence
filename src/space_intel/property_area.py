"""Property Intelligence Engine (Stage 2, corrected in Stage 3).

Responsibility (Features 1-3): analyse a single Indian residential property.
From the four area types (carpet, built-up, super built-up, advertised) it
normalises units, computes carpet-area ratios, reports neutral area
differences, and computes price per carpet/advertised area. Deterministic and
traceable to the user's inputs.

Key rules:
  * Four area types are distinct fields; advertised area is never assumed to
    equal super built-up area.
  * Missing fields are reported, never invented.
  * Non-carpet area is never labelled "wasted".
  * Only INR is supported; unsupported currencies are rejected, never silently
    converted.
  * Calculation values are kept at FULL precision for downstream comparisons.
    Rounding is a presentation concern (see units.round_display), applied by
    the caller, not here.
  * Statutory/RERA terminology is flagged for authoritative verification; no
    statutory definitions or market benchmarks are asserted.

Input (dict); each area field optional, as a number (uses top-level "unit") or
{"value": <num>, "unit": "sqft"|"sqm"}; optional "price" as a number or
{"amount": <num>, "currency": "INR"}.

Output: JSON-serialisable dict with keys facts, calculations, assumptions,
recommendations, warnings. All calculation numbers are unrounded.
"""

import math

from . import units
from . import validation as v

AREA_FIELDS = ("carpet", "builtup", "super_builtup", "advertised")
SUPPORTED_CURRENCIES = ("INR",)
_LABELS = {
    "carpet": "carpet area",
    "builtup": "built-up area",
    "super_builtup": "super built-up area",
    "advertised": "advertised area",
}

_LOADING_BASIS = (
    "extra area paid for beyond carpet, as a percentage of carpet"
)

_VERIFY_NOTE = (
    "'Carpet area' can be a statutory/legal term whose definition may differ "
    "from the clear internal room floor area and may vary by jurisdiction. "
    "Verify the definition with an authoritative source before relying on the "
    "figure or signing an agreement. This tool uses only the figures you "
    "supplied and does not assert statutory definitions or market benchmarks."
)


def _finite(value):
    return isinstance(value, (int, float)) and math.isfinite(value)


def _divide(numerator, denominator, label, warnings):
    """Divide with explicit guards for zero denominators and non-finite results."""
    if denominator == 0:
        warnings.append(f"{label}: division by zero was skipped.")
        return None
    result = numerator / denominator
    if not _finite(result):
        warnings.append(f"{label}: result was not finite and was skipped.")
        return None
    return result


def _read_area(raw, default_unit, default_assumed, field, assumptions):
    """Return (area_in_sqft, fact) or (None, None) if the field is absent."""
    if raw is None:
        return None, None
    if isinstance(raw, dict):
        value = v.require_field(raw, "value")
        explicit = raw.get("unit") is not None
        if explicit:
            unit = v.validate_unit(raw["unit"], kind="area", field=f"{field} unit")
            unit_assumed = False
        else:
            unit, unit_assumed = default_unit, default_assumed
    else:
        value, unit, unit_assumed = raw, default_unit, default_assumed
    value = v.validate_positive(value, _LABELS[field])
    sqft = units.convert_area(value, unit, "sqft")
    if not _finite(sqft):
        raise v.ValidationError(f"{_LABELS[field]} is too large to convert.")
    if unit_assumed:
        assumptions.append(
            f"Assumed {_LABELS[field]} is given in {unit} (default unit)."
        )
    return sqft, {"value": value, "unit": unit, "unit_assumed": unit_assumed}


def analyse_property(data):
    """Analyse one property. See module docstring for input/output shape."""
    if not isinstance(data, dict):
        raise v.ValidationError("Property data must be provided as a set of fields.")

    facts = {"areas": {}, "price": None}
    calculations = {}
    assumptions = []
    recommendations = [_VERIFY_NOTE]
    warnings = []

    unit_supplied = data.get("unit") is not None
    default_unit = v.validate_unit(
        data["unit"] if unit_supplied else "sqft", kind="area", field="unit"
    )
    facts["default_unit"] = default_unit
    facts["default_unit_assumed"] = not unit_supplied

    # --- 1. Area analysis (normalise to sqft, keep sqm too, full precision) --
    sqft = {}
    for field in AREA_FIELDS:
        value_sqft, fact = _read_area(
            data.get(field), default_unit, not unit_supplied, field, assumptions
        )
        if value_sqft is None:
            continue
        sqft[field] = value_sqft
        facts["areas"][field] = fact

    missing = [f for f in AREA_FIELDS if f not in sqft]
    calculations["areas_sqft"] = dict(sqft)
    calculations["areas_sqm"] = {
        f: units.convert_area(sqft[f], "sqft", "sqm") for f in sqft
    }

    if "carpet" not in sqft:
        warnings.append(
            "Carpet area was not provided; carpet-based ratios and pricing "
            "cannot be computed."
        )
    for field in missing:
        recommendations.append(f"Provide {_LABELS[field]} to include it in the analysis.")

    # --- 2. Ratio analysis (carpet vs each larger measure) -------------------
    ratios, ratio_percent, differences, loading_percent = {}, {}, {}, {}
    if "carpet" in sqft:
        carpet = sqft["carpet"]
        for other in ("builtup", "super_builtup", "advertised"):
            if other not in sqft:
                continue
            ratio = _divide(carpet, sqft[other], f"carpet-to-{other} ratio", warnings)
            if ratio is None:
                continue
            key = f"carpet_to_{other}"
            ratios[key] = ratio
            ratio_percent[key] = ratio * 100
            differences[f"{other}_minus_carpet_sqft"] = sqft[other] - carpet
            # Loading: how much more area than carpet you pay for, as a % of
            # carpet. Computed only when both this measure and carpet exist.
            # Full precision kept; this is never called "wasted".
            load = _divide((sqft[other] - carpet) * 100.0, carpet,
                           f"{other} loading percent", warnings)
            if load is not None:
                loading_percent[f"{other}_loading_pct"] = {
                    "value": load, "basis": _LOADING_BASIS,
                }
    calculations["ratios"] = ratios
    calculations["ratios_percent"] = ratio_percent
    calculations["area_differences_sqft"] = differences
    calculations["loading_percent"] = loading_percent
    if ratios:
        recommendations.append(
            "Ratios show how carpet area compares with larger measures. The "
            "difference is walls, balconies and shared amenities, not "
            "automatically wasted space."
        )

    # --- Inconsistency flags (advertised vs super is never assumed) ----------
    def flag(a, b, msg):
        if a in sqft and b in sqft and sqft[a] > sqft[b] + 1e-9:
            warnings.append(msg + " Please review the inputs.")

    flag("carpet", "builtup", "Carpet area is larger than built-up area.")
    flag("builtup", "super_builtup", "Built-up area is larger than super built-up area.")
    flag("carpet", "super_builtup", "Carpet area is larger than super built-up area.")
    flag("carpet", "advertised", "Carpet area is larger than the advertised area.")

    # --- 3. Pricing intelligence (INR only, no silent conversion) ------------
    price = data.get("price")
    top_currency = data.get("currency")
    if price is not None:
        if isinstance(price, dict):
            amount = v.require_field(price, "amount")
            price_currency = price.get("currency")
        else:
            amount, price_currency = price, None
        amount = v.validate_positive(amount, "price amount")

        # Honour any explicitly supplied currency (price-level or top-level);
        # reject conflicts and unsupported codes. Never silently ignore one.
        supplied = []
        for raw_currency in (price_currency, top_currency):
            if raw_currency is None:
                continue
            if not isinstance(raw_currency, str) or raw_currency.strip() == "":
                raise v.ValidationError("Currency must be a non-empty code like 'INR'.")
            supplied.append(raw_currency.strip().upper())
        distinct = set(supplied)
        if len(distinct) > 1:
            raise v.ValidationError(
                f"Conflicting currency fields: {sorted(distinct)}. Supply one currency."
            )
        currency_supplied = len(distinct) == 1
        currency = distinct.pop() if currency_supplied else "INR"
        if currency not in SUPPORTED_CURRENCIES:
            raise v.ValidationError(
                f"Only INR is supported; got '{currency}'. No currency "
                "conversion is performed."
            )
        facts["price"] = {
            "amount": amount,
            "currency": "INR",
            "currency_assumed": not currency_supplied,
        }
        if not currency_supplied:
            assumptions.append("Assumed the price currency is INR (none supplied).")

        pricing = {}
        if "carpet" in sqft:
            per_sqft = _divide(amount, sqft["carpet"], "price per carpet sq ft", warnings)
            if per_sqft is not None:
                pricing["price_per_carpet_sqft"] = {
                    "value": per_sqft, "basis": "INR per carpet sq ft",
                }
            carpet_sqm = units.convert_area(sqft["carpet"], "sqft", "sqm")
            per_sqm = _divide(amount, carpet_sqm, "price per carpet sq m", warnings)
            if per_sqm is not None:
                pricing["price_per_carpet_sqm"] = {
                    "value": per_sqm, "basis": "INR per carpet sq m",
                }
        if "advertised" in sqft:
            per_adv = _divide(amount, sqft["advertised"], "price per advertised sq ft", warnings)
            if per_adv is not None:
                pricing["price_per_advertised_sqft"] = {
                    "value": per_adv, "basis": "INR per advertised sq ft",
                }
        calculations["pricing"] = pricing
        if "carpet" not in sqft and "advertised" in sqft:
            recommendations.append(
                "Price shown is per advertised area only; provide carpet area "
                "for a carpet-based price."
            )

    if price is None and top_currency is not None:
        warnings.append("A currency was supplied without a price; it was ignored.")

    assumptions.append(
        "Advertised area is treated as a distinct figure and is NOT assumed to "
        "equal super built-up area."
    )

    return {
        "facts": facts,
        "calculations": calculations,
        "assumptions": assumptions,
        "recommendations": recommendations,
        "warnings": warnings,
    }
