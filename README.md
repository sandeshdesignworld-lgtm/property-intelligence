# Property & Interior Space Intelligence

An open-source AI agent skill that helps property buyers, tenants, homeowners
and interior designers evaluate **Indian residential** properties and interior
spaces. It analyses property areas and pricing, room dimensions, furniture
footprints and interior budgets.

## Objective

Give clear, deterministic, explainable answers about:

- Property area analysis (carpet, built-up, super built-up, advertised)
- Carpet-area ratio
- Price per carpet square foot
- Property comparison
- Room dimension analysis
- Furniture footprint calculation
- Basic furniture **fit screening** (screening only)
- Interior budget allocation (default or custom categories)

## Principles

- **Standard library only.** No third-party packages, no paid APIs, no cloud
  services, no database.
- **Deterministic & explainable.** The same input always produces the same
  output, and every number can be traced to its formula.
- **Four-way labelling.** Every answer distinguishes user-provided **facts**,
  **calculations**, **assumptions**, and AI **recommendations**.
- **Honest about fit.** Furniture screening never guarantees physical fit. It
  will (when implemented) check individual dimensions, rotation and total
  footprint — area alone is not proof.
- **No silent guesses.** "Advertised area" is never assumed to equal super
  built-up area.

## Units

Supports both **square feet** and **square metres**. Room/furniture dimensions
are given in feet or metres; the chosen unit is carried through explicitly.

## Default interior budget categories

furniture, kitchen, wardrobes, lighting, painting, flooring, decor,
contingency. Custom categories are also supported.

## Project structure

```
property-interior-intelligence/
  SKILL.md                 Skill manifest and workflow
  README.md                This file
  .gitignore
  agents/
    openai.yaml            Agent metadata
  src/space_intel/         Source package (logic — currently stubs)
  references/              Domain reference notes
  data/                    Synthetic test data (added later)
  tests/                   Unit tests (added later)
```

## Development roadmap

| Stage | Scope | Status |
|------:|-------|--------|
| 0 | Project scaffold, docs, stubs | **done** |
| 1 | `units.py`, `validation.py` + tests | **done** |
| 2 | `property_area.py` (area, ratio, price) + tests | **done** |
| 3 | Synthetic datasets + `data_loader.py` + tests | **done** |
| 4 | `comparison.py` (rankings, diffs, preferences) + tests | **done** |
| 5 | `rooms.py` (area, perimeter, volume, proportions) + tests | **done** |
| 6 | `furniture.py` (footprint + fit screening) + tests | **done** |
| 7 | `budget.py` (allocation, per-sqft, warnings) + tests | **done** |
| 8 | `cli.py` entry point | planned |
| 9 | Docs polish + full test run | planned |

## Status

**Stage 7 complete.** Unit conversions, input validation, the property engine,
the dataset loader, the comparison engine, room intelligence, furniture
footprint/fit screening, and interior budget allocation are implemented and
tested. Bundled datasets (all fictional): 20 properties, 20 rooms, 30 furniture
items in `data/`. Only the CLI (`cli.py`) remains a stub that raises
`NotImplementedError`.

Run the tests from the project root:

```
python -m unittest discover -s tests
```
