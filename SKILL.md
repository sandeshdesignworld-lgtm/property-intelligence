---
name: property-interior-intelligence
description: >-
  Evaluate Indian residential properties and interior spaces. Analyses area
  types (carpet, built-up, super built-up, advertised), carpet-area ratios,
  price per carpet square foot, and compares properties. Analyses room
  dimensions, furniture footprints, screens furniture fit (screening only,
  never a guaranteed physical fit), and allocates interior budgets across
  default or custom categories. All maths is deterministic, explainable, and
  uses the Python standard library only. Use when a buyer, tenant, homeowner
  or interior designer asks about property area, space efficiency, pricing,
  room sizing, furniture suitability or interior budgeting.
---

# Property & Interior Space Intelligence

A skill for evaluating Indian residential real estate and interior spaces.
Every answer separates four things clearly:

- **Facts** — values the user provided.
- **Calculations** — deterministic maths derived from the facts.
- **Assumptions** — anything inferred because a fact was missing.
- **Recommendations** — AI suggestions, labelled as opinion, not fact.

## When to use

Use this skill when the request involves property area, carpet-area ratio,
price per carpet square foot, property comparison, room dimensions, furniture
footprint, furniture fit screening, or interior budget allocation.

## Workflow

1. **Collect inputs.** Ask for the area type(s) by name — carpet, built-up,
   super built-up, advertised — and the unit (sq ft or sq m). Never assume
   "advertised area" means super built-up area.
2. **Validate.** Check values are present, positive and in a known unit.
   Report missing fields instead of guessing.
3. **Pick the module** for the task (see `src/space_intel/`).
4. **Compute deterministically.** Same input always gives the same output.
5. **Report** results grouped as Facts / Calculations / Assumptions /
   Recommendations. For furniture fit, always include the caveat that
   screening does not guarantee physical fit.

## Scope (v1)

Indian residential market. Area types: carpet, built-up, super built-up,
advertised (kept as distinct fields). Units: square feet and square metres.

## Status

Stage 5 complete. **Implemented:** unit conversions (`units.py`), input
validation (`validation.py`), the property engine (`property_area.py`;
explicit currency honoured, conflicts/unsupported rejected), the dataset loader
(`data_loader.py`), the comparison engine (`comparison.py`), and room
intelligence (`rooms.py`): floor area (sqft/sqm), perimeter, aspect ratio,
optional volume and gross wall area, configurable proportion heuristics, and
multi-room totals — floor area is kept distinct from statutory carpet area.
Remaining modules (furniture, budget, CLI) are **planned** and still raise
`NotImplementedError`. See `README.md` for the roadmap.
