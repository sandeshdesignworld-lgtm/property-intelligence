"""Furniture footprint and fit screening.

Responsibility (Features 6-7):
  - Footprint: compute each item's floor footprint and the total.
  - Fit screening: compare furniture against a room. When implemented this will
    check individual item dimensions, allow rotation, and compare total
    footprint with room area minus clearance.

IMPORTANT: screening is a 2-D area/dimension heuristic. It does NOT account for
doors, windows, walkways, room shape or 3-D constraints, and must NEVER report a
guaranteed physical fit. Output is always a graded verdict with reasons and
caveats.

Planned — not yet implemented.
"""


def footprint(items):  # planned (Feature 6)
    raise NotImplementedError("Stage 6")


def screen_fit(room, items, clearance):  # planned (Feature 7, screening only)
    raise NotImplementedError("Stage 6")
