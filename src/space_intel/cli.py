"""Command-line interface (Stage 8).

A thin argparse front-end over the existing modules. It parses flags (or a
``--input`` JSON file), calls the matching module function, and prints the
five-section result as readable text or, with ``--json``, as JSON.

Run it with::

    python -m space_intel.cli <command> ...

Subcommands: area, compare, room, furniture, budget. The CLI adds no analysis
logic of its own — all maths lives in the modules. Text output rounds floats to
2 places for display; ``--json`` preserves full precision. Expected input
errors print one line to stderr and exit non-zero (no tracebacks).
"""

import argparse
import json
import math
import sys

from . import __version__
from . import budget as budget_mod
from . import comparison
from . import data_loader as dl
from . import furniture as furniture_mod
from . import property_area
from . import rooms as rooms_mod
from . import validation as v

_SECTIONS = ("facts", "calculations", "assumptions", "recommendations", "warnings")


# --- Output rendering --------------------------------------------------------
def _round_display(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, float):
        return round(value, 2)
    if isinstance(value, dict):
        return {k: _round_display(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_round_display(v) for v in value]
    return value


def _finite_num(value):
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value))


def _strip_nulls(value):
    """Recursively drop dict keys whose value is null (None).

    Used only for the text ``facts`` section, so empty fields such as id and
    name are not shown. Falsey-but-present values (0, False, "") are kept.
    """
    if isinstance(value, dict):
        return {k: _strip_nulls(v) for k, v in value.items() if v is not None}
    if isinstance(value, list):
        return [_strip_nulls(v) for v in value]
    return value


def _summary_lines(result):
    """Build 2-4 plain-English headline lines from values that exist.

    Text output only (never the JSON). The result is dispatched by its shape
    (room, furniture, budget, compare or property area); lines whose inputs are
    missing are skipped, so this stays empty when there are no such figures.
    """
    calc = result.get("calculations")
    if not isinstance(calc, dict):
        return []
    if "proportion_class" in calc:
        return _summary_room(calc)
    if "total_floor_area_sqft" in calc:
        return _summary_rooms(calc)
    if "fits_in_any_orientation" in calc:
        return _summary_furniture_fit(calc)
    if "share_of_floor_pct" in calc:
        return _summary_furniture_total(result, calc)
    if "allocations" in calc:
        return _summary_budget(result, calc)
    if "property_count" in calc and "pair_count" in calc:
        return _summary_compare(result, calc)
    return _summary_area(calc)


def _summary_area(calc):
    lines = []
    ratios = calc.get("ratios") or {}
    for key, label in (("carpet_to_advertised", "advertised area"),
                       ("carpet_to_super_builtup", "super built-up area")):
        if _finite_num(ratios.get(key)):
            lines.append(f"Carpet area is about {ratios[key] * 100:.1f}% "
                         f"of {label}.")
            break

    pricing = calc.get("pricing") or {}
    ppsf = pricing.get("price_per_carpet_sqft")
    if isinstance(ppsf, dict) and _finite_num(ppsf.get("value")):
        lines.append(f"Price works out to about INR {ppsf['value']:,.0f} "
                     f"per carpet sq ft.")

    loading = calc.get("loading_percent") or {}
    for key, label in (("super_builtup_loading_pct", "super built-up"),
                       ("advertised_loading_pct", "advertised"),
                       ("builtup_loading_pct", "built-up")):
        entry = loading.get(key)
        if isinstance(entry, dict) and _finite_num(entry.get("value")):
            lines.append(
                f"You are paying for about {entry['value']:.1f}% more area "
                f"than carpet on the {label} figure (walls, balconies and "
                f"shared amenities, not wasted space)."
            )
            break

    return lines[:4]


def _summary_room(calc):
    lines = []
    area = calc.get("floor_area_sqft")
    area_m = calc.get("floor_area_sqm")
    cls = calc.get("proportion_class")
    if _finite_num(area):
        msg = f"Floor area is about {area:,.1f} sq ft"
        if _finite_num(area_m):
            msg += f" ({area_m:,.1f} sq m)"
        if isinstance(cls, str) and cls:
            msg += f"; the room is {cls} in proportion"
        lines.append(msg + ".")
    elif isinstance(cls, str) and cls:
        lines.append(f"The room is {cls} in proportion.")
    lines.append("This floor area is the room's length x width, not the "
                 "statutory property carpet area.")
    return lines[:4]


