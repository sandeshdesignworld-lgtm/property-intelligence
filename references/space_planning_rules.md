# Space planning rules

Reference notes for the room and furniture modules. All figures are rules of
thumb, not standards or guarantees.

## Room proportions (`rooms.py`)

Aspect ratio = longer side / shorter side (>= 1). Configurable thresholds
(`PROPORTION_THRESHOLDS`, an assumption):

- aspect <= 1.2 → near-square
- aspect <= 1.6 → rectangular
- otherwise → elongated

These classes describe shape only; they do not imply any standard.

## Furniture fit screening (`furniture.py`)

Implemented and **screening only** — a 2-D length/width check that does NOT
guarantee physical fit. Doors, windows, columns, beams, walkways, room shape,
height and furniture swing are not modelled.

- `check_fit` tries the item as given and rotated 90 degrees, reporting fit and
  per-dimension leftover for each orientation.
- Optional clearance is applied on each side and, when used, listed as an
  assumption.
- `total_footprint` sums item footprints and their share of the room floor
  area; a share above the default **40%** threshold is flagged (the threshold
  is configurable and an assumption).

Room floor area is length x width of the supplied room; it is not statutory
carpet area.
