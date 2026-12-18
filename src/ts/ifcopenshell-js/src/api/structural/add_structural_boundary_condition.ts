// Transpiled from src/ifcopenshell-python/ifcopenshell/api/structural/add_structural_boundary_condition.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_attribute from "../../util/attribute.js";
import * as util_structural from "../../util/structural.js";

export function _isTranslational(name: string): boolean {
  return (name.startsWith("Translational") || name.startsWith("Linear"));
}

export function _getHeldStiffnesses(file: ifcopenshell.File, ifcClass: string, support: string): Array<string> {
  if ((support === "FREE")) {
    return [];
  }
  if (!["PINNED", "FIXED"].includes(support as any)) {
    throw new Error(`Unknown support ${support}: choose from FREE, PINNED or FIXED`);
  }
  const held = [];
  for (const attribute of ifcopenshell.schemaByName(file.schemaIdentifier()).declarationByName(ifcClass).asEntity().allAttributes()) {
    const name = attribute.name();
    if (!((_isTranslational(name) || ((support === "FIXED") && name.startsWith("Rotational"))))) {
      continue;
    }
    const named: any = attribute.typeOfAttribute().asNamedType();
    if ((!(((named != null) && (named.declaredType().asSelectType() != null))) || !util_attribute.getSelectItems(attribute).map((s: any) => (s.name())).includes("IfcBoolean"))) {
      throw new Error(`${ifcClass} cannot say that a stiffness is rigid in ${file.schema()}`);
    }
    held.push(name);
  }
  return held;
}

export function _initializeStiffnesses(file: ifcopenshell.File, condition: ifcopenshell.EntityInstance, held: Array<string>): void {
  for (const i of Array.from({length: condition.attributes().length - 1}, (_, i) => 1 + i)) {
    const attrDecl: any = condition.declaration().asEntity().allAttributes()[i];
    const attrName = condition.attributeName(i);
    const named: any = attrDecl.typeOfAttribute().asNamedType();
    if (((named != null) && (named.declaredType().asSelectType() != null))) {
      const selectItems = util_attribute.getSelectItems(attrDecl).map((s: any) => (s.name()));
      if (selectItems.includes("IfcBoolean")) {
        (condition[attrName] = file.create("IfcBoolean", [held.includes(attrName)]));
      }
    } else if ((file.schema() === "IFC2X3")) {
      (condition[attrName] = 0.0);
    }
  }
}

export function addStructuralBoundaryCondition(file: ifcopenshell.File, options: { name?: string; connection?: ifcopenshell.EntityInstance | null; ifcClass?: string; support?: string; } = {}): ifcopenshell.EntityInstance {
  let { name = null, connection = null, ifcClass = "IfcBoundaryNodeCondition", support = "FREE", } = options;
  let relatedConnection: any;
  if (connection) {
    if (connection.isA("IfcRelConnectsStructuralMember")) {
      relatedConnection = connection.RelatedStructuralConnection;
    } else {
      relatedConnection = connection;
    }
    ifcClass = util_structural.getBoundaryConditionClass(relatedConnection);
  }
  const held = _getHeldStiffnesses(file, ifcClass, support);
  const condition = file.create(ifcClass, { Name: name });
  _initializeStiffnesses(file, condition, held);
  if (connection) {
    connection.AppliedCondition = condition;
  }
  return condition;
}
