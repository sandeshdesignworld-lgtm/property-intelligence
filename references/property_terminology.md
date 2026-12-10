# Property terminology (Indian residential)

Reference notes for the area modules (`property_area.py`). The four area types
below are kept as distinct fields; the code never equates them.

- **Carpet area** — usable floor area within walls (the space you can lay carpet
  on). The basis for price-per-sq-ft here.
- **Built-up area** — carpet area plus the thickness of internal/external walls
  and balconies.
- **Super built-up area** — built-up area plus a share of common spaces (lobby,
  stairs, etc.). Often used in advertising.
- **Advertised area** — whatever figure a listing quotes. Treated as its **own
  field**. Never assumed to equal super built-up area.

Units supported: square feet (sqft) and square metres (sqm).

> RERA context (to expand later): RERA emphasises carpet area for sale. Exact
> definitions can vary by state and builder; always rely on user-provided
> figures, not assumptions.
