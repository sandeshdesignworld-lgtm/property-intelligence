# Interior budget categories

Reference for the budget module (`budget.py`).

## Default categories and split

Used when the user supplies no categories. The split is an **assumption**, not
a market standard, and sums to exactly 100%:

| Category    | Default % |
|-------------|-----------|
| furniture   | 20 |
| kitchen     | 20 |
| wardrobes   | 12 |
| lighting    | 7 |
| painting    | 7 |
| flooring    | 15 |
| decor       | 6 |
| contingency | 13 |

## Behaviour

- No categories given → use the default split above (labelled as an assumption).
- Custom categories given (dict `{name: percent}` or a list of `{name, percent}`)
  → use them. Rejected if they do not sum to 100% (tolerance 1e-6), if any
  percentage is negative, or if a name is empty or duplicated.
- Output per category: INR amount, percentage, and — when carpet area is given —
  cost per carpet square foot; plus the total allocated and overall per-sqft.
- INR only. Missing carpet area is reported, not invented.

## Warning thresholds (assumptions, not standards)

- Contingency below 5% is flagged.
- Any single category above 50% is flagged.
