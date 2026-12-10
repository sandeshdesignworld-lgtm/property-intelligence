"""Interior budget allocation (Stage 7).

Responsibility (Feature 8): split a total interior budget (INR) across
categories, as amounts and percentages, and — when carpet area is given — as
cost per carpet square foot. Default or custom categories are supported.

Rules:
  * INR only. Any other or conflicting currency is rejected; nothing is
    converted. If no currency is given, INR is assumed and listed as such.
  * Default percentages are an ASSUMPTION (not a market standard) and sum to
    exactly 100%.
  * Custom percentages must sum to 100% (tiny float tolerance), be non-negative,
    and have unique, non-empty names.
  * Missing carpet area is reported as missing; per-sqft figures are skipped.
  * This is a planning split, not financial advice; no budget is called
    "right".

Reuses units.py, validation.py and property_area.py (for carpet-area
normalisation). Full precision is kept; rounding is left to display.
"""

from . import property_area
from . import validation as v

# Default split: an assumption, not a standard. Category names follow
# references/budget_categories.md; percentages sum to exactly 100.
DEFAULT_SPLIT = (
    ("furniture", 20.0),
    ("kitchen", 20.0),
    ("wardrobes", 12.0),
    ("lighting", 7.0),
    ("painting", 7.0),
    ("flooring", 15.0),
    ("decor", 6.0),
    ("contingency", 13.0),
)

_SUM_TOLERANCE = 1e-6
_CONTINGENCY_MIN = 5.0
_SINGLE_MAX = 50.0
_PLANNING_NOTE = (
    "This is a planning split, not financial advice. No single budget is "
    "'right'; adjust the categories and percentages to your own priorities."
)
SUPPORTED_CURRENCIES = ("INR",)


def _resolve_currency(candidates):
    """Return (currency, assumed). INR only; reject conflicts and others."""
    supplied = []
    for raw in candidates:
        if raw is None:
            continue
        if not isinstance(raw, str) or raw.strip() == "":
            raise v.ValidationError("Currency must be a non-empty code like 'INR'.")
        supplied.append(raw.strip().upper())
    distinct = set(supplied)
    if len(distinct) > 1:
        raise v.ValidationError(
            f"Conflicting currency fields: {sorted(distinct)}. Supply one currency."
        )
    assumed = len(distinct) == 0
    currency = "INR" if assumed else distinct.pop()
    if currency not in SUPPORTED_CURRENCIES:
        raise v.ValidationError(
            f"Only INR is supported; got '{currency}'. No currency conversion "
            "is performed."
        )
    return currency, assumed


def _parse_categories(categories):
    """Normalise categories input into a list of (name, percent) pairs."""
    if isinstance(categories, dict):
        raw_items = list(categories.items())
    elif isinstance(categories, list):
        raw_items = []
        for entry in categories:
            if isinstance(entry, dict):
                name = entry.get("name")
                percent = entry.get("percent", entry.get("pct"))
            elif isinstance(entry, (list, tuple)) and len(entry) == 2:
                name, percent = entry
            else:
                raise v.ValidationError(
                    "Each category must be a {name, percent} entry or (name, percent) pair."
                )
            raw_items.append((name, percent))
    else:
        raise v.ValidationError("Categories must be a mapping or a list.")

    parsed, seen = [], set()
    for name, percent in raw_items:
        clean = v.validate_non_empty_string(name, "category name")
        key = clean.lower()
        if key in seen:
            raise v.ValidationError(f"Duplicate category name '{clean}'.")
        seen.add(key)
        pct = v.validate_non_negative(percent, f"percentage for '{clean}'")
        parsed.append((clean, pct))
    if not parsed:
        raise v.ValidationError("At least one category is required.")

    total_pct = sum(p for _, p in parsed)
    if abs(total_pct - 100.0) > _SUM_TOLERANCE:
        raise v.ValidationError(
            f"Category percentages must sum to 100%. They sum to {total_pct:g}%."
        )
    return parsed


def allocate(total_budget, categories=None, carpet_area=None, currency=None):
    """Allocate an interior budget. See module docstring for the shape."""
    # --- Budget amount + currency -------------------------------------------
    if isinstance(total_budget, dict):
        amount = v.require_field(total_budget, "amount")
        budget_currency = total_budget.get("currency")
    else:
        amount, budget_currency = total_budget, None
    amount = v.validate_positive(amount, "total_budget")  # rejects zero/negative
    resolved_currency, currency_assumed = _resolve_currency([budget_currency, currency])

    assumptions, warnings = [], []
    if currency_assumed:
        assumptions.append("No currency supplied; amounts are assumed to be INR.")

    # --- Categories ----------------------------------------------------------
    if categories is None:
        split = list(DEFAULT_SPLIT)
        source = "default"
        assumptions.append(
            "Default split is an ASSUMPTION, not a market standard: "
            + ", ".join(f"{n} {int(p) if p.is_integer() else p}%" for n, p in split)
            + "."
        )
    else:
        split = _parse_categories(categories)
        source = "custom"

    # --- Carpet area (reuse property_area for normalisation) -----------------
    carpet_sqft = None
    if carpet_area is not None:
        pa_result = property_area.analyse_property({"carpet": carpet_area})
        carpet_sqft = pa_result["calculations"]["areas_sqft"]["carpet"]
    else:
        warnings.append(
            "Carpet area not provided; per-square-foot figures are skipped."
        )

    # --- Allocation (full precision) ----------------------------------------
    allocations, total_allocated = [], 0.0
    for name, pct in split:
        category_amount = amount * pct / 100.0
        total_allocated += category_amount
        allocations.append({
            "name": name,
            "percent": pct,
            "amount_inr": category_amount,
            "cost_per_carpet_sqft": (
                category_amount / carpet_sqft if carpet_sqft is not None else None
            ),
        })
        if pct > _SINGLE_MAX:
            warnings.append(
                f"'{name}' is {pct:g}% of the budget, above {_SINGLE_MAX:g}%."
            )
        if name.lower() == "contingency" and pct < _CONTINGENCY_MIN:
            warnings.append(
                f"Contingency is {pct:g}%, below the {_CONTINGENCY_MIN:g}% buffer "
                "commonly kept for overruns."
            )

    return {
        "facts": {
            "total_budget": amount,
            "currency": resolved_currency,
            "currency_assumed": currency_assumed,
            "carpet_area_sqft": carpet_sqft,
            "categories_source": source,
        },
        "calculations": {
            "allocations": allocations,
            "total_allocated_inr": total_allocated,
            "budget_per_carpet_sqft": (
                amount / carpet_sqft if carpet_sqft is not None else None
            ),
        },
        "assumptions": assumptions,
        "recommendations": [_PLANNING_NOTE],
        "warnings": warnings,
    }
