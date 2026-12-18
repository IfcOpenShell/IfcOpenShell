// Transpiled from src/ifcopenshell-python/ifcopenshell/util/type.py by src/transpiler.

import * as ifcopenshell from "../index.js";

import * as util_schema from "../util/schema.js";

export type ApplicableOccurrence = { ifc_class: string; predefined_type: string | null; }; export const ApplicableOccurrence = (ifcClass: string, predefinedType: string | null): ApplicableOccurrence => ({ ifc_class: ifcClass, predefined_type: predefinedType });

export function parseApplicableOccurrence(applicableOccurrence: string): Array<ApplicableOccurrence> {
  let _: any, ifcClass: any, items: any, predefinedType: any;
  items = [];
  for (const item of applicableOccurrence.split(",")) {
    [ifcClass, _, predefinedType] = ((text: string, sep: string): [string, string, string] => { const i = text.indexOf(sep); return i < 0 ? [text, "", ""] : [text.slice(0, i), sep, text.slice(i + sep.length)]; })(item.trim(), "/");
    if (ifcClass) {
      items.push(ApplicableOccurrence(ifcClass, (predefinedType.trim() || null)));
    }
  }
  return items;
}

const getCorrectTypeAssignedRulesData: Record<string, any> = {"IFC2X3": {}, "IFC4": {"IfcActuator": "IfcActuatorType", "IfcAirTerminal": "IfcAirTerminalType", "IfcAirTerminalBox": "IfcAirTerminalBoxType", "IfcAirToAirHeatRecovery": "IfcAirToAirHeatRecoveryType", "IfcAlarm": "IfcAlarmType", "IfcAudioVisualAppliance": "IfcAudioVisualApplianceType", "IfcBeam": "IfcBeamType", "IfcBoiler": "IfcBoilerType", "IfcBuildingElementPart": "IfcBuildingElementPartType", "IfcBuildingElementProxy": "IfcBuildingElementProxyType", "IfcBurner": "IfcBurnerType", "IfcCableCarrierFitting": "IfcCableCarrierFittingType", "IfcCableCarrierSegment": "IfcCableCarrierSegmentType", "IfcCableFitting": "IfcCableFittingType", "IfcCableSegment": "IfcCableSegmentType", "IfcChiller": "IfcChillerType", "IfcChimney": "IfcChimneyType", "IfcCoil": "IfcCoilType", "IfcColumn": "IfcColumnType", "IfcCommunicationsAppliance": "IfcCommunicationsApplianceType", "IfcCompressor": "IfcCompressorType", "IfcCondenser": "IfcCondenserType", "IfcController": "IfcControllerType", "IfcCooledBeam": "IfcCooledBeamType", "IfcCoolingTower": "IfcCoolingTowerType", "IfcCovering": "IfcCoveringType", "IfcCurtainWall": "IfcCurtainWallType", "IfcDamper": "IfcDamperType", "IfcDiscreteAccessory": "IfcDiscreteAccessoryType", "IfcDistributionChamberElement": "IfcDistributionChamberElementType", "IfcDuctFitting": "IfcDuctFittingType", "IfcDuctSegment": "IfcDuctSegmentType", "IfcDuctSilencer": "IfcDuctSilencerType", "IfcElectricAppliance": "IfcElectricApplianceType", "IfcElectricDistributionBoard": "IfcElectricDistributionBoardType", "IfcElectricFlowStorageDevice": "IfcElectricFlowStorageDeviceType", "IfcElectricGenerator": "IfcElectricGeneratorType", "IfcElectricMotor": "IfcElectricMotorType", "IfcElectricTimeControl": "IfcElectricTimeControlType", "IfcElementAssembly": "IfcElementAssemblyType", "IfcEngine": "IfcEngineType", "IfcEvaporativeCooler": "IfcEvaporativeCoolerType", "IfcEvaporator": "IfcEvaporatorType", "IfcFan": "IfcFanType", "IfcFastener": "IfcFastenerType", "IfcFilter": "IfcFilterType", "IfcFireSuppressionTerminal": "IfcFireSuppressionTerminalType", "IfcFlowInstrument": "IfcFlowInstrumentType", "IfcFlowMeter": "IfcFlowMeterType", "IfcFooting": "IfcFootingType", "IfcFurniture": "IfcFurnitureType", "IfcGeographicElement": "IfcGeographicElementType", "IfcHeatExchanger": "IfcHeatExchangerType", "IfcHumidifier": "IfcHumidifierType", "IfcInterceptor": "IfcInterceptorType", "IfcJunctionBox": "IfcJunctionBoxType", "IfcLamp": "IfcLampType", "IfcLightFixture": "IfcLightFixtureType", "IfcMechanicalFastener": "IfcMechanicalFastenerType", "IfcMedicalDevice": "IfcMedicalDeviceType", "IfcMember": "IfcMemberType", "IfcMotorConnection": "IfcMotorConnectionType", "IfcOutlet": "IfcOutletType", "IfcPile": "IfcPileType", "IfcPipeFitting": "IfcPipeFittingType", "IfcPipeSegment": "IfcPipeSegmentType", "IfcPlate": "IfcPlateType", "IfcProtectiveDevice": "IfcProtectiveDeviceType", "IfcProtectiveDeviceTrippingUnit": "IfcProtectiveDeviceTrippingUnitType", "IfcPump": "IfcPumpType", "IfcRailing": "IfcRailingType", "IfcRamp": "IfcRampType", "IfcRampFlight": "IfcRampFlightType", "IfcReinforcingBar": "IfcReinforcingBarType", "IfcReinforcingMesh": "IfcReinforcingMeshType", "IfcRoof": "IfcRoofType", "IfcSanitaryTerminal": "IfcSanitaryTerminalType", "IfcSensor": "IfcSensorType", "IfcShadingDevice": "IfcShadingDeviceType", "IfcSlab": "IfcSlabType", "IfcSolarDevice": "IfcSolarDeviceType", "IfcSpace": "IfcSpaceType", "IfcSpaceHeater": "IfcSpaceHeaterType", "IfcSpatialZone": "IfcSpatialZoneType", "IfcStackTerminal": "IfcStackTerminalType", "IfcStair": "IfcStairType", "IfcStairFlight": "IfcStairFlightType", "IfcSwitchingDevice": "IfcSwitchingDeviceType", "IfcSystemFurnitureElement": "IfcSystemFurnitureElementType", "IfcTank": "IfcTankType", "IfcTendon": "IfcTendonType", "IfcTendonAnchor": "IfcTendonAnchorType", "IfcTransformer": "IfcTransformerType", "IfcTransportElement": "IfcTransportElementType", "IfcTubeBundle": "IfcTubeBundleType", "IfcUnitaryControlElement": "IfcUnitaryControlElementType", "IfcUnitaryEquipment": "IfcUnitaryEquipmentType", "IfcValve": "IfcValveType", "IfcVibrationIsolator": "IfcVibrationIsolatorType", "IfcWall": "IfcWallType", "IfcWasteTerminal": "IfcWasteTerminalType"}, "IFC4X3": {"IfcActuator": "IfcActuatorType", "IfcAirTerminal": "IfcAirTerminalType", "IfcAirTerminalBox": "IfcAirTerminalBoxType", "IfcAirToAirHeatRecovery": "IfcAirToAirHeatRecoveryType", "IfcAlarm": "IfcAlarmType", "IfcAudioVisualAppliance": "IfcAudioVisualApplianceType", "IfcBeam": "IfcBeamType", "IfcBearing": "IfcBearingType", "IfcBoiler": "IfcBoilerType", "IfcBuildingElementPart": "IfcBuildingElementPartType", "IfcBuildingElementProxy": "IfcBuildingElementProxyType", "IfcBurner": "IfcBurnerType", "IfcCableCarrierFitting": "IfcCableCarrierFittingType", "IfcCableCarrierSegment": "IfcCableCarrierSegmentType", "IfcCableFitting": "IfcCableFittingType", "IfcCableSegment": "IfcCableSegmentType", "IfcCaissonFoundation": "IfcCaissonFoundationType", "IfcChiller": "IfcChillerType", "IfcChimney": "IfcChimneyType", "IfcCoil": "IfcCoilType", "IfcColumn": "IfcColumnType", "IfcCommunicationsAppliance": "IfcCommunicationsApplianceType", "IfcCompressor": "IfcCompressorType", "IfcCondenser": "IfcCondenserType", "IfcController": "IfcControllerType", "IfcConveyorSegment": "IfcConveyorSegmentType", "IfcCooledBeam": "IfcCooledBeamType", "IfcCoolingTower": "IfcCoolingTowerType", "IfcCourse": "IfcCourseType", "IfcCovering": "IfcCoveringType", "IfcCurtainWall": "IfcCurtainWallType", "IfcDamper": "IfcDamperType", "IfcDeepFoundation": "IfcDeepFoundationType", "IfcDiscreteAccessory": "IfcDiscreteAccessoryType", "IfcDistributionBoard": "IfcDistributionBoardType", "IfcDistributionChamberElement": "IfcDistributionChamberElementType", "IfcDoor": "IfcDoorType", "IfcDuctFitting": "IfcDuctFittingType", "IfcDuctSegment": "IfcDuctSegmentType", "IfcDuctSilencer": "IfcDuctSilencerType", "IfcElectricAppliance": "IfcElectricApplianceType", "IfcElectricDistributionBoard": "IfcElectricDistributionBoardType", "IfcElectricFlowStorageDevice": "IfcElectricFlowStorageDeviceType", "IfcElectricFlowTreatmentDevice": "IfcElectricFlowTreatmentDeviceType", "IfcElectricGenerator": "IfcElectricGeneratorType", "IfcElectricMotor": "IfcElectricMotorType", "IfcElectricTimeControl": "IfcElectricTimeControlType", "IfcElementAssembly": "IfcElementAssemblyType", "IfcEngine": "IfcEngineType", "IfcEvaporativeCooler": "IfcEvaporativeCoolerType", "IfcEvaporator": "IfcEvaporatorType", "IfcFan": "IfcFanType", "IfcFastener": "IfcFastenerType", "IfcFilter": "IfcFilterType", "IfcFireSuppressionTerminal": "IfcFireSuppressionTerminalType", "IfcFlowInstrument": "IfcFlowInstrumentType", "IfcFlowMeter": "IfcFlowMeterType", "IfcFooting": "IfcFootingType", "IfcFurniture": "IfcFurnitureType", "IfcGeographicElement": "IfcGeographicElementType", "IfcHeatExchanger": "IfcHeatExchangerType", "IfcHumidifier": "IfcHumidifierType", "IfcImpactProtectionDevice": "IfcImpactProtectionDeviceType", "IfcInterceptor": "IfcInterceptorType", "IfcJunctionBox": "IfcJunctionBoxType", "IfcKerb": "IfcKerbType", "IfcLamp": "IfcLampType", "IfcLightFixture": "IfcLightFixtureType", "IfcLiquidTerminal": "IfcLiquidTerminalType", "IfcMechanicalFastener": "IfcMechanicalFastenerType", "IfcMedicalDevice": "IfcMedicalDeviceType", "IfcMember": "IfcMemberType", "IfcMobileTelecommunicationsAppliance": "IfcMobileTelecommunicationsApplianceType", "IfcMooringDevice": "IfcMooringDeviceType", "IfcMotorConnection": "IfcMotorConnectionType", "IfcNavigationElement": "IfcNavigationElementType", "IfcOutlet": "IfcOutletType", "IfcPavement": "IfcPavementType", "IfcPile": "IfcPileType", "IfcPipeFitting": "IfcPipeFittingType", "IfcPipeSegment": "IfcPipeSegmentType", "IfcPlate": "IfcPlateType", "IfcProtectiveDevice": "IfcProtectiveDeviceType", "IfcProtectiveDeviceTrippingUnit": "IfcProtectiveDeviceTrippingUnitType", "IfcPump": "IfcPumpType", "IfcRail": "IfcRailType", "IfcRailing": "IfcRailingType", "IfcRamp": "IfcRampType", "IfcRampFlight": "IfcRampFlightType", "IfcReinforcingBar": "IfcReinforcingBarType", "IfcReinforcingMesh": "IfcReinforcingMeshType", "IfcRoof": "IfcRoofType", "IfcSanitaryTerminal": "IfcSanitaryTerminalType", "IfcSensor": "IfcSensorType", "IfcShadingDevice": "IfcShadingDeviceType", "IfcSign": "IfcSignType", "IfcSignal": "IfcSignalType", "IfcSlab": "IfcSlabType", "IfcSolarDevice": "IfcSolarDeviceType", "IfcSpace": "IfcSpaceType", "IfcSpaceHeater": "IfcSpaceHeaterType", "IfcSpatialZone": "IfcSpatialZoneType", "IfcStackTerminal": "IfcStackTerminalType", "IfcStair": "IfcStairType", "IfcStairFlight": "IfcStairFlightType", "IfcSwitchingDevice": "IfcSwitchingDeviceType", "IfcSystemFurnitureElement": "IfcSystemFurnitureElementType", "IfcTank": "IfcTankType", "IfcTendon": "IfcTendonType", "IfcTendonAnchor": "IfcTendonAnchorType", "IfcTendonConduit": "IfcTendonConduitType", "IfcTrackElement": "IfcTrackElementType", "IfcTransformer": "IfcTransformerType", "IfcTransportElement": "IfcTransportElementType", "IfcTubeBundle": "IfcTubeBundleType", "IfcUnitaryControlElement": "IfcUnitaryControlElementType", "IfcUnitaryEquipment": "IfcUnitaryEquipmentType", "IfcValve": "IfcValveType", "IfcVehicle": "IfcVehicleType", "IfcVibrationDamper": "IfcVibrationDamperType", "IfcVibrationIsolator": "IfcVibrationIsolatorType", "IfcWall": "IfcWallType", "IfcWasteTerminal": "IfcWasteTerminalType", "IfcWindow": "IfcWindowType"}, "IFC4X3_ADD2": {"IfcActuator": "IfcActuatorType", "IfcAirTerminal": "IfcAirTerminalType", "IfcAirTerminalBox": "IfcAirTerminalBoxType", "IfcAirToAirHeatRecovery": "IfcAirToAirHeatRecoveryType", "IfcAlarm": "IfcAlarmType", "IfcAudioVisualAppliance": "IfcAudioVisualApplianceType", "IfcBeam": "IfcBeamType", "IfcBearing": "IfcBearingType", "IfcBoiler": "IfcBoilerType", "IfcBuildingElementPart": "IfcBuildingElementPartType", "IfcBuildingElementProxy": "IfcBuildingElementProxyType", "IfcBurner": "IfcBurnerType", "IfcCableCarrierFitting": "IfcCableCarrierFittingType", "IfcCableCarrierSegment": "IfcCableCarrierSegmentType", "IfcCableFitting": "IfcCableFittingType", "IfcCableSegment": "IfcCableSegmentType", "IfcCaissonFoundation": "IfcCaissonFoundationType", "IfcChiller": "IfcChillerType", "IfcChimney": "IfcChimneyType", "IfcCoil": "IfcCoilType", "IfcColumn": "IfcColumnType", "IfcCommunicationsAppliance": "IfcCommunicationsApplianceType", "IfcCompressor": "IfcCompressorType", "IfcCondenser": "IfcCondenserType", "IfcController": "IfcControllerType", "IfcConveyorSegment": "IfcConveyorSegmentType", "IfcCooledBeam": "IfcCooledBeamType", "IfcCoolingTower": "IfcCoolingTowerType", "IfcCourse": "IfcCourseType", "IfcCovering": "IfcCoveringType", "IfcCurtainWall": "IfcCurtainWallType", "IfcDamper": "IfcDamperType", "IfcDeepFoundation": "IfcDeepFoundationType", "IfcDiscreteAccessory": "IfcDiscreteAccessoryType", "IfcDistributionBoard": "IfcDistributionBoardType", "IfcDistributionChamberElement": "IfcDistributionChamberElementType", "IfcDoor": "IfcDoorType", "IfcDuctFitting": "IfcDuctFittingType", "IfcDuctSegment": "IfcDuctSegmentType", "IfcDuctSilencer": "IfcDuctSilencerType", "IfcElectricAppliance": "IfcElectricApplianceType", "IfcElectricDistributionBoard": "IfcElectricDistributionBoardType", "IfcElectricFlowStorageDevice": "IfcElectricFlowStorageDeviceType", "IfcElectricFlowTreatmentDevice": "IfcElectricFlowTreatmentDeviceType", "IfcElectricGenerator": "IfcElectricGeneratorType", "IfcElectricMotor": "IfcElectricMotorType", "IfcElectricTimeControl": "IfcElectricTimeControlType", "IfcElementAssembly": "IfcElementAssemblyType", "IfcEngine": "IfcEngineType", "IfcEvaporativeCooler": "IfcEvaporativeCoolerType", "IfcEvaporator": "IfcEvaporatorType", "IfcFan": "IfcFanType", "IfcFastener": "IfcFastenerType", "IfcFilter": "IfcFilterType", "IfcFireSuppressionTerminal": "IfcFireSuppressionTerminalType", "IfcFlowInstrument": "IfcFlowInstrumentType", "IfcFlowMeter": "IfcFlowMeterType", "IfcFooting": "IfcFootingType", "IfcFurniture": "IfcFurnitureType", "IfcGeographicElement": "IfcGeographicElementType", "IfcHeatExchanger": "IfcHeatExchangerType", "IfcHumidifier": "IfcHumidifierType", "IfcImpactProtectionDevice": "IfcImpactProtectionDeviceType", "IfcInterceptor": "IfcInterceptorType", "IfcJunctionBox": "IfcJunctionBoxType", "IfcKerb": "IfcKerbType", "IfcLamp": "IfcLampType", "IfcLightFixture": "IfcLightFixtureType", "IfcLiquidTerminal": "IfcLiquidTerminalType", "IfcMechanicalFastener": "IfcMechanicalFastenerType", "IfcMedicalDevice": "IfcMedicalDeviceType", "IfcMember": "IfcMemberType", "IfcMobileTelecommunicationsAppliance": "IfcMobileTelecommunicationsApplianceType", "IfcMooringDevice": "IfcMooringDeviceType", "IfcMotorConnection": "IfcMotorConnectionType", "IfcNavigationElement": "IfcNavigationElementType", "IfcOutlet": "IfcOutletType", "IfcPavement": "IfcPavementType", "IfcPile": "IfcPileType", "IfcPipeFitting": "IfcPipeFittingType", "IfcPipeSegment": "IfcPipeSegmentType", "IfcPlate": "IfcPlateType", "IfcProtectiveDevice": "IfcProtectiveDeviceType", "IfcProtectiveDeviceTrippingUnit": "IfcProtectiveDeviceTrippingUnitType", "IfcPump": "IfcPumpType", "IfcRail": "IfcRailType", "IfcRailing": "IfcRailingType", "IfcRamp": "IfcRampType", "IfcRampFlight": "IfcRampFlightType", "IfcReinforcingBar": "IfcReinforcingBarType", "IfcReinforcingMesh": "IfcReinforcingMeshType", "IfcRoof": "IfcRoofType", "IfcSanitaryTerminal": "IfcSanitaryTerminalType", "IfcSensor": "IfcSensorType", "IfcShadingDevice": "IfcShadingDeviceType", "IfcSign": "IfcSignType", "IfcSignal": "IfcSignalType", "IfcSlab": "IfcSlabType", "IfcSolarDevice": "IfcSolarDeviceType", "IfcSpace": "IfcSpaceType", "IfcSpaceHeater": "IfcSpaceHeaterType", "IfcSpatialZone": "IfcSpatialZoneType", "IfcStackTerminal": "IfcStackTerminalType", "IfcStair": "IfcStairType", "IfcStairFlight": "IfcStairFlightType", "IfcSwitchingDevice": "IfcSwitchingDeviceType", "IfcSystemFurnitureElement": "IfcSystemFurnitureElementType", "IfcTank": "IfcTankType", "IfcTendon": "IfcTendonType", "IfcTendonAnchor": "IfcTendonAnchorType", "IfcTendonConduit": "IfcTendonConduitType", "IfcTrackElement": "IfcTrackElementType", "IfcTransformer": "IfcTransformerType", "IfcTransportElement": "IfcTransportElementType", "IfcTubeBundle": "IfcTubeBundleType", "IfcUnitaryControlElement": "IfcUnitaryControlElementType", "IfcUnitaryEquipment": "IfcUnitaryEquipmentType", "IfcValve": "IfcValveType", "IfcVehicle": "IfcVehicleType", "IfcVibrationDamper": "IfcVibrationDamperType", "IfcVibrationIsolator": "IfcVibrationIsolatorType", "IfcWall": "IfcWallType", "IfcWasteTerminal": "IfcWasteTerminalType", "IfcWindow": "IfcWindowType"}};

