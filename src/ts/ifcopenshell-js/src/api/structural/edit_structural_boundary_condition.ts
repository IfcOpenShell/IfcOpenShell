// Transpiled from src/ifcopenshell-python/ifcopenshell/api/structural/edit_structural_boundary_condition.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export type AttributeDict = {
  type: "string" | "null" | string;
  value: any;
};

export function editStructuralBoundaryCondition(file: ifcopenshell.File, condition: ifcopenshell.EntityInstance, attributes: { [key: string]: AttributeDict }): void {
  let value: any;
  for (const [name, data] of Object.entries<any>(attributes)) {
    if (((data["type"] === "string") || (data["type"] === "null"))) {
      value = data["value"];
    } else if ((data["type"] === "IfcBoolean")) {
      value = file.create("IfcBoolean", [data["value"]]);
    } else {
      value = file.create(data["type"], [data["value"]]);
    }
    (condition[name] = value);
  }
}
