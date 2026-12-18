// Transpiled from src/ifcopenshell-python/ifcopenshell/util/classification.py by src/transpiler.

import * as ifcopenshell from "../index.js";

import * as util_element from "../util/element.js";

export function getReferences(element: ifcopenshell.EntityInstance, options: { shouldInherit?: any; } = {}): Set<ifcopenshell.EntityInstance> {
  let { shouldInherit = true, } = options;
  let references: any, result: any;
  let results = new Set<any>();
  if (!(element.isA("IfcRoot"))) {
    if ((((references = ("HasExternalReferences" in Object(element) ? element["HasExternalReferences"] : null)) != null) || ((references = ("HasExternalReference" in Object(element) ? element["HasExternalReference"] : null)) != null))) {
      return new Set<any>(Array.from<any>(references).map((r: any) => (r.RelatingReference)));
    }
  }
  if ((shouldInherit && element.isA("IfcObject"))) {
    const elementType = util_element.getType(element);
    if ((elementType && (elementType !== element))) {
      results = getReferences(elementType);
    }
  }
  const occurrenceResults = new Set<any>(Array.from<any>(("HasAssociations" in Object(element) ? element["HasAssociations"] : [])).filter((r: any) => r.isA("IfcRelAssociatesClassification")).map((r: any) => (r.RelatingClassification)));
  if ((results?.size ?? 0) > 0) {
    const typeReferencesPerSystem = new Map<any, any>();
    const occurrenceReferencesPerSystem = new Map<any, any>();
    for (result of results) {
      (typeReferencesPerSystem.has(getClassification(result)) ? typeReferencesPerSystem : typeReferencesPerSystem.set(getClassification(result), [])).get(getClassification(result)).push(result);
    }
    for (result of occurrenceResults) {
      (occurrenceReferencesPerSystem.has(getClassification(result)) ? occurrenceReferencesPerSystem : occurrenceReferencesPerSystem.set(getClassification(result), [])).get(getClassification(result)).push(result);
    }
    occurrenceReferencesPerSystem.forEach((v: any, k: any) => typeReferencesPerSystem.set(k, v));
    results = new Set<any>();
    for (const values of [...typeReferencesPerSystem.values()]) {
      Array.from<any>(values).map((v: any) => (results.add(v)));
    }
    return results;
  }
  return occurrenceResults;
}

export function getClassification(reference: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  if (reference.isA("IfcClassification")) {
    return reference;
  }
  return ((reference.ReferencedSource != null) ? getClassification(reference.ReferencedSource) : null);
}

export function getInheritedReferences(reference: ifcopenshell.EntityInstance | null): Array<ifcopenshell.EntityInstance> {
  const results = [];
  while (true) {
    if ((!(reference) || reference.isA("IfcClassification"))) {
      break;
    }
    results.push(reference);
    reference = reference.ReferencedSource;
  }
  return results;
}

export function getClassificationData(file: ifcopenshell.File): [Array<any>, string] | null {
  let data: any, reference: any;
  if ((!(file) || !(file.byType("IfcClassification").length > 0))) {
    return [[], ""];
  }
  const classification = file.byType("IfcClassification")[0];
  const classificationName = classification.Name;
  function processReferences(reference: any): any {
    const data = reference.getInfo();
    delete data["ReferencedSource"];
    data["referenced_source"] = (reference.ReferencedSource ? reference.ReferencedSource.id() : null);
    data["has_references"] = Boolean(reference.HasReferences?.length > 0);
    data["references"] = (reference.HasReferences?.length > 0 ? reference.HasReferences.map((ref: any) => (processReferences(ref))) : []);
    return data;
  }

  const classificationData = classification.HasReferences.map((reference: any) => (processReferences(reference)));
  return [classificationData, classificationName];
}
