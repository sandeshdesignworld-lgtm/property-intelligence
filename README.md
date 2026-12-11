# Property & Interior Space Intelligence

An open-source, offline tool that helps property buyers, tenants, homeowners
and interior designers reason about **Indian residential** properties and
interior spaces. It turns the numbers you already have — areas, prices, room
dimensions, furniture sizes, a budget — into clear, explainable figures.

Every answer is split into five sections so you always know where a number came
from: **facts** (what you provided), **calculations** (maths derived from them),
**assumptions** (anything inferred, e.g. a default unit), **recommendations**
(opinions, clearly labelled), and **warnings** (things to review).

## What it is

- A deterministic calculator and screener: the same input always gives the same
  output, and every number traces back to a formula.
- Eight features: property area analysis, carpet-area ratios, price per carpet
  square foot, property comparison, room dimensions, furniture footprint,
  furniture **fit screening**, and interior budget allocation.
- Usable from the command line or as a small Python package.

## What it is **not**

- Not legal or statutory advice. "Carpet area" here is whatever you enter — not
  a verified RERA/statutory figure.
- Not a guarantee that furniture will physically fit (see *fit screening* below).
- Not a valuation, a market benchmark, or a verdict on the "best" property.
- Not a currency converter. It works in **INR only**.

## Requirements

- **Python**, standard library only. No third-party packages, no paid APIs,
  no internet, no database. Nothing to install. Tested on Python 3.12 and
  3.15; the code uses no features newer than 3.8, so it should work on 3.8+
  (not yet verified below 3.12).

## Installing it (optional)

Nothing needs installing to run the tool (see *Running it* below). To put a
`space-intel` command on your PATH, install the package from the project root:

```
pip install .
```

and then run it from anywhere:

```
space-intel <command> ...
```

Use `pip install -e .` for an editable (development) install. Installing pulls
in **no third-party dependencies** — it only wires up the command. The bundled
synthetic datasets ship inside the package, so the dataset shortcuts (`compare`
with no `--input`, and `furniture --dataset`) work from any install.

### Windows note

If `space-intel` is not recognised after `pip install .` (pip warns that the
`Scripts` folder is not on your PATH), you have two easy options.

Either run the tool through the module instead — this never depends on PATH:

```
python -m space_intel.cli <command> ...
```

Or install inside a virtual environment, whose `Scripts` folder is on PATH
while the environment is active. In PowerShell, from the project root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install .
space-intel --version
```

If activation fails with *"running scripts is disabled on this system"*, allow
scripts for the current session only (a one-time fix, reset when the window
closes) and then activate again:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

## Running it

Without installing, from the project root:

```
python -m space_intel.cli <command> ...
```

(If `space_intel` is not found, put the source on the path first:
`set PYTHONPATH=src` on Windows, or `export PYTHONPATH=src` on macOS/Linux.)

After `pip install .`, the same commands are available as `space-intel <command> ...`.

Default output is readable text with the five sections (and, when the result
has headline figures such as price per carpet sq ft or a loading percentage, a
short plain-English **SUMMARY** at the very top). Add `--json` for the
full-precision JSON (the SUMMARY is text-only and never appears in JSON). Every
subcommand has `--help` with an example, and `--version` prints the version.

### Worked examples

The blocks below show the real commands and their output, **abridged**: the
verbose `facts` sections and some empty sections are trimmed, and the budget
allocations are reformatted into a table for readability. Run any command with
`--json` to see the complete, unabridged result.

**1. Property area analysis**

```
python -m space_intel.cli area --carpet 650 --builtup 800 --super 950 --advertised 950 --price 8500000
```
```
=== SUMMARY ===
  - Carpet area is about 68.4% of advertised area.
  - Price works out to about INR 13,077 per carpet sq ft.
  - You are paying for about 46.2% more area than carpet on the super built-up figure (walls, balconies and shared amenities, not wasted space).
