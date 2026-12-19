// Transpiled from src/ifcopenshell-python/ifcopenshell/util/constraint.py by src/transpiler.

import * as ifcopenshell from "../index.js";

export function getConstraints(product: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  const constraints = [];
  for (const rel of (product.HasAssociations ?? [])) {
    if (rel.isA("IfcRelAssociatesConstraint")) {
      constraints.push(rel.RelatingConstraint);
    }
  }
  return constraints;
}

export function getConstrainedElements(constraint: ifcopenshell.EntityInstance): Set<ifcopenshell.EntityInstance> {
  const elements = new Set<any>();
  for (const rel of constraint.file().getInverse(constraint)) {
    if (rel.isA("IfcRelAssociatesConstraint")) {
      rel.RelatedObjects.forEach((v: any) => elements.add(v));
    }
  }
  return elements;
}

export function getMetrics(constraint: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  const metrics = [];
  for (const metric of (constraint.BenchmarkValues ?? [])) {
    metrics.push(metric);
  }
  return metrics;
}

export function getMetricReference(metric: ifcopenshell.EntityInstance, options: { isDeep?: boolean; } = {}): string | null {
  let { isDeep = true, } = options;
  let path: any;
  function getReferenceAttribute(ref: ifcopenshell.EntityInstance | null, path: string): string | null {
    if (ref) {
      if (isDeep) {
        if (!(path)) {
          path = ref.AttributeIdentifier;
        } else {
          path += (ref.AttributeIdentifier ? `.${ref.AttributeIdentifier}` : "");
        }
        return getReferenceAttribute(ref.InnerReference, path);
      } else {
        return ref.AttributeIdentifier;
      }
    }
    return path;
  }

  const reference = metric.ReferencePath;
  return getReferenceAttribute(reference, "");
}

export function getMetricConstraints(resource: ifcopenshell.EntityInstance, attribute: string): Array<ifcopenshell.EntityInstance> | null {
  const metrics = [];
  for (const constraint of (getConstraints(resource) ?? [])) {
    for (const metric of (getMetrics(constraint) ?? [])) {
      if (((getMetricReference(metric, { isDeep: false }) === attribute) || (getMetricReference(metric, { isDeep: true }) === attribute))) {
        metrics.push(metric);
      }
    }
  }
  if (metrics.length > 0) {
    return metrics;
  }
  return null;
}

export function isHardConstraint(metric: ifcopenshell.EntityInstance): boolean {
  return ((metric.ConstraintGrade === "HARD") && (metric.Benchmark === "EQUALTO"));
}

export function isAttributeLocked(product: ifcopenshell.EntityInstance, attribute: any): boolean {
  let isLocked = false;
  const metrics = getMetricConstraints(product, attribute);
  for (const metric of (metrics ?? [])) {
    if (isHardConstraint(metric)) {
      isLocked = true;
    }
  }
  return isLocked;
}
