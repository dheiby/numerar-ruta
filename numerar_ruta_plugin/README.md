# Numerar Ruta

QGIS plugin that sequentially numbers points along a route line based on
spatial order, not feature ID order.

A toolbar button opens a modal dialog where the user picks a points layer,
a numeric field, and a route line; the plugin projects each point onto the
line, sorts by distance along the line, and writes the sequence number to
the chosen field. Points sharing the same location share the same number,
and a junction point that is already numbered (start of a new segment that
ends a previous one) is preserved so consecutive route segments chain
without gaps.

## Use case

Designed for utility / infrastructure inventories captured as point
features (poles, luminaires, valves, manholes, signs) where the asset
numbering must follow the physical route order, not the capture order
recorded in the feature ID. Typical workflows:

- Lighting poles along a street, numbered from one end to the other.
- Manholes along a sewer run.
- Signs along a road.

Captured points are often out of order (additions, re-surveys, GPS
duplicates) so numbering by `fid` produces wrong sequences. This plugin
solves that by using the route geometry as the source of truth for order.

## How it works

1. Draw or load a line that represents the route (one feature per
   segment).
2. Make sure the points layer has a numeric field to receive the order
   number.
3. Click the **Numerar Ruta** toolbar button.
4. In the dialog choose:
   - Points layer
   - Field to number (must be of integer type)
   - Line layer (the selected feature is used; if none, the first one)
   - Tolerance in metres (max distance from a point to the line to be
     considered "on the route")
   - Start number
   - Whether to skip points that already have a value
5. Click **Number**. A summary appears: how many points were found on
   the line, how many were written, and the last number assigned.

For multi-segment routes draw each segment as a separate line feature,
ending one where the next begins. Process them one by one selecting
each segment; the junction point keeps its number and the next segment
continues the sequence.

## Requirements

- QGIS 3.0 or newer.
- The points and line layers must share a CRS for which distance
  measurement makes sense (geographic CRS such as EPSG:4326 or any
  projected CRS).
- The field chosen for numbering must be of integer type.
- No external Python dependencies.

## Differences from similar tools

- Field calculator with `$id` or `row_number()`: number by feature
  order, not spatial order. Wrong for non-sequentially-captured assets.
- Sorting by an attribute (e.g. "ENTRADA SUR", "GRUPO 12") and then
  numbering: requires the attribute to encode order, which is rarely
  the case in real inventories.
- Processing tools that snap points to lines: do snapping but do not
  produce ordered numbering with junction-aware continuation.

This plugin uses `lineLocatePoint` so the sort works on curved routes
and correctly places points that were captured later (inserted in the
middle of the original sequence).

## License

GPL-3.0 (see the `LICENSE` file).

## Author

Dheiby Paz — ing.dheiby.paz@gmail.com

## Source code

https://github.com/dheiby/numerar-ruta

## Issues

https://github.com/dheiby/numerar-ruta/issues
