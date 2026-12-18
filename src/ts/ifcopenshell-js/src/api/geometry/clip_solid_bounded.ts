// Transpiled from src/ifcopenshell-python/ifcopenshell/api/geometry/clip_solid_bounded.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { addPset } from "../../api/pset/add_pset.js";
import { editPset } from "../../api/pset/edit_pset.js";
import * as np from "numpy-ts";
import { getPset } from "../../util/element.js";
import { ShapeBuilder } from "../../util/shape_builder.js";
import { calculateUnitScale } from "../../util/unit.js";

export function clipSolidBounded(file: ifcopenshell.File, item: ifcopenshell.EntityInstance, location: Array<number>, normal: Array<number>, boundaryPoints: Array<Array<number>>, options: { boundaryPosition?: Array<number>; element?: ifcopenshell.EntityInstance | null; } = {}): ifcopenshell.EntityInstance {
  let { boundaryPosition = [0.0, 0.0, 0.0], element = null, } = options;
  let arbitraryVector: any, data: any, pset: any;
  const unitScale = calculateUnitScale(file);
  const builder = new ShapeBuilder(file);
  const normalArr = np.asarray(normal);
  if ((np.allclose(normalArr, np.asarray([0.0, 0.0, 1.0]), undefined, 0.01) || np.allclose(normalArr, np.asarray([0.0, 0.0, (-1.0)]), undefined, 0.01))) {
    arbitraryVector = np.asarray([0.0, 1.0, 0.0]);
  } else {
    arbitraryVector = np.asarray([0.0, 0.0, 1.0]);
  }
  let xAxis = np.cross(normalArr, arbitraryVector);
  xAxis = np.divide(xAxis, (np.linalg.norm(xAxis) as number));
  const scaledLocation = location.map((i: any) => ((i / unitScale)));
  const planePlacement = builder.createAxis2Placement3d({ position: scaledLocation, zAxis: normal, xAxis });
  const plane = file.create("IfcPlane", [planePlacement]);
  const scaledBoundaryPosition = boundaryPosition.map((i: any) => ((i / unitScale)));
  const boundaryPosEntity = file.create("IfcAxis2Placement3D", [file.create("IfcCartesianPoint", [scaledBoundaryPosition])]);
  const scaledPts = boundaryPoints.map((p: any) => ([(p[0] / unitScale), (p[1] / unitScale)]));
  scaledPts.push(scaledPts[0]);
  const ifcPts = scaledPts.map((p: any) => (file.create("IfcCartesianPoint", [p])));
  const boundary = file.create("IfcPolyline", [ifcPts]);
  const halfSpace = file.create("IfcPolygonalBoundedHalfSpace", [plane, false, boundaryPosEntity, boundary]);
  const result = file.create("IfcBooleanClippingResult", ["DIFFERENCE", item, halfSpace]);
  if ((element != null)) {
    const psetData = getPset(element, "BBIM_Boolean");
    if (Object.keys(psetData ?? {}).length > 0) {
      pset = file.byId(psetData["id"]);
      data = Array.from<any>(new Set<any>([...JSON.parse(psetData["Data"]), ...[result.id()]]));
    } else {
      pset = addPset(file, element, "BBIM_Boolean");
      data = [result.id()];
    }
    editPset(file, pset, { properties: ({ "Data": JSON.stringify(data) }) });
  }
  return result;
}
