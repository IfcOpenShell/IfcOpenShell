// Transpiled from src/ifcopenshell-python/ifcopenshell/util/system.py by src/transpiler.

import * as ifcopenshell from "../index.js";

export const groupTypes: { [key: string]: Array<string> } = ({ "IfcZone": ["IfcZone", "IfcSpace", "IfcSpatialZone"], "IfcBuiltSystem": ["IfcBuiltElement", "IfcFurnishingElement", "IfcElementAssembly", "IfcTransportElement"], "IfcBuildingSystem": ["IfcBuildingElement", "IfcFurnishingElement", "IfcElementAssembly", "IfcTransportElement"], "IfcDistributionSystem": ["IfcDistributionElement"], "IfcStructuralAnalysisModel": ["IfcStructuralMember", "IfcStructuralConnection"], "IfcSystem": ["IfcProduct"], "IfcGroup": ["IfcObjectDefinition"] });

groupTypes["IfcDistributionCircuit"] = groupTypes["IfcDistributionSystem"];

groupTypes["IfcElectricalCircuit"] = groupTypes["IfcSystem"];

export type FLOW_DIRECTION = "SINK" | "SOURCE" | "SOURCEANDSINK" | "NOTEDEFINED";

export function isAssignable(product: ifcopenshell.EntityInstance, system: ifcopenshell.EntityInstance): boolean {
  for (const assignable of ((d: any, k: any) => (k in Object(d) ? d[k] : []))(groupTypes, system.isA())) {
    if (product.isA(assignable)) {
      return true;
    }
  }
  return false;
}

export function getSystemElements(system: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  const results = [];
  for (const rel of system.IsGroupedBy) {
    results.push(...(rel.RelatedObjects as any));
  }
  return results;
}

export function getElementSystems(element: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  const results = [];
  for (const rel of element.HasAssignments) {
    if (!(rel.isA("IfcRelAssignsToGroup"))) {
      continue;
    }
    const group = rel.RelatingGroup;
    if ((!(group.isA("IfcSystem")) || ["IfcStructuralAnalysisModel", "IfcZone"].includes(group.isA()))) {
      continue;
    }
    results.push(group);
  }
  return results;
}

export function getElementZones(element: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  const results = [];
  for (const rel of element.HasAssignments) {
    if (!(rel.isA("IfcRelAssignsToGroup"))) {
      continue;
    }
    const group = rel.RelatingGroup;
    if (!(group.isA("IfcZone"))) {
      continue;
    }
    results.push(group);
  }
  return results;
}

export function getPorts(element: ifcopenshell.EntityInstance, options: { flowDirection?: string; } = {}): Array<ifcopenshell.EntityInstance> {
  let { flowDirection = null, } = options;
  let port: any, rel: any;
  const results = [];
  for (rel of (("IsNestedBy" in Object(element) ? element["IsNestedBy"] : []) ?? [])) {
    for (port of rel.RelatedObjects) {
      if (!(port.isA("IfcDistributionPort"))) {
        continue;
      }
      if ((flowDirection && (port.FlowDirection !== flowDirection))) {
        continue;
      }
      results.push(port);
    }
  }
  for (rel of (("HasPorts" in Object(element) ? element["HasPorts"] : []) ?? [])) {
    port = rel.RelatingPort;
    if ((flowDirection && (port.FlowDirection !== flowDirection))) {
      continue;
    }
    results.push(port);
  }
  return results;
}

export function getConnectedPort(port: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null {
  let rel: any;
  for (rel of port.ConnectedTo) {
    return rel.RelatedPort;
  }
  for (rel of port.ConnectedFrom) {
    return rel.RelatingPort;
  }
  return null;
}

export function getPortElement(port: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  let rel: any;
  if (("Nests" in Object(port))) {
    for (rel of port.Nests) {
      return rel.RelatingObject;
    }
  } else if (("ContainedIn" in Object(port))) {
    for (rel of port.ContainedIn) {
      return rel.RelatedElement;
    }
  }
  return null;
}

export function getConnectedTo(element: ifcopenshell.EntityInstance, options: { flowDirection?: string; } = {}): Array<ifcopenshell.EntityInstance> {
  let { flowDirection = null, } = options;
  const results = [];
  for (const port of getPorts(element, { flowDirection })) {
    for (const rel of port.ConnectedTo) {
      for (const otherPort of [rel.RelatedPort, rel.RelatingPort]) {
        if ((otherPort === port)) {
          continue;
        }
        const otherElement = getPortElement(otherPort);
        if (otherElement) {
          results.push(otherElement);
        }
      }
    }
  }
  return results;
}

export function getConnectedFrom(element: ifcopenshell.EntityInstance, options: { flowDirection?: string; } = {}): Array<ifcopenshell.EntityInstance> {
  let { flowDirection = null, } = options;
  const results = [];
  for (const port of getPorts(element, { flowDirection })) {
    for (const rel of port.ConnectedFrom) {
      for (const otherPort of [rel.RelatedPort, rel.RelatingPort]) {
        if ((otherPort === port)) {
          continue;
        }
        const otherElement = getPortElement(otherPort);
        if (otherElement) {
          results.push(otherElement);
        }
      }
    }
  }
  return results;
}
