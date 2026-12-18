// Transpiled from src/ifcopenshell-python/ifcopenshell/api/material/copy_material.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_element from "../../util/element.js";

export function copyMaterial(file: ifcopenshell.File, material: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  let new_: any;
  if (material.isA("IfcMaterial")) {
    return _copyMaterialWithInverses(file, material);
  } else if (material.isA("IfcMaterialConstituentSet")) {
    new_ = _copyMaterialWithInverses(file, material);
    new_.MaterialConstituents = material.MaterialConstituents.map((i: any) => (copyMaterial(file, i)));
    return new_;
  } else if (material.isA("IfcMaterialConstituent")) {
    return _copyMaterialWithInverses(file, material);
  } else if (material.isA("IfcMaterialLayerSet")) {
    new_ = _copyMaterialWithInverses(file, material);
    new_.MaterialLayers = material.MaterialLayers.map((i: any) => (copyMaterial(file, i)));
    return new_;
  } else if (material.isA("IfcMaterialLayer")) {
    return _copyMaterialWithInverses(file, material);
  } else if (material.isA("IfcMaterialProfileSet")) {
    new_ = _copyMaterialWithInverses(file, material);
    new_.MaterialProfiles = material.MaterialProfiles.map((i: any) => (copyMaterial(file, i)));
    return new_;
  } else if (material.isA("IfcMaterialProfile")) {
    return _copyMaterialWithInverses(file, material);
  } else if (material.isA("IfcMaterialList")) {
    return _copyMaterialWithInverses(file, material);
  } else {
    throw new Error(`Unexpected material type: '${material.isA()}' (${material}).`);
  }
  return null;
}

export function _copyMaterialWithInverses(file: ifcopenshell.File, material: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  let props: any;
  const new_ = util_element.copy(file, material);
  for (let inverse of file.getInverse(material)) {
    if (inverse.isA("IfcMaterialProperties")) {
      inverse = util_element.copy(file, inverse);
      inverse.Material = new_;
      let propsAttribute = "Properties";
      if ((file.schema() === "IFC2X3")) {
        if (!(inverse.isA("IfcExtendedMaterialProperties"))) {
          continue;
        }
        propsAttribute = "ExtendedProperties";
      }
      props = inverse[propsAttribute];
      if (!(props.length > 0)) {
        continue;
      }
      const copiedProps = [];
      for (const pset of props) {
        copiedProps.push(util_element.copyDeep(file, pset));
      }
      (inverse[propsAttribute] = copiedProps);
    } else if (inverse.isA("IfcMaterialDefinitionRepresentation")) {
      inverse = util_element.copyDeep(file, inverse, { exclude: ["IfcRepresentationContext", "IfcMaterial", "IfcPresentationStyle"] });
      inverse.RepresentedMaterial = new_;
    }
  }
  return new_;
}