/** Precomputed from Python by src/transpiler/generate.py for IFC2X3, IFC4, IFC4X3, IFC4X3_ADD2. */
export function getCorrectTypeAssignedRules(schema_name: string): any {
  if (!(schema_name in getCorrectTypeAssignedRulesData)) throw new Error(`get_correct_type_assigned_rules: no precomputed result for ${schema_name}`);
  return structuredClone(getCorrectTypeAssignedRulesData[schema_name]);
}

export function getSameNamedTypes(schema: any, name: string): Array<any> {
  let declaration: any;
  if (["IfcProduct", "IfcObject"].includes(name as any)) {
    return [schema.declarationByName(("IfcType" + name.slice(3)))];
  }
  const declarations = [];
  for (const suffix of ["Type", "Style"]) {
    try {
      declaration = schema.declarationByName((name + suffix));
    } catch (error) {
      continue;
    }
    if (util_schema.isA(declaration, "IfcTypeObject")) {
      declarations.push(declaration);
    }
  }
  return declarations;
}

export function getApplicableSchemaTypes(schema: any, declaration: any): Array<string> {
  let ancestor: any, typeDeclaration: any;
  const rules = getCorrectTypeAssignedRules(schema.name());
  const occurrenceClass = declaration.name();
  const ancestors = util_schema.getSupertypes(declaration);
  for (ancestor of [...[declaration], ...ancestors]) {
    if (Object.hasOwn(rules as object, ancestor.name())) {
      typeDeclaration = schema.declarationByName(rules[ancestor.name()]);
      return util_schema.getSubtypes(typeDeclaration).map((d: any) => (d.name()));
    }
  }
  const types = [];
  for (typeDeclaration of getSameNamedTypes(schema, occurrenceClass)) {
    types.push(...(util_schema.getSubtypes(typeDeclaration).map((d: any) => (d.name())) as any));
  }
  for (ancestor of ancestors) {
    const genericTypes = getSameNamedTypes(schema, ancestor.name()).filter((d: any) => !(d.asEntity().isAbstract())).map((d: any) => (d.name()));
    if (!(genericTypes.length > 0)) {
      continue;
    }
    if ((!(types.length > 0) || !["IfcObject", "IfcProduct"].includes(ancestor.name()))) {
      types.push(...(genericTypes as any));
    }
    break;
  }
  if (types.length > 0) {
    return types;
  }
  if (!(false)) throw new Error(`could not find matching type for ${occurrenceClass}`);
  return null;
}

