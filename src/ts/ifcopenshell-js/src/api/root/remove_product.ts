// Transpiled from src/ifcopenshell-python/ifcopenshell/api/root/remove_product.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { removeBoundary } from "../../api/boundary/remove_boundary.js";
import { removeFeature } from "../../api/feature/remove_feature.js";
import { removeRepresentation } from "../../api/geometry/remove_representation.js";
import { unassignRepresentation } from "../../api/geometry/unassign_representation.js";
import { removeGridAxis } from "../../api/grid/remove_grid_axis.js";
import { unassignMaterial } from "../../api/material/unassign_material.js";
import { removePset } from "../../api/pset/remove_pset.js";
import { unassignType } from "../../api/type/unassign_type.js";
import { removeDeep2 } from "../../util/element.js";

export function removeProduct(file: ifcopenshell.File, product: ifcopenshell.EntityInstance): void {
  let history: any, inverse: any, representations: any;
  representations = [];
  if (product.isA("IfcProduct")) {
    if (product.Representation) {
      representations = (product.Representation.Representations ?? []);
    } else {
      representations = [];
    }
    const objectPlacement = product.ObjectPlacement;
    if (objectPlacement) {
      if ((file.getTotalInverses(objectPlacement) === 1)) {
        product.ObjectPlacement = null;
        removeDeep2(file, objectPlacement);
      }
    }
  } else if (product.isA("IfcTypeProduct")) {
    representations = (product.RepresentationMaps ?? []).map((rm: any) => (rm.MappedRepresentation));
    const psets = (product.HasPropertySets ?? []);
    for (const pset of psets) {
      if ((file.getTotalInverses(pset) !== 1)) {
        continue;
      }
      removePset(file, product, pset);
    }
  }
  for (const representation of representations) {
    unassignRepresentation(file, product, representation);
    removeRepresentation(file, representation);
  }
  for (const opening of (("HasOpenings" in Object(product) ? product["HasOpenings"] : []) ?? [])) {
    removeFeature(file, opening.RelatedOpeningElement);
  }
  if (product.isA("IfcGrid")) {
    for (const axis of [...[...product.UAxes, ...product.VAxes], ...(product.WAxes ?? [])]) {
      removeGridAxis(file, axis);
    }
  }
  function elementExists(elementId: number): boolean {
    try {
      file.byId(elementId);
      return true;
    } catch (error) {
      return false;
    }
    return null;
  }

  for (let inverseId of Array.from<any>(file.getInverse(product)).map((i: any) => (i.id()))) {
    try {
      inverse = file.byId(inverseId);
    } catch (error) {
      continue;
    }
    if (inverse.isA("IfcRelDefinesByProperties")) {
      removePset(file, product, inverse.RelatingPropertyDefinition);
    } else if (inverse.isA("IfcRelAssociatesMaterial")) {
      unassignMaterial(file, [product]);
    } else if (inverse.isA("IfcRelDefinesByType")) {
      if ((inverse.RelatingType === product)) {
        unassignType(file, inverse.RelatedObjects);
      } else {
        unassignType(file, [product]);
      }
    } else if (inverse.isA("IfcRelSpaceBoundary")) {
      removeBoundary(file, inverse);
    } else if (inverse.isA("IfcRelFillsElement")) {
      history = inverse.OwnerHistory;
      file.remove(inverse);
      if (history) {
        removeDeep2(file, history);
      }
    } else if (inverse.isA("IfcRelVoidsElement")) {
      history = inverse.OwnerHistory;
      file.remove(inverse);
      if (history) {
        removeDeep2(file, history);
      }
    } else if (inverse.isA("IfcRelServicesBuildings")) {
      history = inverse.OwnerHistory;
      file.remove(inverse);
      if (history) {
        removeDeep2(file, history);
      }
    } else if (inverse.isA("IfcRelNests")) {
      if ((inverse.RelatingObject === product)) {
        inverseId = inverse.id();
        for (const subelement of inverse.RelatedObjects) {
          if (subelement.isA("IfcDistributionPort")) {
            removeProduct(file, subelement);
          }
        }
        if (elementExists(inverseId)) {
          history = inverse.OwnerHistory;
          file.remove(inverse);
          if (history) {
            removeDeep2(file, history);
          }
        }
      } else if (((a: readonly any[] | null, b: readonly any[] | null) => a != null && b != null && a.length === b.length && a.every((v, i) => v === b[i]))(inverse.RelatedObjects, [product])) {
        history = inverse.OwnerHistory;
        file.remove(inverse);
        if (history) {
          removeDeep2(file, history);
        }
      }
    } else if (inverse.isA("IfcRelAggregates")) {
      if (((inverse.RelatingObject === product) || (inverse.RelatedObjects.length === 1))) {
        history = inverse.OwnerHistory;
        file.remove(inverse);
        if (history) {
          removeDeep2(file, history);
        }
      }
    } else if (inverse.isA("IfcRelContainedInSpatialStructure")) {
      if (((inverse.RelatingStructure === product) || (inverse.RelatedElements.length === 1))) {
        history = inverse.OwnerHistory;
        file.remove(inverse);
        if (history) {
          removeDeep2(file, history);
        }
      }
    } else if (inverse.isA("IfcRelConnectsElements")) {
      if (inverse.isA("IfcRelConnectsWithRealizingElements")) {
        if ((![inverse.RelatingElement, inverse.RelatedElement].includes(product) && Array.from<any>(inverse.RealizingElements).filter((el: any) => (el !== product)).some(Boolean))) {
          continue;
        }
      }
      history = inverse.OwnerHistory;
      file.remove(inverse);
      if (history) {
        removeDeep2(file, history);
      }
    } else if (inverse.isA("IfcRelConnectsPortToElement")) {
      if ((inverse.RelatedElement === product)) {
        removeProduct(file, inverse.RelatingPort);
      } else if ((inverse.RelatingPort === product)) {
        history = inverse.OwnerHistory;
        file.remove(inverse);
        if (history) {
          removeDeep2(file, history);
        }
      }
    } else if (inverse.isA("IfcRelConnectsPorts")) {
      if (![inverse.RelatingPort, inverse.RelatedPort].includes(product)) {
        continue;
      }
      history = inverse.OwnerHistory;
      file.remove(inverse);
      if (history) {
        removeDeep2(file, history);
      }
    } else if (inverse.isA("IfcRelAssignsToGroup")) {
      if ((inverse.RelatedObjects.length === 1)) {
        history = inverse.OwnerHistory;
        file.remove(inverse);
        if (history) {
          removeDeep2(file, history);
        }
      }
    } else if (inverse.isA("IfcRelAssignsToProduct")) {
      if ((inverse.RelatingProduct === product)) {
        history = inverse.OwnerHistory;
        file.remove(inverse);
        if (history) {
          removeDeep2(file, history);
        }
      } else if ((inverse.RelatedObjects.length === 1)) {
        history = inverse.OwnerHistory;
        file.remove(inverse);
        if (history) {
          removeDeep2(file, history);
        }
      }
    } else if (inverse.isA("IfcRelConnectsStructuralActivity")) {
      history = inverse.OwnerHistory;
      file.remove(inverse);
      if (history) {
        removeDeep2(file, history);
      }
    } else if (inverse.isA("IfcRelConnectsStructuralMember")) {
      const owned = [inverse.AppliedCondition, inverse.ConditionCoordinateSystem];
      if (inverse.isA("IfcRelConnectsWithEccentricity")) {
        owned.push(inverse.ConnectionConstraint);
      }
      history = inverse.OwnerHistory;
      file.remove(inverse);
      for (const element of owned) {
        if ((element && !(file.getTotalInverses(element)))) {
          removeDeep2(file, element);
        }
      }
      if (history) {
        removeDeep2(file, history);
      }
    } else if (inverse.isA("IfcRelFlowControlElements")) {
      if ((inverse.RelatingFlowElement === product)) {
        history = inverse.OwnerHistory;
        file.remove(inverse);
        if (history) {
          removeDeep2(file, history);
        }
      } else if (((a: readonly any[] | null, b: readonly any[] | null) => a != null && b != null && a.length === b.length && a.every((v, i) => v === b[i]))(inverse.RelatedControlElements, [product])) {
        history = inverse.OwnerHistory;
        file.remove(inverse);
        if (history) {
          removeDeep2(file, history);
        }
      }
    }
  }
  history = product.OwnerHistory;
  file.remove(product);
  if (history) {
    removeDeep2(file, history);
  }
}
