// Transpiled from src/ifcopenshell-python/ifcopenshell/api/pset/add_qto.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_create_owner_history from "../../api/owner/create_owner_history.js";

export function addQto(file: ifcopenshell.File, product: ifcopenshell.EntityInstance, name: string): ifcopenshell.EntityInstance {
  const usecase = new Usecase();
  usecase.file = file;
  return usecase.execute(product, name);
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  execute(product: ifcopenshell.EntityInstance, name: string): ifcopenshell.EntityInstance {
    let qto: any;
    if ((product.isA("IfcObject") || product.isA("IfcContext"))) {
      for (const rel of (product.IsDefinedBy ?? [])) {
        if ((rel.isA("IfcRelDefinesByProperties") && (rel.RelatingPropertyDefinition.Name === name))) {
          return rel.RelatingPropertyDefinition;
        }
      }
      qto = this.createQto(name);
      this.file.create("IfcRelDefinesByProperties", { ...({ "GlobalId": ifcopenshell.guid.new(), "OwnerHistory": api_owner_create_owner_history.createOwnerHistory(this.file), "RelatedObjects": [product], "RelatingPropertyDefinition": qto }) });
      return qto;
    } else if (product.isA("IfcTypeObject")) {
      for (const definition of (product.HasPropertySets ?? [])) {
        if ((definition.Name === name)) {
          return definition;
        }
      }
      qto = this.createQto(name);
      const hasPropertySets = Array.from<any>((product.HasPropertySets ?? []));
      hasPropertySets.push(qto);
      product.HasPropertySets = hasPropertySets;
      return qto;
    }
    throw new Error(`Class '${product.isA(true)}' doesn't support adding a quantity set.`);
  }

  createQto(name: string): ifcopenshell.EntityInstance {
    return this.file.create("IfcElementQuantity", { GlobalId: ifcopenshell.guid.new(), OwnerHistory: api_owner_create_owner_history.createOwnerHistory(this.file), Name: name, MethodOfMeasurement: (name.endsWith("BaseQuantities") ? "BaseQuantities" : null) });
  }

}