export function getTypeMapsUncached(schemaName: string): [{ [key: string]: Array<string> }, { [key: string]: Array<string> }] {
  let declaration: any, entity: any, typeClass: any, typeToEntityMap: any, types: any;
  const schema: any = ifcopenshell.schemaByName(schemaName);
  const rules = getCorrectTypeAssignedRules(schema.name());
  const entityToTypeMap: any = Object.fromEntries(Array.from<any>(util_schema.getSubtypes(schema.declarationByName("IfcObject"))).map((declaration: any) => [declaration.name(), getApplicableSchemaTypes(schema, declaration)]));
  function isPrimary(entity: string, typeClass: string): boolean {
    return (((rules[entity] ?? null) === typeClass) || new Set<any>(Array.from<any>(getSameNamedTypes(schema, entity)).map((d: any) => (d.name()))).has(typeClass));
  }

  function depth(entity: string): number {
    const declaration: any = schema.declarationByName(entity);
    return ((declaration.asEntity().supertype() == null) ? 0 : (1 + depth(declaration.asEntity().supertype().name())));
  }

  typeToEntityMap = ({  });
  for (const primary of [true, false]) {
    for ([entity, types] of [...Object.entries<any>(entityToTypeMap)].sort((a: any, b: any) => { const x = (((item: any) => [(-depth(item[0])), item[0]]))(a), y = (((item: any) => [(-depth(item[0])), item[0]]))(b); for (let i = 0; i < x.length; i++) { if (x[i] < y[i]) return -1; if (x[i] > y[i]) return 1; } return x.length - y.length; })) {
      for (typeClass of types) {
        if ((isPrimary(entity, typeClass) === primary)) {
          (typeToEntityMap[typeClass] ??= []).push(entity);
        }
      }
    }
  }
  return [entityToTypeMap, typeToEntityMap];
}