def _summary_rooms(calc):
    lines = []
    total = calc.get("total_floor_area_sqft")
    total_m = calc.get("total_floor_area_sqm")
    count = calc.get("room_count")
    if _finite_num(total):
        head = (f"{count} rooms total about {total:,.1f} sq ft"
                if _finite_num(count) else f"Rooms total about {total:,.1f} sq ft")
        if _finite_num(total_m):
            head += f" ({total_m:,.1f} sq m)"
        lines.append(head + ".")
        lines.append("These floor areas are length x width, not the statutory "
                     "property carpet area.")
    return lines[:4]


def _summary_furniture_fit(calc):
    lines = []
    orients = calc.get("orientations") or {}
    as_given = (orients.get("as_given") or {}).get("fits")
    rotated = (orients.get("rotated_90") or {}).get("fits")
    if as_given and rotated:
        lines.append("On this 2-D screen the item fits as given or rotated 90 degrees.")
    elif as_given:
        lines.append("On this 2-D screen the item fits as given.")
    elif rotated:
        lines.append("On this 2-D screen the item fits rotated 90 degrees only.")
    elif calc.get("fits_in_any_orientation") is False:
        lines.append("On this 2-D screen the item does not fit in either orientation.")
    if lines:
        lines.append("Screening only - doors, walkways and furniture swing are "
                     "not modelled.")
    return lines[:4]


def _summary_furniture_total(result, calc):
    lines = []
    total = calc.get("total_footprint_sqft")
    share = calc.get("share_of_floor_pct")
    threshold = (result.get("facts") or {}).get("threshold")  # fraction (0-1)
    if _finite_num(total) and _finite_num(share):
        msg = (f"Furniture totals about {total:,.1f} sq ft, roughly "
               f"{share:.1f}% of the floor")
        if _finite_num(threshold):
            rel = "above" if share > threshold * 100 else "within"
            msg += f" ({rel} the {threshold * 100:g}% screening threshold)"
        lines.append(msg + ".")
    return lines[:4]


def _summary_budget(result, calc):
    lines = []
    facts = result.get("facts") or {}
    total = facts.get("total_budget")
    per_sqft = calc.get("budget_per_carpet_sqft")
    if _finite_num(total):
        lines.append(f"Total interior budget INR {total:,.0f}.")
    if _finite_num(per_sqft):
        lines.append(f"That is about INR {per_sqft:,.0f} per carpet sq ft.")
    valid = [a for a in (calc.get("allocations") or [])
             if isinstance(a, dict) and _finite_num(a.get("percent"))]
    if valid:
        largest = max(valid, key=lambda a: a["percent"])
        amount = largest.get("amount_inr")
        tail = f" (INR {amount:,.0f})" if _finite_num(amount) else ""
        lines.append(f"Largest category: {largest.get('name')} at "
                     f"{largest['percent']:g}%{tail}.")
        conting = next((a for a in valid
                        if str(a.get("name", "")).lower() == "contingency"), None)
        if conting is not None:
            lines.append(f"Contingency is {conting['percent']:g}% of the budget.")
    return lines[:4]


def _summary_compare(result, calc):
    lines = []
    pc = calc.get("property_count")
    pairs = calc.get("pair_count")
    if _finite_num(pc):
        head = f"Comparing {pc} properties"
        if _finite_num(pairs):
            head += f" across {pairs} pairs"
        lines.append(head + ".")
    rankings = result.get("rankings") or {}
    winners = [r["id"] for r in (rankings.get("lowest_price_per_carpet_sqft") or [])
               if isinstance(r, dict) and r.get("rank") == 1]
    if winners:
        tie = " (tie)" if len(winners) > 1 else ""
        lines.append(f"Lowest price per carpet sq ft: {', '.join(winners)}{tie}.")
    prefs = result.get("preferences") or {}
    if prefs.get("applied"):
        matches = prefs.get("matches") or []
        lines.append(f"Match all applied preferences: {', '.join(matches)}."
                     if matches else "No property matches all applied preferences.")
    return lines[:4]


