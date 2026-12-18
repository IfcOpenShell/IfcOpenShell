// Transpiled from src/ifcopenshell-python/ifcopenshell/api/root/reassign_class.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_aggregate_unassign_object from "../../api/aggregate/unassign_object.js";
import * as api_geometry_assign_representation from "../../api/geometry/assign_representation.js";
import * as api_geometry_edit_object_placement from "../../api/geometry/edit_object_placement.js";
import * as api_geometry_unassign_representation from "../../api/geometry/unassign_representation.js";
import * as api_pset_assign_pset from "../../api/pset/assign_pset.js";
import * as api_pset_unassign_pset from "../../api/pset/unassign_pset.js";
import * as api_spatial_unassign_container from "../../api/spatial/unassign_container.js";
import * as api_type_unassign_type from "../../api/type/unassign_type.js";
import * as util_element from "../../util/element.js";
import * as util_representation from "../../util/representation.js";
import * as util_schema from "../../util/schema.js";
import * as util_type from "../../util/type.js";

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
    const representations = Array.from<any>(util_representation.getRepresentationsIter(element));
    for (rep of representations) {
      if ((switchType === "type_to_occurrence")) {
        rep = util_representation.resolveRepresentation(rep);
      }
      api_geometry_unassign_representation.unassignRepresentation(this.file, element, rep);
    }
    if ((switchType === "type_to_occurrence")) {
      const occurrences = util_element.getTypes(element);
      psetsToReassign = (element.HasPropertySets ?? []);
      element = this.reassignClass(element, ifcClass, predefinedType);
      api_type_unassign_type.unassignType(this.file, occurrences);
    } else {
      const elementType = util_element.getType(element);
      if (elementType) {
        api_type_unassign_type.unassignType(this.file, [element]);
      }
      if (util_element.getContainer(element)) {
        api_spatial_unassign_container.unassignContainer(this.file, [element]);
      } else if (util_element.getAggregate(element)) {
        api_aggregate_unassign_object.unassignObject(this.file, [element]);
      }
      const psets = util_element.getPsets(element);
      for (const psetName of Object.keys(psets)) {
        pset = this.file.byId(psets[psetName]["id"]);
        psetsToReassign.push(pset);
        api_pset_unassign_pset.unassignPset(this.file, [element], pset);
      }
      element = this.reassignClass(element, ifcClass, predefinedType);
    }
    for (pset of psetsToReassign) {
      api_pset_assign_pset.assignPset(this.file, [element], pset);
    }
    for (rep of representations) {
      api_geometry_assign_representation.assignRepresentation(this.file, element, rep);
    }
    if (((t: any) => !(t) ? t : representations)((switchType === "type_to_occurrence"))?.length > 0) {
      api_geometry_edit_object_placement.editObjectPlacement(this.file, element);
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
        occurrenceClass = util_type.getApplicableEntities(ifcClass, { schema: this.file.schema() })[0].ifc_class;
      }
      if (!(!(this.schema.declarationByName(occurrenceClass).isA("IfcTypeProduct")))) throw new Error(`Unexpected occurrence_class: '${occurrenceClass}' / '${this.occurrence_class}'.`);
      for (occurrence of util_element.getTypes(element)) {
        this.reassignClass(occurrence, occurrenceClass, predefinedType);
      }
    } else {
      let elementType = util_element.getType(element);
      if (elementType) {
        const ifcClass_ = ((r: IteratorResult<any>) => { if (r.done) throw new Error("StopIteration"); return r.value; })(util_type.getApplicableTypes(ifcClass, { schema: this.file.schema() })[Symbol.iterator]().next());
        elementType = this.reassignClass(elementType, ifcClass_, predefinedType);
        ifcClass = element.isA();
        for (occurrence of util_element.getTypes(elementType)) {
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
    element = util_schema.reassignClass(this.file, element, ifcClass);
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
