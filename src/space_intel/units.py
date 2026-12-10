"""Unit handling and conversions.

Responsibility: convert between length units (feet, metres, inches) and area
units (square feet, square metres), normalise unit names, and round values for
display. Keeps conversion factors in one place so no other module hard-codes
them.

Rules:
  * Exact factors: 1 ft = 0.3048 m, 1 in = 0.0254 m, 1 sq ft = 0.09290304 sq m.
  * Full precision is kept internally; rounding happens only in round_display.
  * Length units and area units are never mixed in one conversion.

Pure, deterministic functions only. Standard library only.
"""

import math

# --- Exact conversion factors ------------------------------------------------
FOOT_IN_METRES = 0.3048
INCH_IN_METRES = 0.0254
SQFT_IN_SQM = 0.09290304

# --- Canonical units and aliases ---------------------------------------------
LENGTH_UNITS = ("ft", "m", "in")
AREA_UNITS = ("sqft", "sqm")

_LENGTH_TO_M = {"ft": FOOT_IN_METRES, "in": INCH_IN_METRES, "m": 1.0}
_AREA_TO_SQM = {"sqft": SQFT_IN_SQM, "sqm": 1.0}

_ALIASES = {
    # length
    "ft": "ft", "foot": "ft", "feet": "ft", "fts": "ft",
    "m": "m", "meter": "m", "metre": "m", "meters": "m", "metres": "m",
    "in": "in", "inch": "in", "inches": "in",
    # area
    "sqft": "sqft", "sq ft": "sqft", "sqfeet": "sqft",
    "square feet": "sqft", "square foot": "sqft", "ft2": "sqft", "sft": "sqft",
    "sqm": "sqm", "sq m": "sqm", "sqmetre": "sqm", "sqmetres": "sqm",
    "square metre": "sqm", "square metres": "sqm",
    "square meter": "sqm", "square meters": "sqm", "m2": "sqm",
}


def _as_number(value, name="value"):
    """Return value as float, rejecting booleans, NaN, infinity and non-numbers."""
    if isinstance(value, bool):
        raise ValueError(f"{name} must be a number, not true/false.")
    if not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a number. Got {type(value).__name__}.")
    try:
        number = float(value)
    except OverflowError:
        raise ValueError(f"{name} is too large to process.") from None
    if math.isnan(number):
        raise ValueError(f"{name} must be a real number, not NaN.")
    if math.isinf(number):
        raise ValueError(f"{name} cannot be infinity.")
    return number


def normalize_unit(unit):
    """Return the canonical unit name (e.g. 'feet' -> 'ft'). Raise on unsupported."""
    if not isinstance(unit, str):
        raise ValueError(f"Unit must be text. Got {type(unit).__name__}.")
    key = unit.strip().lower()
    if key in _ALIASES:
        return _ALIASES[key]
    supported = ", ".join(LENGTH_UNITS + AREA_UNITS)
    raise ValueError(f"Unsupported unit '{unit}'. Supported units: {supported}.")


def unit_kind(unit):
    """Return 'length' or 'area' for a unit name."""
    canonical = normalize_unit(unit)
    return "length" if canonical in _LENGTH_TO_M else "area"


# --- Direct length conversions -----------------------------------------------
def feet_to_metres(feet):
    return _as_number(feet, "feet") * FOOT_IN_METRES


def metres_to_feet(metres):
    return _as_number(metres, "metres") / FOOT_IN_METRES


def inches_to_feet(inches):
    return _as_number(inches, "inches") * INCH_IN_METRES / FOOT_IN_METRES


def feet_to_inches(feet):
    return _as_number(feet, "feet") * FOOT_IN_METRES / INCH_IN_METRES


# --- Direct area conversions -------------------------------------------------
def sqft_to_sqm(value):
    return _as_number(value, "area") * SQFT_IN_SQM


def sqm_to_sqft(value):
    return _as_number(value, "area") / SQFT_IN_SQM


# --- Generic conversions -----------------------------------------------------
def convert_length(value, from_unit, to_unit):
    """Convert a length between ft, m and in. Rejects area units."""
    v = _as_number(value, "value")
    f, t = normalize_unit(from_unit), normalize_unit(to_unit)
    if f not in _LENGTH_TO_M or t not in _LENGTH_TO_M:
        raise ValueError(
            "convert_length only handles length units (ft, m, in), "
            "not area units."
        )
    if f == t:
        return v
    return v * _LENGTH_TO_M[f] / _LENGTH_TO_M[t]


def convert_area(value, from_unit, to_unit):
    """Convert an area between sqft and sqm. Rejects length units."""
    v = _as_number(value, "value")
    f, t = normalize_unit(from_unit), normalize_unit(to_unit)
    if f not in _AREA_TO_SQM or t not in _AREA_TO_SQM:
        raise ValueError(
            "convert_area only handles area units (sqft, sqm), "
            "not length units."
        )
    if f == t:
        return v
    return v * _AREA_TO_SQM[f] / _AREA_TO_SQM[t]


# --- Display -----------------------------------------------------------------
def round_display(value, ndigits=2):
    """Round a value for display only. Internal maths keeps full precision."""
    return round(_as_number(value, "value"), ndigits)
