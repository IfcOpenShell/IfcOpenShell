// Transpiled from src/ifcopenshell-python/ifcopenshell/api/georeference/add_georeferencing.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { removeGeoreferencing } from "../../api/georeference/remove_georeferencing.js";
import { addPset } from "../../api/pset/add_pset.js";
import { editPset } from "../../api/pset/edit_pset.js";
import { getPset } from "../../util/element.js";

export function addGeoreferencing(file: ifcopenshell.File, options: { ifcClass?: string; name?: string; } = {}): void {
  let { ifcClass = "IfcMapConversion", name = "EPSG:3857", } = options;
  let projects: any;
  if ((file.schema() === "IFC2X3")) {
    if (!((projects = file.byType("IfcProject")).length > 0)) {
      return null;
    }
    const project = projects[0];
    if (Object.keys(getPset(project, "ePSet_ProjectedCRS") ?? {}).length > 0) {
      return null;
    }
    const conversion = addPset(file, project, "ePSet_MapConversion");
    const crs = addPset(file, project, "ePSet_ProjectedCRS");
    editPset(file, crs, { properties: ({ "Name": name }) });
    editPset(file, conversion, { properties: ({ "Eastings": file.create("IfcLengthMeasure", [0]), "Northings": file.create("IfcLengthMeasure", [0]), "OrthogonalHeight": file.create("IfcLengthMeasure", [0]) }) });
    return null;
  }
  const hasCrs = Boolean(file.byType("IfcProjectedCRS").length > 0);
  const hasConversion = Boolean(file.byType("IfcCoordinateOperation").length > 0);
  if ((hasCrs && hasConversion)) {
    return null;
  }
  if ((hasCrs || hasConversion)) {
    removeGeoreferencing(file);
  }
  let sourceCrs = null;
  for (const context of file.byTypeExclSubtypes("IfcGeometricRepresentationContext")) {
    if ((context.ContextType === "Model")) {
      sourceCrs = context;
      break;
    }
  }
  if (!(sourceCrs)) {
    return null;
  }
  const projectedCrs = file.create("IfcProjectedCRS", { Name: name });
  if ((ifcClass === "IfcMapConversion")) {
    file.create(ifcClass, { SourceCRS: sourceCrs, TargetCRS: projectedCrs, Eastings: 0, Northings: 0, OrthogonalHeight: 0 });
  } else if ((ifcClass === "IfcMapConversionScaled")) {
    file.create(ifcClass, { SourceCRS: sourceCrs, TargetCRS: projectedCrs, Eastings: 0, Northings: 0, OrthogonalHeight: 0, FactorX: 1, FactorY: 1, FactorZ: 1 });
  } else if ((ifcClass === "IfcRigidOperation")) {
    file.create(ifcClass, { SourceCRS: sourceCrs, TargetCRS: projectedCrs, FirstCoordinate: file.create("IfcLengthMeasure", [0]), SecondCoordinate: file.create("IfcLengthMeasure", [0]) });
  }
}
