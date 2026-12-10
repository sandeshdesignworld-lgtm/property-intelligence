"""Furniture footprint and fit screening (Stage 6).

Responsibility (Features 6-7):
  * furniture_footprint - floor footprint of one item (sqft + sqm).
  * check_fit - 2-D screening of an item against a room, tried as given and
    rotated 90 degrees, reporting fit per orientation and leftover space.
  * total_footprint - sum several items' footprints and their share of a room's
    floor area, flagging a configurable threshold.

SCREENING ONLY. A "fits" result is a 2-D length/width comparison. It is never a
guarantee of physical fit: doors, windows, columns, beams, walkways and
furniture swing are NOT modelled. Every result says so.

Room floor area is the length x width you supply; it is NOT the statutory
property carpet area. The two are kept distinct.

Reuses units.py and validation.py. Full precision is kept; results are guarded
against non-finite values.
"""

import math

from . import units
from . import validation as v

DEFAULT_SHARE_THRESHOLD = 0.40  # 40%, an assumption (not a standard)

_SCREENING_NOTE = (
    "Screening only: this is a 2-D length/width check and does NOT guarantee "
    "physical fit. Doors, windows, columns, beams, walkways and furniture "
    "swing are not modelled."
)
_CARPET_NOTE = (
    "Room floor area here is length x width, not the statutory property carpet "
    "area."
)
_EPS = 1e-9


def _finite(x):
    return isinstance(x, (int, float)) and math.isfinite(x)


def _require_dim(value, name):
    """Validate a dimension; report a missing one rather than inventing it."""
    if value is None:
        raise v.ValidationError(f"{name} is required but was missing.")
    return v.validate_positive(value, name)


def _footprint_sqft(length, width, unit, who=""):
    length = _require_dim(length, who + "length")
    width = _require_dim(width, who + "width")
    canonical = v.validate_unit(unit, kind="length", field=(who + "unit").strip())
    length_ft = units.convert_length(length, canonical, "ft")
    width_ft = units.convert_length(width, canonical, "ft")
    area = length_ft * width_ft
    if not _finite(area):
        raise v.ValidationError(f"{who}footprint is too large to compute.")
    return length, width, canonical, length_ft, width_ft, area


def furniture_footprint(length, width, unit):
    """Footprint of one item in sqft and sqm (full precision)."""
    length, width, canonical, length_ft, width_ft, area = _footprint_sqft(
        length, width, unit)
    return {
        "facts": {"length": length, "width": width, "unit": canonical},
        "calculations": {
            "length_ft": length_ft,
            "width_ft": width_ft,
            "footprint_sqft": area,
            "footprint_sqm": units.convert_area(area, "sqft", "sqm"),
        },
        "assumptions": [],
        "recommendations": [],
        "warnings": [],
    }


def _orientation(room_l, room_w, item_l, item_w, clearance_ft):
    """Fit and per-dimension leftover for one orientation, including clearance."""
    need_l = item_l + 2 * clearance_ft
    need_w = item_w + 2 * clearance_ft
    return {
        "fits": (need_l <= room_l + _EPS) and (need_w <= room_w + _EPS),
        "leftover_length_ft": room_l - need_l,
        "leftover_width_ft": room_w - need_w,
    }


