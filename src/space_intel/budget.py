"""Interior budget allocation.

Responsibility (Feature 8): split a total interior budget across categories.
Supports the default set (furniture, kitchen, wardrobes, lighting, painting,
flooring, decor, contingency) and user-supplied custom categories. Reports
amounts, percentages and any leftover. Deterministic and explainable.

Planned — not yet implemented.
"""

DEFAULT_CATEGORIES = (
    "furniture",
    "kitchen",
    "wardrobes",
    "lighting",
    "painting",
    "flooring",
    "decor",
    "contingency",
)


def allocate(total_budget, categories=None):  # planned (Feature 8)
    raise NotImplementedError("Stage 7")
