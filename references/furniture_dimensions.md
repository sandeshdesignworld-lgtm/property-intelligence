# Furniture dimensions

Typical furniture sizes (Indian residential), used by the synthetic catalogue
in `src/space_intel/data/furniture_catalog.json` and the furniture module. All values are
**synthetic / illustrative**, not authoritative; users may override any item's
dimensions.

A sample of the 30 bundled items (length x width in feet):

| Item                | L x W (ft) |
|---------------------|------------|
| Single bed          | 6.25 x 3.0 |
| Queen bed           | 6.25 x 5.0 |
| King bed            | 6.6 x 6.0  |
| 3-seat sofa         | 7.0 x 3.0  |
| 4-seat dining table | 4.0 x 3.0  |
| 2-door wardrobe     | 3.0 x 2.0  |

Categories in the catalogue: bed, sofa, wardrobe, dining table, study table,
chair, cabinet, storage unit. Each record carries `"synthetic": true` and an
illustrative `price_inr`.
