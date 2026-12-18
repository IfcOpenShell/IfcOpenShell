// Transpiled from src/ifcopenshell-python/ifcopenshell/util/fm.py by src/transpiler.

import * as ifcopenshell from "../index.js";

import * as util_attribute from "../util/attribute.js";

export const cobieTypeClasses: any = ["IfcDoorStyle", "IfcBuildingElementProxyType", "IfcChimneyType", "IfcCoveringType", "IfcDoorType", "IfcFootingType", "IfcPileType", "IfcRoofType", "IfcShadingDeviceType", "IfcWindowType", "IfcDistributionControlElementType", "IfcDistributionChamberElementType", "IfcEnergyConversionDeviceType", "IfcFlowControllerType", "IfcFlowMovingDeviceType", "IfcFlowStorageDeviceType", "IfcFlowTerminalType", "IfcFlowTreatmentDeviceType", "IfcElementAssemblyType", "IfcBuildingElementPartType", "IfcDiscreteAccessoryType", "IfcMechanicalFastenerType", "IfcReinforcingElementType", "IfcVibrationIsolatorType", "IfcFurnishingElementType", "IfcGeographicElementType", "IfcTransportElementType", "IfcSpatialZoneType", "IfcWindowStyle"];

export const cobieComponentClasses: any = ["IfcBuildingElementProxy", "IfcChimney", "IfcCovering", "IfcDoor", "IfcShadingDevice", "IfcWindow", "IfcDistributionControlElement", "IfcDistributionChamberElement", "IfcEnergyConversionDevice", "IfcFlowController", "IfcFlowMovingDevice", "IfcFlowStorageDevice", "IfcFlowTerminal", "IfcFlowTreatmentDevice", "IfcDiscreteAccessory", "IfcTendon", "IfcTendonAnchor", "IfcVibrationIsolator", "IfcFurnishingElement", "IfcGeographicElement", "IfcTransportElement"];

export const fmhemClassesIfc4: any = ["IfcDoorType", "IfcWindowType", "IfcShadingDeviceType", "IfcDistributionControlElementType", "IfcEnergyConversionDeviceType", "IfcFlowControllerType", "IfcFlowMovingDeviceType", "IfcFlowStorageDeviceType", "IfcFlowTerminalType", "IfcFlowTreatmentDeviceType", "IfcFurnishingElementType", "IfcTransportElementType"];

export const fmhemClassesIfc2x3: any = ["IfcDoorStyle", "IfcWindowStyle", "IfcShadingDeviceType", "IfcDistributionControlElementType", "IfcEnergyConversionDeviceType", "IfcFlowControllerType", "IfcFlowMovingDeviceType", "IfcFlowStorageDeviceType", "IfcFlowTerminalType", "IfcFlowTreatmentDeviceType", "IfcFurnishingElementType", "IfcTransportElementType"];

export const fmhemExcludedClasses: any = ["IfcCooledBeamType", "IfcBurnerType", "IfcCoilType", "IfcLampType"];

export function getCobieTypes(ifcFile: ifcopenshell.File): Array<ifcopenshell.EntityInstance> {
  let elements = [];
  for (const ifcClass of cobieTypeClasses) {
    try {
      elements.push(...ifcFile.byType(ifcClass));
    } catch (error) {
      
    }
  }
  return elements;
}

export function getCobieComponents(ifcFile: ifcopenshell.File): Array<ifcopenshell.EntityInstance> {
  let elements = [];
  for (const ifcClass of cobieComponentClasses) {
    try {
      elements.push(...ifcFile.byType(ifcClass));
    } catch (error) {
      
    }
  }
  return elements;
}

export function getFmhemTypes(ifcFile: ifcopenshell.File): Array<ifcopenshell.EntityInstance> {
  let fmhemClasses: any;
  let elements = [];
  if ((ifcFile.schema() === "IFC2X3")) {
    fmhemClasses = fmhemClassesIfc2x3;
  } else {
    fmhemClasses = fmhemClassesIfc4;
  }
  for (const ifcClass of fmhemClasses) {
    try {
      elements.push(...ifcFile.byType(ifcClass).filter((e: any) => !fmhemExcludedClasses.includes(e.isA())));
    } catch (error) {
      
    }
  }
  return elements;
}

export function getFmhemClasses(options: { schema?: string; } = {}): { [key: string]: Array<string> } {
  let { schema = "IFC4", } = options;
  let attribute: any, classes: any, declaration: any, subtype: any, types: any;
  const results: any = ({  });
  function getFmhemClass(declaration: any): void {
    if (fmhemExcludedClasses.includes(declaration.name())) {
      
    } else if (declaration.asEntity().isAbstract()) {
      
    } else {
      let types = [];
      for (const attribute of declaration.asEntity().allAttributes()) {
        if ((attribute.name() === "PredefinedType")) {
          types = Array.from<any>(util_attribute.getEnumItems(attribute));
          if (types.includes("NOTDEFINED")) {
            if (types.includes("NOTDEFINED")) types.splice(types.indexOf("NOTDEFINED"), 1);
          }
        }
      }
      results[declaration.name()] = types;
    }
    for (const subtype of declaration.asEntity().subtypes()) {
      getFmhemClass(subtype);
    }
  }

  if ((schema === "IFC4")) {
    classes = fmhemClassesIfc4;
  } else if ((schema === "IFC2X3")) {
    classes = fmhemClassesIfc2x3;
  } else {
    (() => { throw new Error(`Unexpected value: ${schema}`); })();
  }
  const schema_: any = ifcopenshell.schemaByName(schema);
  for (const ifcClass of classes) {
    declaration = schema_.declarationByName(ifcClass);
    getFmhemClass(declaration);
  }
  return results;
}