=== CALCULATIONS ===
{
  "areas_sqft": { "carpet": 650.0, "builtup": 800.0, "super_builtup": 950.0, "advertised": 950.0 },
  "areas_sqm": { "carpet": 60.39, "builtup": 74.32, "super_builtup": 88.26, "advertised": 88.26 },
  "ratios": { "carpet_to_builtup": 0.81, "carpet_to_super_builtup": 0.68, "carpet_to_advertised": 0.68 },
  "loading_percent": {
    "builtup_loading_pct":       { "value": 23.08, "basis": "extra area paid for beyond carpet, as a percentage of carpet" },
    "super_builtup_loading_pct": { "value": 46.15, "basis": "extra area paid for beyond carpet, as a percentage of carpet" },
    "advertised_loading_pct":    { "value": 46.15, "basis": "extra area paid for beyond carpet, as a percentage of carpet" }
  },
  "pricing": {
    "price_per_carpet_sqft": { "value": 13076.92, "basis": "INR per carpet sq ft" },
    "price_per_carpet_sqm":  { "value": 140758.83, "basis": "INR per carpet sq m" },
    "price_per_advertised_sqft": { "value": 8947.37, "basis": "INR per advertised sq ft" }
  }
}
=== ASSUMPTIONS ===
  - Assumed the price currency is INR (none supplied).
  - Advertised area is treated as a distinct figure and is NOT assumed to equal super built-up area.
=== RECOMMENDATIONS ===
  - 'Carpet area' can be a statutory/legal term whose definition may differ from the clear internal
    room floor area and may vary by jurisdiction. Verify the definition with an authoritative source
    before relying on the figure or signing an agreement. This tool uses only the figures you supplied
    and does not assert statutory definitions or market benchmarks.
  - ... (further recommendations trimmed)
=== WARNINGS ===
  (none)
```
(The full `facts` and area-difference sections are also printed; trimmed here
for brevity.)

**2. Compare properties** — against the bundled dataset, or your own
`--input file.json` (a JSON list of property objects):

```
python -m space_intel.cli compare --input props3.json --max-budget 9000000 --bhk 2BHK
```
```
=== CALCULATIONS ===
{ "property_count": 3, "pair_count": 3 }
=== RECOMMENDATIONS ===
  - Lowest price per carpet sq ft: PROP-C. This is one dimension only, not an overall 'best' verdict.
  - Largest carpet area: PROP-B.
  - Each ranking covers a single metric and a single area basis. Weigh price, carpet area, ratios
    and your own preferences together; the cheapest property is not automatically the best choice.
  - 2 of 3 properties match all applied preferences.
```
(`facts`/`calculations` also carry per-basis rankings and pairwise differences.)

**3. Room analysis**

```
python -m space_intel.cli room --length 12 --width 10 --unit ft --height 10 --type bedroom
```
```
=== CALCULATIONS ===
{
  "floor_area_sqft": 120.0, "floor_area_sqm": 11.15,
  "perimeter_ft": 44.0, "aspect_ratio": 1.2, "proportion_class": "near-square",
  "volume_cuft": 1200.0, "gross_wall_area_sqft": 440.0
}
=== RECOMMENDATIONS ===
  - This floor area is length x width of the room you entered. It is NOT the statutory property
    carpet area and must not be used as a legal/RERA figure.
  - Proportions are close to square, which tends to suit flexible furniture layouts.
  - These are general observations about proportions only. They do not guarantee furniture fit,
    ventilation, accessibility or safety.
=== WARNINGS ===
  - Gross wall area ignores doors, windows and openings.
```

**4. Furniture fit screening** — tried as given and rotated 90°:

```
python -m space_intel.cli furniture --mode fit --item-length 7 --item-width 3 \
    --room-length 10 --room-width 8 --unit ft --clearance 1
```
```
=== CALCULATIONS ===
{
  "footprint_sqft": 21.0,
  "orientations": {
    "as_given":   { "fits": true,  "leftover_length_ft": 1.0, "leftover_width_ft": 3.0 },
    "rotated_90": { "fits": false, "leftover_length_ft": 5.0, "leftover_width_ft": -1.0 }
  },
  "fits_in_any_orientation": true
}
=== WARNINGS ===
  - Screening only: this is a 2-D length/width check and does NOT guarantee physical fit. Doors,
    windows, columns, beams, walkways and furniture swing are not modelled.
  - Room floor area here is length x width, not the statutory property carpet area.