def check_fit(item, room_length, room_width, unit, clearance=None):
    """Screen one item against a room, as given and rotated 90 degrees.

    ``item`` is a dict with length/width (and optional unit/name/id). ``unit``
    is the unit of the room dimensions and the clearance. SCREENING ONLY.
    """
    if not isinstance(item, dict):
        raise v.ValidationError("Furniture item must be provided as a set of fields.")

    assumptions, recommendations, warnings = [], [], [_SCREENING_NOTE, _CARPET_NOTE]

    room_unit = v.validate_unit(unit, kind="length", field="unit")
    room_l = units.convert_length(_require_dim(room_length, "room_length"), room_unit, "ft")
    room_w = units.convert_length(_require_dim(room_width, "room_width"), room_unit, "ft")

    item_unit_raw = item.get("unit")
    if item_unit_raw is None:
        item_unit = room_unit
        assumptions.append(
            f"Assumed item dimensions use the same unit as the room ({room_unit})."
        )
    else:
        item_unit = v.validate_unit(item_unit_raw, kind="length", field="item unit")
    il, iw, _, item_l, item_w, footprint = _footprint_sqft(
        item.get("length"), item.get("width"), item_unit, who="item ")

    clearance_ft = 0.0
    if clearance is not None:
        clearance_val = v.validate_non_negative(clearance, "clearance")
        clearance_ft = units.convert_length(clearance_val, room_unit, "ft")
        assumptions.append(
            f"A clearance of {clearance_val} {room_unit} was required on each side."
        )

    as_given = _orientation(room_l, room_w, item_l, item_w, clearance_ft)
    rotated = _orientation(room_l, room_w, item_w, item_l, clearance_ft)
    fits_any = as_given["fits"] or rotated["fits"]

    if fits_any:
        orients = [n for n, o in (("as given", as_given), ("rotated 90", rotated)) if o["fits"]]
        recommendations.append(
            f"On this 2-D screen the item can be placed ({', '.join(orients)}). "
            "Confirm against doors, walkways and swing before relying on it."
        )
    else:
        recommendations.append(
            "On this 2-D screen the item does not fit in either orientation."
        )

    return {
        "facts": {
            "item": {"id": item.get("id"), "name": item.get("name"),
                     "length": il, "width": iw, "unit": item_unit},
            "room": {"length": room_length, "width": room_width, "unit": room_unit},
            "clearance": clearance,
        },
        "calculations": {
            "room_length_ft": room_l,
            "room_width_ft": room_w,
            "item_length_ft": item_l,
            "item_width_ft": item_w,
            "footprint_sqft": footprint,
            "footprint_sqm": units.convert_area(footprint, "sqft", "sqm"),
            "orientations": {"as_given": as_given, "rotated_90": rotated},
            "fits_in_any_orientation": fits_any,
        },
        "assumptions": assumptions,
        "recommendations": recommendations,
        "warnings": warnings,
    }


def total_footprint(items, room_floor_area, threshold=DEFAULT_SHARE_THRESHOLD):
    """Sum item footprints and their share of a room's floor area."""
    if not isinstance(items, list) or not items:
        raise v.ValidationError("Provide a non-empty list of furniture items.")

    threshold = v.validate_positive(threshold, "threshold")
    if threshold > 1:
        raise v.ValidationError("threshold must be a fraction between 0 and 1 (e.g. 0.40).")

    assumptions = [
        f"A furniture-to-floor share above {threshold * 100:g}% is flagged; this "
        "threshold is an assumption, not a standard.",
    ]
    warnings = [_SCREENING_NOTE, _CARPET_NOTE]

    # Room floor area: a number is taken as square feet; a dict may name a unit.
    if isinstance(room_floor_area, dict):
        value = v.require_field(room_floor_area, "value")
        area_unit_raw = room_floor_area.get("unit")
        area_unit = v.validate_unit(area_unit_raw or "sqft", kind="area",
                                    field="room_floor_area unit")
        room_sqft = units.convert_area(
            v.validate_positive(value, "room_floor_area"), area_unit, "sqft")
        if area_unit_raw is None:
            assumptions.append("Room floor area taken as square feet (no unit given).")
    else:
        room_sqft = v.validate_positive(room_floor_area, "room_floor_area")
        assumptions.append("Room floor area taken as square feet.")
    if not _finite(room_sqft):
        raise v.ValidationError("Room floor area is too large to compute.")

    per_item, total = [], 0.0
    for i, item in enumerate(items):
        if not isinstance(item, dict):
            raise v.ValidationError(f"Item at index {i} must be a set of fields.")
        unit = item.get("unit")
        if unit is None:
            unit = "ft"
            assumptions.append(f"Item {item.get('id', i)}: assumed feet (no unit given).")
        try:
            _, _, _, _, _, area = _footprint_sqft(
                item.get("length"), item.get("width"), unit, who="item ")
        except v.ValidationError as exc:
            raise v.ValidationError(f"Item '{item.get('id', i)}': {exc}") from None
        total += area
        per_item.append({"id": item.get("id"), "name": item.get("name"),
                         "footprint_sqft": area})

    share = total / room_sqft  # room_sqft validated positive
    if not _finite(share):
        raise v.ValidationError("Footprint share could not be computed.")
    if share > threshold:
        warnings.append(
            f"Furniture covers {share * 100:.1f}% of the floor, above the "
            f"{threshold * 100:g}% screening threshold; the room may feel crowded."
        )

    return {
        "facts": {"item_count": len(items), "room_floor_area_sqft": room_sqft,
                  "threshold": threshold},
        "calculations": {
            "total_footprint_sqft": total,
            "total_footprint_sqm": units.convert_area(total, "sqft", "sqm"),
            "share_of_floor_pct": share * 100,
            "per_item": per_item,
        },
        "assumptions": assumptions,
        "recommendations": [],
        "warnings": warnings,
    }