def _render_text(result):
    out = []
    summary = _summary_lines(result)
    if summary:
        out.append("=== SUMMARY ===")
        for line in summary:
            out.append(f"  - {line}")
        out.append("")
    for section in _SECTIONS:
        out.append(f"=== {section.upper()} ===")
        value = result.get(section)
        if section == "facts":
            value = _strip_nulls(value)  # text only: hide empty (null) fields
        if isinstance(value, list):
            if value:
                for item in value:
                    out.append(f"  - {item}" if isinstance(item, str)
                               else "  - " + json.dumps(_round_display(item)))
            else:
                out.append("  (none)")
        elif isinstance(value, dict):
            out.append(json.dumps(_round_display(value), indent=2))
        else:
            out.append(f"  {value}")
        out.append("")
    return "\n".join(out).rstrip() + "\n"


# --- Subcommand handlers (each returns a five-section result dict) -----------
def _cmd_area(a):
    if a.input:
        data = dl.read_json_file(a.input)
        if not isinstance(data, dict):
            raise v.ValidationError("area --input must be a JSON object.")
    else:
        data = {"unit": a.unit}
        for flag, key in (("carpet", "carpet"), ("builtup", "builtup"),
                          ("super_builtup", "super_builtup"),
                          ("advertised", "advertised")):
            if getattr(a, flag) is not None:
                data[key] = getattr(a, flag)
        if a.price is not None:
            data["price"] = a.price
        if a.currency is not None:
            data["currency"] = a.currency
    return property_area.analyse_property(data)


def _cmd_compare(a):
    props = dl.read_json_file(a.input) if a.input else dl.load_properties()
    if not isinstance(props, list):
        raise v.ValidationError("compare input must be a JSON list of properties.")
    prefs = {}
    if a.max_budget is not None:
        prefs["max_budget"] = a.max_budget
    if a.min_carpet is not None:
        prefs["min_carpet_sqft"] = a.min_carpet
    if a.bhk is not None:
        prefs["bhk"] = a.bhk
    return comparison.compare(props, prefs or None)


def _cmd_room(a):
    if a.input:
        data = dl.read_json_file(a.input)
        if isinstance(data, list):
            return rooms_mod.analyse_rooms(data)
        if isinstance(data, dict):
            return rooms_mod.analyse_room(data)
        raise v.ValidationError("room --input must be a JSON object or list.")
    room = {"length": a.length, "width": a.width, "unit": a.unit}
    if a.height is not None:
        room["height"] = a.height
    if a.name is not None:
        room["name"] = a.name
    if a.type is not None:
        room["room_type"] = a.type
    return rooms_mod.analyse_room(room)


def _cmd_furniture(a):
    if a.mode == "fit":
        item = {"length": a.item_length, "width": a.item_width}
        if a.item_unit is not None:
            item["unit"] = a.item_unit
        return furniture_mod.check_fit(item, a.room_length, a.room_width,
                                       a.unit, a.clearance)
    # total
    if a.input:
        items = dl.read_json_file(a.input)
    elif a.dataset:
        items = dl.load_furniture_catalog()
    else:
        raise v.ValidationError("furniture --mode total needs --input or --dataset.")
    if not isinstance(items, list):
        raise v.ValidationError("furniture total input must be a JSON list of items.")
    if a.floor_area is None:
        raise v.ValidationError("--floor-area (sq ft) is required for total mode.")
    threshold = (a.threshold if a.threshold is not None
                 else furniture_mod.DEFAULT_SHARE_THRESHOLD)
    return furniture_mod.total_footprint(items, a.floor_area, threshold)


def _cmd_budget(a):
    if a.input:
        data = dl.read_json_file(a.input)
        if not isinstance(data, dict):
            raise v.ValidationError("budget --input must be a JSON object.")
        return budget_mod.allocate(
            data.get("total_budget", data.get("total")),
            categories=data.get("categories"),
            carpet_area=data.get("carpet_area"),
            currency=data.get("currency"),
        )
    categories = None
    if a.categories is not None:
        try:
            categories = json.loads(a.categories)
        except json.JSONDecodeError as exc:
            raise v.ValidationError(f"--categories must be valid JSON: {exc}") from None
    return budget_mod.allocate(a.total, categories=categories,
                               carpet_area=a.carpet, currency=a.currency)


