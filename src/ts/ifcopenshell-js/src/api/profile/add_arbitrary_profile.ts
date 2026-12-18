// Transpiled from src/ifcopenshell-python/ifcopenshell/api/profile/add_arbitrary_profile.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as np from "numpy-ts";
import * as util_shape_builder from "../../util/shape_builder.js";
import * as util_unit from "../../util/unit.js";

export function addArbitraryProfile(file: ifcopenshell.File, profile: Array<any> | np.NDArray, options: { name?: string; } = {}): ifcopenshell.EntityInstance {
  let { name = null, } = options;
  const usecase = new Usecase();
  usecase.file = file;
  return usecase.execute(util_shape_builder.V(profile), name);
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  execute(profile: np.NDArray, name: string): any {
    let curve: any, ifcPoints: any;
    this.unit_scale = util_unit.calculateUnitScale(this.file);
    const points = this.convertSiToUnit(profile);
    if ((this.file.schema() === "IFC2X3")) {
      curve = this.file.create("IfcPolyline", [Array.from<any>(points).map((p: any) => (this.file.create("IfcCartesianPoint", [util_shape_builder.ifcSafeVectorType(p)])))]);
    } else {
      const dimensions = points.shape[1];
      if ((dimensions === 2)) {
        ifcPoints = this.file.create("IfcCartesianPointList2D", [util_shape_builder.ifcSafeVectorType(points)]);
      } else if ((dimensions === 3)) {
        ifcPoints = this.file.create("IfcCartesianPointList3D", [util_shape_builder.ifcSafeVectorType(points)]);
      } else {
        if (!(false)) throw new Error(`Invalid dimensions: ${dimensions}.`);
      }
      curve = this.file.create("IfcIndexedPolyCurve", [ifcPoints]);
    }
    return this.file.create("IfcArbitraryClosedProfileDef", ["AREA", name, curve]);
  }

  convertSiToUnit(co: np.NDArray): np.NDArray {
    return np.divide(co, this.unit_scale);
  }

}