const getTypeMapsResults = new Map<string, any>();
export function getTypeMaps(...args: Parameters<typeof getTypeMapsUncached>): ReturnType<typeof getTypeMapsUncached> {
  const key = JSON.stringify(args);
  if (!getTypeMapsResults.has(key)) getTypeMapsResults.set(key, getTypeMapsUncached(...args));
  return getTypeMapsResults.get(key);
}

export function getApplicableTypes(ifcClass: any, options: { schema?: string; } = {}): Array<string> {
  let { schema = "IFC4", } = options;
  if ((ifcClass instanceof ifcopenshell.EntityInstance)) {
    schema = ifcClass.file().schemaIdentifier();
    ifcClass = ifcClass.isA();
  }
  return Array.from<any>(((d: any, k: any) => (k in Object(d) ? d[k] : []))(getTypeMaps(schema.toUpperCase())[0], ifcClass));
}

export function getApplicableEntities(ifcTypeClass: any, options: { schema?: string; } = {}): Array<ApplicableOccurrence> {
  let { schema = "IFC4", } = options;
  let applicableOccurrence: any;
  let relatingType = null;
  if ((ifcTypeClass instanceof ifcopenshell.EntityInstance)) {
    relatingType = ifcTypeClass;
    schema = relatingType.file().schemaIdentifier();
    ifcTypeClass = relatingType.isA();
  }
  const entities = ((d: any, k: any) => (k in Object(d) ? d[k] : []))(getTypeMaps(schema.toUpperCase())[1], ifcTypeClass);
  if (((relatingType != null) && (applicableOccurrence = ("ApplicableOccurrence" in Object(relatingType) ? relatingType["ApplicableOccurrence"] : null)))) {
    const narrowed = parseApplicableOccurrence(applicableOccurrence).filter((o: any) => entities.includes(o.ifc_class));
    if (narrowed.length > 0) {
      return narrowed;
    }
  }
  return entities.map((entity: any) => (ApplicableOccurrence(entity, null)));
}

export function isApplicable(relatingType: ifcopenshell.EntityInstance, occurrence: ifcopenshell.EntityInstance): boolean {
  return Array.from<any>(getApplicableEntities(relatingType)).map((o: any) => ((occurrence.isA() === o.ifc_class))).some(Boolean);
}