# --- Parser ------------------------------------------------------------------
def _build_parser():
    parser = argparse.ArgumentParser(
        prog="space_intel.cli",
        description="Property & Interior Space Intelligence (Indian residential, INR).",
    )
    parser.add_argument("--version", action="version",
                        version=f"space_intel {__version__}")
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--json", action="store_true",
                        help="Print the full result as JSON (full precision).")

    subparsers = parser.add_subparsers(dest="command", required=True)

    # area
    p = subparsers.add_parser(
        "area", parents=[common], help="Analyse one property's areas and price.",
        epilog="Example: python -m space_intel.cli area --carpet 650 --builtup 800 --price 8500000")
    p.add_argument("--carpet", type=float)
    p.add_argument("--builtup", type=float)
    p.add_argument("--super", dest="super_builtup", type=float)
    p.add_argument("--advertised", type=float)
    p.add_argument("--unit", default="sqft", help="Area unit (sqft or sqm). Default sqft.")
    p.add_argument("--price", type=float, help="Total price in INR.")
    p.add_argument("--currency", help="Currency code (INR only).")
    p.add_argument("--input", help="JSON file with a property object instead of flags.")
    p.set_defaults(func=_cmd_area)

    # compare
    p = subparsers.add_parser(
        "compare", parents=[common],
        help="Rank properties (bundled dataset or --input).",
        epilog="Example: python -m space_intel.cli compare --max-budget 9000000 --bhk 2BHK")
    p.add_argument("--input", help="JSON file with a list of properties. Omit to use the bundled dataset.")
    p.add_argument("--max-budget", dest="max_budget", type=float)
    p.add_argument("--min-carpet", dest="min_carpet", type=float, help="Minimum carpet area in sq ft.")
    p.add_argument("--bhk", help="Preferred configuration, e.g. 2BHK.")
    p.set_defaults(func=_cmd_compare)

    # room
    p = subparsers.add_parser(
        "room", parents=[common], help="Analyse a room's dimensions.",
        epilog="Example: python -m space_intel.cli room --length 12 --width 10 --unit ft --height 10")
    p.add_argument("--length", type=float)
    p.add_argument("--width", type=float)
    p.add_argument("--height", type=float)
    p.add_argument("--unit", default="ft", help="Length unit (ft, m or in). Default ft.")
    p.add_argument("--name")
    p.add_argument("--type", help="Room type, e.g. bedroom.")
    p.add_argument("--input", help="JSON file with a room object or list of rooms.")
    p.set_defaults(func=_cmd_room)

    # furniture
    p = subparsers.add_parser(
        "furniture", parents=[common],
        help="Furniture footprint totals or fit screening (screening only).",
        epilog="Example: python -m space_intel.cli furniture --mode fit "
               "--item-length 7 --item-width 3 --room-length 10 --room-width 8 --unit ft")
    p.add_argument("--mode", choices=("fit", "total"), required=True)
    p.add_argument("--item-length", dest="item_length", type=float)
    p.add_argument("--item-width", dest="item_width", type=float)
    p.add_argument("--item-unit", dest="item_unit")
    p.add_argument("--room-length", dest="room_length", type=float)
    p.add_argument("--room-width", dest="room_width", type=float)
    p.add_argument("--unit", default="ft", help="Length unit for room/clearance. Default ft.")
    p.add_argument("--clearance", type=float, help="Optional clearance per side.")
    p.add_argument("--input", help="JSON file with a list of items (total mode).")
    p.add_argument("--dataset", action="store_true", help="Use bundled furniture catalog (total mode).")
    p.add_argument("--floor-area", dest="floor_area", type=float, help="Room floor area in sq ft (total mode).")
    p.add_argument("--threshold", type=float, help="Share threshold fraction (default 0.40).")
    p.set_defaults(func=_cmd_furniture)

    # budget
    p = subparsers.add_parser(
        "budget", parents=[common], help="Allocate an interior budget (INR).",
        epilog="Example: python -m space_intel.cli budget --total 1000000 --carpet 500")
    p.add_argument("--total", type=float, help="Total interior budget in INR.")
    p.add_argument("--carpet", type=float, help="Carpet area in sq ft (for per-sqft figures).")
    p.add_argument("--currency", help="Currency code (INR only).")
    p.add_argument("--categories", help='Custom split as JSON, e.g. \'{"furniture":60,"decor":40}\'.')
    p.add_argument("--input", help="JSON file with total_budget/categories/carpet_area/currency.")
    p.set_defaults(func=_cmd_budget)

    return parser


def main(argv=None):
    """Entry point. Returns an exit code (0 ok, 2 on expected input errors)."""
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        result = args.func(args)
    except (v.ValidationError, dl.DataError, ValueError) as exc:
        sys.stderr.write(f"error: {exc}\n")
        return 2
    if args.json:
        sys.stdout.write(json.dumps(result, indent=2) + "\n")
    else:
        sys.stdout.write(_render_text(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
