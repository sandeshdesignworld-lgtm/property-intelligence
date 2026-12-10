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
Deterministic, explainable, INR-only, Python standard library only.

Every result separates five sections. Present them in this order and keep them
distinct — never move a figure into the wrong one:

- **facts** — exactly what the user provided (echo, do not alter).
- **calculations** — maths derived from the facts.
- **assumptions** — anything inferred (a default unit, assumed INR, a default
  budget split, a proportion threshold).
- **recommendations** — opinions/observations, clearly non-binding.
- **warnings** — data to review (inconsistent areas, crowded layouts, caveats).

When showing numbers to a person, round for display (2 decimals is fine); keep
full precision when passing results onward. The modules already round nothing —
rounding is yours to apply at the surface.

## When to use which module / command

Each module returns the five-section dict; the CLI command wraps it.

- **Property areas / ratio / price** → `property_area.analyse_property(data)`
  or `cli area`. Inputs: any of carpet / builtup / super_builtup / advertised
  (number or `{value, unit}`), optional `unit` (sqft|sqm, default sqft),
  optional `price` (number or `{amount, currency}`) and/or `currency`.
- **Compare properties** → `comparison.compare(properties, preferences=None)`
  or `cli compare`. Inputs: a list of >= 2 property records (same shape as
  above, each with a unique `id`, optional `config`/BHK). Optional preferences:
  `max_budget`, `min_carpet_sqft`, `bhk`. Use the bundled dataset when the user
  has none of their own.
- **Room dimensions** → `rooms.analyse_room(room)` /
  `rooms.analyse_rooms(list)` or `cli room`. Inputs: `length`, `width`,
  optional `height`, `unit` (ft|m|in, default ft), optional `room_type`,
  `name`; for several rooms each needs a unique `id`.
- **Furniture footprint / fit** → `furniture.furniture_footprint(...)`,
  `furniture.check_fit(item, room_length, room_width, unit, clearance=None)`,
  `furniture.total_footprint(items, room_floor_area, threshold=0.40)` or
  `cli furniture --mode fit|total`. Dimensions reject zero/negative/non-finite.
- **Interior budget** → `budget.allocate(total, categories=None,
  carpet_area=None, currency=None)` or `cli budget`. Default split (8
  categories) is used when none is given; custom percentages must sum to 100%.

## What the skill must never claim

- Never call a furniture result a guaranteed fit. It is a 2-D screen; doors,
  windows, columns, beams, walkways and swing are not modelled. Always surface
  that caveat.
- Never equate the computed room floor area with statutory/RERA carpet area.
- Never assume advertised area equals super built-up area.
- Never describe non-carpet area as "wasted" space.
- Never declare an overall "best" property or a single "right" budget.
- Never invent a missing value or silently convert a currency.

## Must refuse or flag

- **Non-INR or conflicting currency** → refuse (the modules raise); tell the
  user only INR is supported and nothing was converted.
- **Guaranteed-fit phrasing** → refuse; report screening results with the
  caveat instead.
- **"Which is the best property?"** → do not answer with one verdict; present
  the per-metric rankings and let the user weigh them.
- **Missing inputs** → report them as missing; never fill with zero or a guess.
- **Default budget percentages / proportion thresholds** → present as
  assumptions, not standards.

## Status

Version 1 complete: all eight feature modules and the CLI are implemented and
tested. See `README.md` for usage and the roadmap.
