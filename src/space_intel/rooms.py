"""Room Space Intelligence (Stage 5).

Responsibility (Feature 5): analyse room dimensions. For one room it computes
floor area (sqft + sqm), perimeter, aspect ratio, and — when a height is given
— volume and gross wall area, then classifies the room's proportions with
documented, configurable heuristics. For several rooms it also totals floor
area and detects duplicate IDs.

Important distinctions and limits:
  * The floor area here is simply length x width of the room you entered. It is
    NOT the statutory property carpet area and must not be used as a legal/RERA
    figure.
  * Proportion classes (near-square / rectangular / elongated) are rule-of-thumb
    heuristics, not architectural standards.
  * Observations are about proportions only; they do not guarantee furniture
    fit, ventilation, accessibility or safety.

Reuses units.py and validation.py. Values are kept at full precision; results
are guarded against non-finite values.
"""

import math

from . import units
from . import validation as v

ROOM_TYPES = (
    "bedroom", "living room", "kitchen", "bathroom",
    "dining room", "study room", "other",
)
_TYPE_ALIASES = {
    "bed": "bedroom", "living": "living room", "livingroom": "living room",
    "dining": "dining room", "diningroom": "dining room",
    "study": "study room", "studyroom": "study room", "bath": "bathroom",
}

# Configurable proportion heuristics (aspect ratio = longer / shorter side).
PROPORTION_THRESHOLDS = {"near_square": 1.2, "rectangular": 1.6}


def _finite(x):
    return isinstance(x, (int, float)) and math.isfinite(x)


def _normalise_room_type(raw, assumptions):
    if raw is None:
        assumptions.append("No room type supplied; treated as 'other'.")
        return "other"
    text = v.validate_non_empty_string(raw, "room_type").lower().replace("_", " ")
    if text in ROOM_TYPES:
        return text
    if text in _TYPE_ALIASES:
        return _TYPE_ALIASES[text]
    assumptions.append(f"Unrecognised room type '{raw}'; treated as 'other'.")
    return "other"


def classify_proportion(aspect_ratio, thresholds=None):
    """Classify a >=1 aspect ratio as near-square / rectangular / elongated."""
    t = thresholds or PROPORTION_THRESHOLDS
    if aspect_ratio <= t["near_square"]:
        return "near-square"
    if aspect_ratio <= t["rectangular"]:
        return "rectangular"
    return "elongated"


_OBSERVATIONS = {
    "near-square": "Proportions are close to square, which tends to suit "
                   "flexible furniture layouts.",
    "rectangular": "A rectangular shape that commonly accommodates standard "
                   "furniture arrangements.",
    "elongated": "The room is long and narrow; usable layouts may be more "
                 "constrained along the short side.",
}
_LIMIT_NOTE = (
    "These are general observations about proportions only. They do not "
    "guarantee furniture fit, ventilation, accessibility or safety."
)
_AREA_NOTE = (
    "This floor area is length x width of the room you entered. It is NOT the "
    "statutory property carpet area and must not be used as a legal/RERA figure."
)


