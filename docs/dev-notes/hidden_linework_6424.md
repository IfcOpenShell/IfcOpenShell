<!-- This file was generated with the assistance of an AI coding tool. -->

# Hidden linework in drawings (issue #6424)

Branch: `hidden_linework_6424`, from `v0.9.0`. Builds on Petru Conduraru's
https://github.com/IfcOpenShell/IfcOpenShell/pull/8801 (targets `v0.8.0`).

## Problem

An element entirely behind another, such as a beam under a slab or a footing below grade, is absent
from a drawing, not drawn hidden. The prefilter drops it before hidden-line removal, and the
serializer only read back OCCT's visible compounds.

## Design

- **C++ (Petru's, ported):** `svg-render-hidden-edges` also extracts `HCompound` /
  `OutLineHCompound` and writes them as `<path class="hidden …">` in the element's projection group,
  before its visible paths. Prefiltering is off while it is on.
- **`EPset_Drawing.HiddenLinework`:** a selector query, edited in the Element Filters panel beside
  Include and Exclude. Empty means off. It replaces #8801's `RenderHidden` boolean: drawing every
  element's hidden lines was ~9x the paths on AC20-FZK-Haus, and in practice hidden lines are wanted
  for particular things (footings, overhead beams, foundations behind grade).
- **Only edges hidden by *other* elements.** OCCT reports hidden edges without saying what hid them.
  `HLRBRep_Algo` has `Hide(i)` / `Hide(i, j)`, but Bonsai uses `HLRBRep_PolyAlgo`, which has no
  per-shape control. So Bonsai draws the matched elements again on their own and subtracts what
  each hides of itself (shapely, flat-capped 0.05 mm mask) from what it hides in the whole drawing.
  Elements whose projected bounding boxes don't overlap can't hide each other, so they share one pass.
  The camera element is written in that pass too: with a scale and size, the serializer's frame
  comes from the camera (`offset_2d_`), not the content's bounds, so coordinates match.
- **Styling:** hidden paths keep their element classes, so `.IfcFooting .hidden` etc. work.
  `default.css` dashes `path.hidden` (`fill: none` is needed, `.projection` fills white).
- **Fill modes:** SHAPELY skips hidden paths when building surfaces. SVGFILL would split cells
  on them and then replaces the projection groups, so hidden paths are set aside and restored just
  above the cell group.

## Left out of the port

- #8801's `serialiser.ready()` call: v0.9.0 reads `svg-*` settings in the constructor.
- #8801's `RenderHidden` property, UI toggle and tests (replaced by the query).

## Known costs and limits

- Prefiltering is off for the whole drawing whenever the query matches anything. A follow-up could
  turn it off only for the matched elements (needs the GlobalIds passed to C++).
- Objects over `profile-threshold` (10,000 edges) are drawn as wireframe, with no hidden lines.
- Only elements between the camera's clip start and end are drawn, so footings on a plan need a
  deep enough clip end.
- Arcs (`A` path commands, only when not polygonal) are not subtracted; they keep all hidden edges.

## Testing

- Unit tests for the `tool.Drawing` helpers pass headless (`test/tool/test_drawing.py`).
- **Not yet run end to end:** this needs an ifcopenshell build containing the C++ commit. To check:
  - [ ] Beam under a slab, plan, `HiddenLinework = IfcBeam`: beam dashed, slab unchanged.
  - [ ] Same, query empty: output identical to before.
  - [ ] Stair under a slab: the stair's own back edges are not drawn.
  - [ ] Footings behind terrain on an elevation.
  - [ ] Linked model element matched by the query.
  - [ ] Fill modes NONE, SHAPELY and SVGFILL; cut modes BISECT and OPENCASCADE.
  - [ ] Drawing time with and without a query on a large model.