```
(`furniture --mode total` sums items' footprints and their share of a floor
area; use `--input items.json` or `--dataset`, plus `--floor-area`.)

**5. Interior budget allocation**

```
python -m space_intel.cli budget --total 1000000 --carpet 500
```
```
=== CALCULATIONS ===
  allocations (name, %, INR, INR/carpet sqft):
    furniture   20%  200000  400     kitchen     20%  200000  400
    wardrobes   12%  120000  240     lighting     7%   70000  140
    painting     7%   70000  140     flooring    15%  150000  300
    decor        6%   60000  120     contingency 13%  130000  260
  total_allocated_inr: 1000000.0   budget_per_carpet_sqft: 2000.0
=== ASSUMPTIONS ===
  - No currency supplied; amounts are assumed to be INR.
  - Default split is an ASSUMPTION, not a market standard: furniture 20%, kitchen 20%,
    wardrobes 12%, lighting 7%, painting 7%, flooring 15%, decor 6%, contingency 13%.
=== RECOMMENDATIONS ===
  - This is a planning split, not financial advice. No single budget is 'right'; adjust the
    categories and percentages to your own priorities.
```

## Project structure

```
property-interior-intelligence/
  SKILL.md                 Guidance for an AI agent using this skill
  README.md                This file
  LICENSE                  MIT
  pyproject.toml           Packaging metadata (pip install, console script)
  agents/openai.yaml       Agent metadata (mirrors SKILL.md)
  src/space_intel/
    units.py               ft/m/in and sqft/sqm conversions, display rounding
    validation.py          Reusable input checks + ValidationError
    data_loader.py         Loads bundled datasets; traversal-safe JSON reader
    property_area.py       Area analysis, carpet ratios, price per sq ft
    comparison.py          Rankings, differences, preference matching
    rooms.py               Floor area, perimeter, volume, proportions
    furniture.py           Footprint + rotation-aware fit screening
    budget.py              Interior budget allocation
    cli.py                 argparse command-line interface
    data/                  Bundled synthetic datasets (all fictional)
  references/              Domain notes (terminology, rules, dimensions, budget)
  tests/                   unittest suite
```

## Bundled synthetic datasets

All records are **fictional** and for testing/demos only — no real listings or
people:

- `src/space_intel/data/sample_properties.json` — 20 properties (1–4 BHK, in
  sqft and sqm, including a few intentionally incomplete-but-valid records).
- `src/space_intel/data/sample_rooms.json` — 20 rooms across the six room
  types, in feet and metres.
- `src/space_intel/data/furniture_catalog.json` — 30 furniture items across
  eight categories, each flagged `"synthetic": true`, with illustrative prices.

## Running the tests

```
python -m unittest discover -s tests
```

The suite is standard-library `unittest` and runs offline.

## Key principles

- **No invented values.** Missing inputs are reported, never replaced with zero
  or guessed.
- **INR only.** Other or conflicting currencies are rejected; no silent
  conversion. A missing currency is assumed INR and labelled as an assumption.
- **Advertised area is never assumed to equal super built-up area** — the four
  area types are distinct fields.
- **Non-carpet area is never called "wasted."** The difference between carpet
  and larger measures is walls, balconies and shared amenities.
- **Room floor area is not statutory carpet area.** It is simply length × width
  of what you entered.
- **Furniture fit is screening only.** A "fits" result is a 2-D check and never
  a guarantee; doors, windows, columns, beams, walkways and swing are not
  modelled.
- **Default budget percentages are assumptions**, not market standards.
- **Full precision kept; rounding is for display only** (text output rounds to
  2 places; `--json` is full precision).

## Development roadmap

| Stage | Scope | Status |
|------:|-------|--------|
| 0 | Project scaffold and docs | **done** |
| 1 | `units.py`, `validation.py` + tests | **done** |
| 2 | `property_area.py` (area, ratio, price) + tests | **done** |
| 3 | Synthetic datasets + `data_loader.py` + tests | **done** |
| 4 | `comparison.py` (rankings, diffs, preferences) + tests | **done** |
| 5 | `rooms.py` (area, perimeter, volume, proportions) + tests | **done** |
| 6 | `furniture.py` (footprint + fit screening) + tests | **done** |
| 7 | `budget.py` (allocation, per-sqft, warnings) + tests | **done** |
| 8 | `cli.py` (argparse entry point) + tests | **done** |
| 9 | Docs polish + full test run | **done** |

## Status

**Version 1 complete.** All eight feature modules and the CLI are implemented
and tested, standard library only.

## License

Released under the MIT License — see [`LICENSE`](LICENSE).
