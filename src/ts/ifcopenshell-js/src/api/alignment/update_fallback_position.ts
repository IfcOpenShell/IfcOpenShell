// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/update_fallback_position.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_placement from "../../util/placement.js";

export function updateFallbackPosition(file: ifcopenshell.File, lp: ifcopenshell.EntityInstance): any {
  if (!(lp.CartesianPosition)) {
    lp.CartesianPosition = file.create("IfcAxis2Placement3D", { Location: file.create("IfcCartesianPoint", [[0.0, 0.0, 0.0]]) });
  }
  const p = util_placement.getPlacement({ placement: lp });
  const x = Number((p.get([0, 3]) as number));
  const y = Number((p.get([1, 3]) as number));
  const z = Number((p.get([2, 3]) as number));
  const rx = Number((p.get([0, 0]) as number));
  const ry = Number((p.get([1, 0]) as number));
  const rz = Number((p.get([2, 0]) as number));
  const ax = Number((p.get([0, 2]) as number));
  const ay = Number((p.get([1, 2]) as number));
  const az = Number((p.get([2, 2]) as number));
  lp.CartesianPosition.Location.Coordinates = [x, y, z];
  if (!(lp.CartesianPosition.RefDirection)) {
    lp.CartesianPosition.RefDirection = file.create("IfcDirection", [[1.0, 0.0, 0.0]]);
  }
  if (!(lp.CartesianPosition.Axis)) {
    lp.CartesianPosition.Axis = file.create("IfcDirection", [[0.0, 0.0, 1.0]]);
  }
  lp.CartesianPosition.RefDirection.DirectionRatios = [rx, ry, rz];
  lp.CartesianPosition.Axis.DirectionRatios = [ax, ay, az];
  return null;
}
