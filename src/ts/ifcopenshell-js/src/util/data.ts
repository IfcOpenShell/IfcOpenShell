// Transpiled from src/ifcopenshell-python/ifcopenshell/util/data.py by src/transpiler.

import * as ifcopenshell from "../index.js";

import * as ndarray from "../helpers/ndarray.js";
import * as np from "numpy-ts";
import * as util_shape_builder from "../util/shape_builder.js";

export class Clipping {
  [key: string]: any;
  location: [number, number, number];
  normal: [number, number, number];
  type: string;
  operand_type: string;

  constructor(location: [number, number, number], normal: [number, number, number], options: { type?: string; operandType?: string; } = {}) {
    this.location = location;
    this.normal = normal;
    this.type = "type" in options ? options.type! : "IfcBooleanClippingResult";
    this.operand_type = "operandType" in options ? options.operandType! : "IfcHalfSpaceSolid";
  }

  /** Python `Clipping(**kwargs)`. */
  static fromKwargs(kwargs: Record<string, any>): Clipping {
    return new Clipping(kwargs["location"], kwargs["normal"], { ...("type" in kwargs ? { type: kwargs["type"] } : {}), ...("operand_type" in kwargs ? { operandType: kwargs["operand_type"] } : {}), });
  }
  static parse(rawData: any): ifcopenshell.EntityInstance | Clipping {
    let matrix: any;
    if ((rawData instanceof ifcopenshell.EntityInstance)) {
      if (!(rawData.isA("IfcBooleanResult"))) {
        throw new Error(`Provided clipping of unexpected IFC class: ${rawData}`);
      }
      return rawData;
    } else if ((rawData instanceof Clipping)) {
      return rawData;
    } else if (((rawData !== null && Object.getPrototypeOf(rawData) === Object.prototype))) {
      if (Object.hasOwn(rawData as object, "matrix")) {
        rawData = ({ ...rawData });
        matrix = ndarray.asarray(rawData["matrix"]).slice(":3");
        rawData["normal"] = matrix.slice(":", "2").tolist();
        rawData["location"] = matrix.slice(":", "3").tolist();
        delete rawData["matrix"];
      }
      const clippingData = Clipping.fromKwargs({ ...rawData });
      if ((clippingData.type !== "IfcBooleanClippingResult")) {
        throw new Error(`Provided clipping with unexpected result type "${clippingData.type}"`);
      }
      if ((clippingData.operand_type !== "IfcHalfSpaceSolid")) {
        throw new Error(`Provided clipping with unexpected operand type "${clippingData.operand_type}"`);
      }
      return clippingData;
    }
    throw new Error(`Unexpected clipping type provided: ${rawData}`);
  }

  apply(ifcFile: ifcopenshell.File | null, firstOperand: ifcopenshell.EntityInstance, unitScale: number): ifcopenshell.EntityInstance {
    let arbitraryVector: any;
    if (!(ifcFile)) {
      ifcFile = firstOperand.file();
    }
    const builder = new util_shape_builder.ShapeBuilder(ifcFile);
    const normal = np.asarray(this.normal);
    if ((np.allclose(normal, np.asarray([0.0, 0.0, 1.0]), undefined, 0.01) || np.allclose(normal, np.asarray([0.0, 0.0, (-1.0)]), undefined, 0.01))) {
      arbitraryVector = np.asarray([0.0, 1.0, 0.0]);
    } else {
      arbitraryVector = np.asarray([0.0, 0.0, 1.0]);
    }
    let xAxis = np.cross(normal, arbitraryVector);
    xAxis = np.divide(xAxis, (np.linalg.norm(xAxis) as number));
    const placement = builder.createAxis2Placement3d({ position: this.location.map((i: any) => ((i / unitScale))), zAxis: this.normal, xAxis });
    const plane = ifcFile.create("IfcPlane", [placement]);
    const secondOperand = ifcFile.create("IfcHalfSpaceSolid", [plane, false]);
    return ifcFile.create("IfcBooleanClippingResult", ["DIFFERENCE", firstOperand, secondOperand]);
  }

}
