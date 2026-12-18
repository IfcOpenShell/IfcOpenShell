// Transpiled from src/ifcopenshell-python/ifcopenshell/api/pset/add_pset.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_create_owner_history from "../../api/owner/create_owner_history.js";
import * as api_pset_assign_pset from "../../api/pset/assign_pset.js";

export function addPset(file: ifcopenshell.File, product: ifcopenshell.EntityInstance, name: string, options: { ifc2x3Subclass?: string; } = {}): ifcopenshell.EntityInstance {
  let { ifc2x3Subclass = null, } = options;
  let definition: any, definitions: any, ifcClass: any, kwargs: any, pset: any;
  const isIfc2x3 = (file.schema() === "IFC2X3");
  if ((product.isA("IfcObject") || product.isA("IfcContext"))) {
    for (const rel of (product.IsDefinedBy ?? [])) {
      if ((rel.isA("IfcRelDefinesByProperties") && (rel.RelatingPropertyDefinition.Name === name))) {
        return rel.RelatingPropertyDefinition;
      }
    }
    pset = file.create("IfcPropertySet", { ...({ "GlobalId": ifcopenshell.guid.new(), "OwnerHistory": api_owner_create_owner_history.createOwnerHistory(file), "Name": name }) });
    api_pset_assign_pset.assignPset(file, [product], pset);
    return pset;
  } else if (product.isA("IfcTypeObject")) {
    for (definition of (product.HasPropertySets ?? [])) {
      if ((definition.Name === name)) {
        return definition;
      }
    }
    pset = file.create("IfcPropertySet", { ...({ "GlobalId": ifcopenshell.guid.new(), "OwnerHistory": api_owner_create_owner_history.createOwnerHistory(file), "Name": name }) });
    api_pset_assign_pset.assignPset(file, [product], pset);
    return pset;
  } else if ((product.isA("IfcMaterialDefinition") || product.isA("IfcMaterial"))) {
    kwargs = ({ "Material": product });
    if ((file.schema() === "IFC2X3")) {
      ifcClass = (ifc2x3Subclass || "IfcExtendedMaterialProperties");
      definitions = Array.from<any>(file.byType("IfcMaterialProperties")).filter((d: any) => (d.Material === product));
      if ((ifcClass === "IfcExtendedMaterialProperties")) {
        kwargs["Name"] = name;
      }
    } else {
      ifcClass = "IfcMaterialProperties";
      definitions = product.HasProperties;
      kwargs["Name"] = name;
    }
    for (definition of definitions) {
      if ((("Name" in Object(definition) ? definition["Name"] : null) === name)) {
        return definition;
      }
    }
    return file.create(ifcClass, { ...kwargs });
  } else if (product.isA("IfcProfileDef")) {
    if ((file.schema() !== "IFC2X3")) {
      for (definition of (product.HasProperties ?? [])) {
        if ((definition.Name === name)) {
          return definition;
        }
      }
    }
    kwargs = ({  });
    kwargs["ProfileDefinition"] = product;
    if ((file.schema() !== "IFC2X3")) {
      kwargs["Name"] = name;
    }
    if (isIfc2x3) {
      ifcClass = (ifc2x3Subclass || "IfcGeneralProfileProperties");
    } else {
      ifcClass = "IfcProfileProperties";
    }
    return file.create(ifcClass, { ...kwargs });
  }
  throw new Error(`Class '${product.isA(true)}' doesn't support adding a property set.`);
}
