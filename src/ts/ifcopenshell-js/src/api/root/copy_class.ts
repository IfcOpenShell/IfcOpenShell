// Transpiled from src/ifcopenshell-python/ifcopenshell/api/root/copy_class.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { editObjectPlacement } from "../../api/geometry/edit_object_placement.js";
import { copyMaterial } from "../../api/material/copy_material.js";
import { disconnectPort } from "../../api/system/disconnect_port.js";
import { unassignPort } from "../../api/system/unassign_port.js";
import { copy, copyDeep } from "../../util/element.js";
import { getPlacement } from "../../util/placement.js";

export function copyClass(file: ifcopenshell.File, product: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  const usecase = new Usecase();
  usecase.file = file;
  return usecase.execute(product);
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  execute(product: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
    const result = copy(this.file, product);
    this.copyDirectAttributes(result);
    this.copyIndirectAttributes(product, result);
    return result;
  }

  copyDirectAttributes(toElement: ifcopenshell.EntityInstance): void {
    this.removeRepresentations(toElement);
    this.copyObjectPlacements(toElement);
    this.copyPsets(toElement);
  }

  copyIndirectAttributes(fromElement: ifcopenshell.EntityInstance, toElement: ifcopenshell.EntityInstance): void {
    let ports: any;
    for (let inverse of this.file.getInverse(fromElement)) {
      if (inverse.isA("IfcRelDefinesByProperties")) {
        inverse = copy(this.file, inverse);
        inverse.RelatedObjects = [toElement];
        const pset = copyDeep(this.file, inverse.RelatingPropertyDefinition);
        inverse.RelatingPropertyDefinition = pset;
      } else if (((inverse.isA("IfcRelNests") && (inverse.RelatingObject === fromElement)) || (inverse.isA("IfcRelConnectsPortToElement") && (inverse.RelatedElement === fromElement)))) {
        if (inverse.isA("IfcRelNests")) {
          ports = inverse.RelatedObjects.filter((e: any) => e.isA("IfcDistributionPort"));
        } else {
          ports = [inverse.RelatingPort];
        }
        if (!(ports.length > 0)) {
          continue;
        }
        const newPorts = ports.map((p: any) => (copyClass(this.file, p)));
        inverse = copy(this.file, inverse);
        if (inverse.isA("IfcRelNests")) {
          inverse.RelatingObject = toElement;
          inverse.RelatedObjects = newPorts;
        } else {
          inverse.RelatedElement = toElement;
          inverse.RelatingPort = newPorts[0];
        }
        for (const port of newPorts) {
          unassignPort(this.file, fromElement, port);
          disconnectPort(this.file, port);
          const matrix = getPlacement({ placement: port.ObjectPlacement });
          editObjectPlacement(this.file, port, { matrix, isSi: false, shouldTransformChildren: false });
        }
      } else if ((inverse.isA("IfcRelAggregates") && (inverse.RelatingObject === fromElement))) {
        continue;
      } else if ((inverse.isA("IfcRelContainedInSpatialStructure") && (inverse.RelatingStructure === fromElement))) {
        continue;
      } else if ((inverse.isA("IfcRelDefinesByType") && (inverse.RelatingType === fromElement))) {
        continue;
      } else if ((inverse.isA("IfcRelVoidsElement") && (inverse.RelatingBuildingElement === fromElement))) {
        const opening = inverse.RelatedOpeningElement;
        if ((!(opening.isA("IfcOpeningElement")) || !(opening.HasFillings.length > 0))) {
          const newOpening = copyClass(this.file, opening);
          newOpening.VoidsElements[0].RelatingBuildingElement = toElement;
          if ((newOpening.ObjectPlacement && newOpening.ObjectPlacement.isA("IfcLocalPlacement"))) {
            if (toElement.ObjectPlacement) {
              newOpening.ObjectPlacement.PlacementRelTo = toElement.ObjectPlacement;
            }
          }
          if (opening.Representation) {
            newOpening.Representation = copyDeep(this.file, opening.Representation, { exclude: ["IfcGeometricRepresentationContext"] });
          }
        }
      } else if (inverse.isA("IfcRelFillsElement")) {
        continue;
      } else if (inverse.isA("IfcRelConnectsPathElements")) {
        continue;
      } else if (inverse.isA("IfcRelConnectsStructuralActivity")) {
        continue;
      } else if ((inverse.isA("IfcRelAssociatesMaterial") && inverse.RelatingMaterial.isA().includes("Usage"))) {
        inverse = copy(this.file, inverse);
        inverse.RelatingMaterial = copy(this.file, inverse.RelatingMaterial);
        inverse.RelatedObjects = [toElement];
      } else if ((inverse.isA("IfcRelAssociatesMaterial") && inverse.RelatingMaterial.isA().includes("Set"))) {
        inverse = copy(this.file, inverse);
        inverse.RelatingMaterial = copyMaterial(this.file, inverse.RelatingMaterial);
        inverse.RelatedObjects = [toElement];
      } else {
        for (const [i, value] of Array.from<any>(inverse.entries().map(([, v]) => v)).entries()) {
          if ((value === fromElement)) {
            const newInverse = copy(this.file, inverse);
            newInverse.set(i, toElement);
          } else if (((Array.isArray(value) || Array.isArray(value)) && value.includes(fromElement))) {
            const newValue = Array.from<any>(value);
            newValue.push(toElement);
            inverse.set(i, newValue);
          }
        }
      }
    }
  }

  removeRepresentations(element: ifcopenshell.EntityInstance): void {
    if (element.isA("IfcProduct")) {
      element.Representation = null;
    } else if (element.isA("IfcTypeProduct")) {
      element.RepresentationMaps = null;
    }
  }

  copyObjectPlacements(element: ifcopenshell.EntityInstance): void {
    if ((!(element.isA("IfcProduct")) || !(element.ObjectPlacement))) {
      return null;
    }
    element.ObjectPlacement = copy(this.file, element.ObjectPlacement);
    element.ObjectPlacement.RelativePlacement = copyDeep(this.file, element.ObjectPlacement.RelativePlacement);
  }

  copyPsets(element: ifcopenshell.EntityInstance): void {
    if ((!(element.isA("IfcTypeObject")) || !(element.HasPropertySets?.length > 0))) {
      return null;
    }
    element.HasPropertySets = element.HasPropertySets.map((pset: any) => (copyDeep(this.file, pset)));
  }

}
