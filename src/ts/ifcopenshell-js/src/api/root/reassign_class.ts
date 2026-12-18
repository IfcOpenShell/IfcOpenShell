// Transpiled from src/ifcopenshell-python/ifcopenshell/api/root/reassign_class.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { unassignObject } from "../../api/aggregate/unassign_object.js";
import { assignRepresentation } from "../../api/geometry/assign_representation.js";
import { editObjectPlacement } from "../../api/geometry/edit_object_placement.js";
import { unassignRepresentation } from "../../api/geometry/unassign_representation.js";
import { assignPset } from "../../api/pset/assign_pset.js";
import { unassignPset } from "../../api/pset/unassign_pset.js";
import { unassignContainer } from "../../api/spatial/unassign_container.js";
import { unassignType } from "../../api/type/unassign_type.js";
import { getAggregate, getContainer, getPsets, getType, getTypes } from "../../util/element.js";
import { getRepresentationsIter, resolveRepresentation } from "../../util/representation.js";
import { reassignClass as schemaReassignClass } from "../../util/schema.js";
import { getApplicableEntities, getApplicableTypes } from "../../util/type.js";

export function reassignClass(file: ifcopenshell.File, product: ifcopenshell.EntityInstance, options: { ifcClass?: string; predefinedType?: string; occurrenceClass?: string; } = {}): ifcopenshell.EntityInstance {
  let { ifcClass = "IfcBuildingElementProxy", predefinedType = null, occurrenceClass = null, } = options;
  const usecase = new Usecase();
  usecase.file = file;
  return usecase.execute(product, ifcClass, predefinedType, occurrenceClass);
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  execute(product: ifcopenshell.EntityInstance, ifcClass: string, predefinedType: string, occurrenceClass: string): ifcopenshell.EntityInstance {
    let isTypeProductAfter: any, schema: any;
    this.occurrence_class = occurrenceClass;
    const wasTypeProductBefore = product.isA("IfcTypeProduct");
    this.schema = schema = ifcopenshell.schemaByName(this.file.schema());
    isTypeProductAfter = schema.declarationByName(ifcClass).isA("IfcTypeProduct");
    if ((wasTypeProductBefore === isTypeProductAfter)) {
      return this.simpleReassignment(product, ifcClass, predefinedType);
    }
    const switchType = (isTypeProductAfter ? "occurrence_to_type" : "type_to_occurrence");
    return this.switchBetweenClassTypes(product, switchType, ifcClass, predefinedType);
  }

  switchBetweenClassTypes(element: any, switchType: string, ifcClass: string, predefinedType: string): ifcopenshell.EntityInstance {
    let pset: any, psetsToReassign: any, rep: any;
    psetsToReassign = [];
    const representations = Array.from<any>(getRepresentationsIter(element));
    for (rep of representations) {
      if ((switchType === "type_to_occurrence")) {
        rep = resolveRepresentation(rep);
      }
      unassignRepresentation(this.file, element, rep);
    }
    if ((switchType === "type_to_occurrence")) {
      const occurrences = getTypes(element);
      psetsToReassign = (element.HasPropertySets ?? []);
      element = this.reassignClass(element, ifcClass, predefinedType);
      unassignType(this.file, occurrences);
    } else {
      const elementType = getType(element);
      if (elementType) {
        unassignType(this.file, [element]);
      }
      if (getContainer(element)) {
        unassignContainer(this.file, [element]);
      } else if (getAggregate(element)) {
        unassignObject(this.file, [element]);
      }
      const psets = getPsets(element);
      for (const psetName of Object.keys(psets)) {
        pset = this.file.byId(psets[psetName]["id"]);
        psetsToReassign.push(pset);
        unassignPset(this.file, [element], pset);
      }
      element = this.reassignClass(element, ifcClass, predefinedType);
    }
    for (pset of psetsToReassign) {
      assignPset(this.file, [element], pset);
    }
    for (rep of representations) {
      assignRepresentation(this.file, element, rep);
    }
    if (((t: any) => !(t) ? t : representations)((switchType === "type_to_occurrence"))?.length > 0) {
      editObjectPlacement(this.file, element);
    }
    return element;
  }

  simpleReassignment(element: any, ifcClass: string, predefinedType: string): ifcopenshell.EntityInstance {
    let occurrence: any, occurrenceClass: any;
    element = this.reassignClass(element, ifcClass, predefinedType);
    if (element.isA("IfcTypeProduct")) {
      if (this.occurrence_class) {
        occurrenceClass = this.occurrence_class;
      } else {
        occurrenceClass = getApplicableEntities(ifcClass, { schema: this.file.schema() })[0].ifc_class;
      }
      if (!(!(this.schema.declarationByName(occurrenceClass).isA("IfcTypeProduct")))) throw new Error(`Unexpected occurrence_class: '${occurrenceClass}' / '${this.occurrence_class}'.`);
      for (occurrence of getTypes(element)) {
        this.reassignClass(occurrence, occurrenceClass, predefinedType);
      }
    } else {
      let elementType = getType(element);
      if (elementType) {
        const ifcClass_ = ((r: IteratorResult<any>) => { if (r.done) throw new Error("StopIteration"); return r.value; })(getApplicableTypes(ifcClass, { schema: this.file.schema() })[Symbol.iterator]().next());
        elementType = this.reassignClass(elementType, ifcClass_, predefinedType);
        ifcClass = element.isA();
        for (occurrence of getTypes(elementType)) {
          if ((occurrence === element)) {
            continue;
          }
          this.reassignClass(occurrence, ifcClass, predefinedType);
        }
      }
    }
    return element;
  }

  reassignClass(element: any, ifcClass: string, predefinedType: string): ifcopenshell.EntityInstance {
    element = schemaReassignClass(this.file, element, ifcClass);
    if ((predefinedType && ("PredefinedType" in Object(element)))) {
      try {
        element.PredefinedType = predefinedType;
      } catch (error) {
        element.PredefinedType = "USERDEFINED";
        if (element.isA("IfcTypeProduct")) {
          element.ElementType = predefinedType;
        } else {
          element.ObjectType = predefinedType;
        }
      }
    }
    return element;
  }

}