def analyse_room(room, thresholds=None):
    """Analyse a single room. See module docstring for input/output shape."""
    if not isinstance(room, dict):
        raise v.ValidationError("Room data must be provided as a set of fields.")

    assumptions, recommendations, warnings = [], [_AREA_NOTE], []

    unit = v.validate_unit(room.get("unit", "ft"), kind="length", field="unit")
    if room.get("unit") is None:
        assumptions.append("Assumed dimensions are in feet (default unit).")

    length = v.validate_positive(room.get("length"), "length")
    width = v.validate_positive(room.get("width"), "width")
    height = None
    if room.get("height") is not None:
        height = v.validate_positive(room["height"], "height")

    room_type = _normalise_room_type(room.get("room_type"), assumptions)
    name = room.get("name")
    if name is not None:
        name = v.validate_non_empty_string(name, "name")

    # --- Convert to canonical feet, keep full precision ----------------------
    length_ft = units.convert_length(length, unit, "ft")
    width_ft = units.convert_length(width, unit, "ft")
    height_ft = units.convert_length(height, unit, "ft") if height is not None else None

    floor_area_sqft = length_ft * width_ft
    if not _finite(floor_area_sqft):
        raise v.ValidationError("Room floor area is too large to compute.")

    perimeter_ft = 2 * (length_ft + width_ft)
    aspect_ratio = max(length_ft, width_ft) / min(length_ft, width_ft)
    proportion = classify_proportion(aspect_ratio, thresholds)

    calculations = {
        "length_ft": length_ft,
        "width_ft": width_ft,
        "floor_area_sqft": floor_area_sqft,
        "floor_area_sqm": units.convert_area(floor_area_sqft, "sqft", "sqm"),
        "perimeter_ft": perimeter_ft,
        "perimeter_m": units.convert_length(perimeter_ft, "ft", "m"),
        "aspect_ratio": aspect_ratio,
        "proportion_class": proportion,
    }

    if height_ft is not None:
        calculations["height_ft"] = height_ft
        volume_cuft = floor_area_sqft * height_ft
        wall_area_sqft = perimeter_ft * height_ft
        if _finite(volume_cuft):
            calculations["volume_cuft"] = volume_cuft
            calculations["volume_cum"] = volume_cuft * (units.FOOT_IN_METRES ** 3)
        else:
            warnings.append("Room volume was not finite; skipped.")
        if _finite(wall_area_sqft):
            calculations["gross_wall_area_sqft"] = wall_area_sqft
            calculations["gross_wall_area_sqm"] = units.convert_area(
                wall_area_sqft, "sqft", "sqm")
            warnings.append(
                "Gross wall area ignores doors, windows and openings."
            )
        else:
            warnings.append("Gross wall area was not finite; skipped.")

    recommendations.append(_OBSERVATIONS[proportion])
    recommendations.append(_LIMIT_NOTE)

    facts = {
        "id": room.get("id"),
        "name": name,
        "room_type": room_type,
        "length": length,
        "width": width,
        "height": height,
        "unit": unit,
    }
    return {
        "facts": facts,
        "calculations": calculations,
        "assumptions": assumptions,
        "recommendations": recommendations,
        "warnings": warnings,
    }


def analyse_rooms(rooms, thresholds=None):
    """Analyse several rooms and total their floor area. IDs must be unique."""
    if not isinstance(rooms, list):
        raise v.ValidationError("Rooms must be provided as a list.")
    if not rooms:
        raise v.ValidationError("At least one room is required.")

    results, warnings = [], []
    total_sqft = 0.0
    seen = set()
    for i, room in enumerate(rooms):
        if not isinstance(room, dict):
            raise v.ValidationError(f"Room at index {i} must be a set of fields.")
        rid = v.validate_non_empty_string(room.get("id"), "id")
        if rid in seen:
            raise v.ValidationError(f"Duplicate room ID '{rid}'.")
        seen.add(rid)
        try:
            analysed = analyse_room(room, thresholds)
        except v.ValidationError as exc:
            raise v.ValidationError(f"Room '{rid}': {exc}") from None
        results.append(analysed)
        total_sqft += analysed["calculations"]["floor_area_sqft"]
        for w in analysed["warnings"]:
            warnings.append(f"{rid}: {w}")

    return {
        "facts": {
            "room_count": len(results),
            "rooms": [
                {"id": r.get("id"), "name": r.get("name"),
                 "length": r.get("length"), "width": r.get("width"),
                 "height": r.get("height"), "unit": r.get("unit")}
                for r in rooms
            ],
        },
        "rooms": results,
        "calculations": {
            "room_count": len(results),
            "total_floor_area_sqft": total_sqft,
            "total_floor_area_sqm": units.convert_area(total_sqft, "sqft", "sqm"),
        },
        "assumptions": [],
        "recommendations": [_AREA_NOTE],
        "warnings": warnings,
    }
