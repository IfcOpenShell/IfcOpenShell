// Transpiled from src/ifcopenshell-python/ifcopenshell/util/representation.py by src/transpiler.

import * as ifcopenshell from "../index.js";

import * as derived from "../helpers/derived.js";
import * as ndarray from "../helpers/ndarray.js";
import * as np from "numpy-ts";
import * as util_placement from "../util/placement.js";
import * as util_shape from "../util/shape.js";

export type CONTEXT_TYPE = "Model" | "Plan" | "NotDefined";

export type REPRESENTATION_IDENTIFIER = "CoG" | "Box" | "Annotation" | "Axis" | "FootPrint" | "Profile" | "Surface" | "Reference" | "Body" | "Body-Fallback" | "Clearance" | "Lighting";

export type TARGET_VIEW = "ELEVATION_VIEW" | "GRAPH_VIEW" | "MODEL_VIEW" | "PLAN_VIEW" | "REFLECTED_PLAN_VIEW" | "SECTION_VIEW" | "SKETCH_VIEW" | "USERDEFINED" | "NOTDEFINED";

export function getContext(ifcFile: ifcopenshell.File, context: string, options: { subcontext?: string; targetView?: string; } = {}): ifcopenshell.EntityInstance | null {
  let { subcontext = null, targetView = null, } = options;
  let elements: any;
  if ((subcontext || targetView)) {
    elements = ifcFile.byType("IfcGeometricRepresentationSubContext");
  } else {
    elements = ifcFile.byTypeExclSubtypes("IfcGeometricRepresentationContext");
  }
  for (const element of elements) {
    if ((context && (element.ContextType !== context))) {
      continue;
    }
    if ((subcontext && (element["ContextIdentifier"] !== subcontext))) {
      continue;
    }
    if ((targetView && (element["TargetView"] !== targetView))) {
      continue;
    }
    return element;
  }
  return null;
}

export function isRepresentationOfContext(representation: ifcopenshell.EntityInstance, context: any, options: { subcontext?: string; targetView?: string; } = {}): boolean {
  let { subcontext = null, targetView = null, } = options;
  if ((context instanceof ifcopenshell.EntityInstance)) {
    return (representation.ContextOfItems === context);
  }
  if ((targetView != null)) {
    return (representation.ContextOfItems.isA("IfcGeometricRepresentationSubContext") && (representation.ContextOfItems.TargetView === targetView) && (representation.ContextOfItems.ContextIdentifier === subcontext) && (representation.ContextOfItems.ContextType === context));
  } else if ((subcontext != null)) {
    return (representation.ContextOfItems.isA("IfcGeometricRepresentationSubContext") && (representation.ContextOfItems.ContextIdentifier === subcontext) && (representation.ContextOfItems.ContextType === context));
  }
  return (representation.ContextOfItems.ContextType === context);
}

export function getRepresentationsIter(element: ifcopenshell.EntityInstance): any[] {
  let maps: any, r: any, rep: any;
  const yielded: any[] = [];
  if ((element.isA("IfcProduct") && (rep = element.Representation))) {
    for (r of rep.Representations) {
      yielded.push(r);
    }
  } else if (((t: any) => !(t) ? t : (maps = element.RepresentationMaps))(element.isA("IfcTypeProduct"))?.length > 0) {
    for (r of maps) {
      yielded.push(r.MappedRepresentation);
    }
  }
  return yielded;
}

export function getRepresentation(element: ifcopenshell.EntityInstance, context: ifcopenshell.EntityInstance | CONTEXT_TYPE, options: { subcontext?: string; targetView?: string; } = {}): ifcopenshell.EntityInstance | null {
  let { subcontext = null, targetView = null, } = options;
  for (const r of getRepresentationsIter(element)) {
    if (isRepresentationOfContext(r, context, { subcontext, targetView })) {
      return r;
    }
  }
  return null;
}

export function guessType(items: Array<ifcopenshell.EntityInstance>): string | null {
  if (Array.from<any>(items.map((i: any) => ((i.isA("IfcMappedItem") ? true : false)))).every(Boolean)) {
    return "MappedRepresentation";
  } else if (Array.from<any>(items.map((i: any) => (((i.isA("IfcPoint") || i.isA("IfcCartesianPointList")) ? true : false)))).every(Boolean)) {
    return "Point";
  } else if (Array.from<any>(items.map((i: any) => ((i.isA("IfcCartesianPointList3d") ? true : false)))).every(Boolean)) {
    return "PointCloud";
  } else if (Array.from<any>(items.map((i: any) => (((i.isA("IfcCurve") && (derived.dim(i) === 2)) ? true : false)))).every(Boolean)) {
    return "Curve2D";
  } else if (Array.from<any>(items.map((i: any) => (((i.isA("IfcCurve") && (derived.dim(i) === 3)) ? true : false)))).every(Boolean)) {
    return "Curve3D";
  } else if (Array.from<any>(items.map((i: any) => ((i.isA("IfcCurve") ? true : false)))).every(Boolean)) {
    return "Curve";
  } else if (Array.from<any>(items.map((i: any) => ((i.isA("IfcSegment") ? true : false)))).every(Boolean)) {
    return "Segment";
  } else if (Array.from<any>(items.map((i: any) => (((i.isA("IfcSurface") && (derived.dim(i) === 2)) ? true : false)))).every(Boolean)) {
    return "Surface2D";
  } else if (Array.from<any>(items.map((i: any) => (((i.isA("IfcSurface") && (derived.dim(i) === 3)) ? true : false)))).every(Boolean)) {
    return "Surface3D";
  } else if (Array.from<any>(items.map((i: any) => ((i.isA("IfcSurface") ? true : false)))).every(Boolean)) {
    return "Surface";
  } else if (Array.from<any>(items.map((i: any) => ((i.isA("IfcSectionedSurface") ? true : false)))).every(Boolean)) {
    return "SectionedSurface";
  } else if (Array.from<any>(items.map((i: any) => ((i.isA("IfcAnnotationFillArea") ? true : false)))).every(Boolean)) {
    return "FillArea";
  } else if (Array.from<any>(items.map((i: any) => ((i.isA("IfcTextLiteral") ? true : false)))).every(Boolean)) {
    return "Text";
  } else if (Array.from<any>(items.map((i: any) => ((i.isA("IfcBSplineSurface") ? true : false)))).every(Boolean)) {
    return "AdvancedSurface";
  } else if (Array.from<any>(items.map((i: any) => (((i.isA("IfcGeometricSet") || i.isA("IfcPoint") || i.isA("IfcCurve") || i.isA("IfcSurface")) ? true : false)))).every(Boolean)) {
    return "GeometricSet";
  } else if (Array.from<any>(items.map((i: any) => (((i.isA("IfcGeometricCurveSet") || (i.isA("IfcGeometricSet") && Array.from<any>(i.Elements.map((e: any) => (e.isA("IfcSurface")))).every(Boolean)) || i.isA("IfcPoint") || i.isA("IfcCurve")) ? true : false)))).every(Boolean)) {
    return "GeometricCurveSet";
  } else if (Array.from<any>(items.map((i: any) => (((i.isA("IfcPoint") || i.isA("IfcCurve") || i.isA("IfcGeometricCurveSet") || i.isA("IfcAnnotationFillArea") || i.isA("IfcTextLiteral")) ? true : false)))).every(Boolean)) {
    return "Annotation2D";
  } else if (Array.from<any>(items.map((i: any) => ((i.isA("IfcTessellatedItem") ? true : false)))).every(Boolean)) {
    return "Tessellation";
  } else if (Array.from<any>(items.map((i: any) => (((i.isA("IfcTessellatedItem") || i.isA("IfcShellBasedSurfaceModel") || i.isA("IfcFaceBasedSurfaceModel")) ? true : false)))).every(Boolean)) {
    return "SurfaceModel";
  } else if (Array.from<any>(items.map((i: any) => ((((i.isA() === "IfcExtrudedAreaSolid") || (i.isA() === "IfcRevolvedAreaSolid")) ? true : false)))).every(Boolean)) {
    return "SweptSolid";
  } else if (Array.from<any>(items.map((i: any) => ((i.isA("IfcSolidModel") ? true : false)))).every(Boolean)) {
    return "SolidModel";
  } else if (Array.from<any>(items.map((i: any) => (((i.isA("IfcTessellatedItem") || i.isA("IfcShellBasedSurfaceModel") || i.isA("IfcFaceBasedSurfaceModel") || i.isA("IfcSolidModel")) ? true : false)))).every(Boolean)) {
    return "SurfaceOrSolidModel";
  } else if (Array.from<any>(items.map((i: any) => (((i.isA("IfcSweptAreaSolid") || i.isA("IfcSweptDiskSolid") || i.isA("IfcSectionedSolidHorizontal")) ? true : false)))).every(Boolean)) {
    return "AdvancedSweptSolid";
  } else if (Array.from<any>(items.map((i: any) => (((i.isA("IfcCsgSolid") || i.isA("IfcBooleanClippingResult")) ? true : false)))).every(Boolean)) {
    return "Clipping";
  } else if (Array.from<any>(items.map((i: any) => (((i.isA("IfcBooleanResult") || i.isA("IfcCsgPrimitive3d") || i.isA("IfcCsgSolid")) ? true : false)))).every(Boolean)) {
    return "CSG";
  } else if (Array.from<any>(items.map((i: any) => ((i.isA("IfcFacetedBrep") ? true : false)))).every(Boolean)) {
    return "Brep";
  } else if (Array.from<any>(items.map((i: any) => ((i.isA("IfcManifoldSolidBrep") ? true : false)))).every(Boolean)) {
    return "AdvancedBrep";
  } else if (Array.from<any>(items.map((i: any) => ((i.isA("IfcBoundingBox") ? true : false)))).every(Boolean)) {
    return "BoundingBox";
  } else if (Array.from<any>(items.map((i: any) => ((i.isA("IfcSectionedSpine") ? true : false)))).every(Boolean)) {
    return "SectionedSpine";
  } else if (Array.from<any>(items.map((i: any) => ((i.isA("IfcLightSource") ? true : false)))).every(Boolean)) {
    return "LightSource";
  } else if (Array.from<any>(items.map((i: any) => ((i.isA("IfcVertex") ? true : false)))).every(Boolean)) {
    return "Vertex";
  } else if (Array.from<any>(items.map((i: any) => ((i.isA("IfcEdge") ? true : false)))).every(Boolean)) {
    return "Edge";
  } else if (Array.from<any>(items.map((i: any) => ((i.isA("IfcPath") ? true : false)))).every(Boolean)) {
    return "Path";
  } else if (Array.from<any>(items.map((i: any) => ((i.isA("IfcFace") ? true : false)))).every(Boolean)) {
    return "Face";
  } else if (Array.from<any>(items.map((i: any) => ((i.isA("IfcOpenShell") ? true : false)))).every(Boolean)) {
    return "Shell";
  }
  return null;
}

export function resolveRepresentation(representation: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  let mappedRep: any;
  if ((((representation.Items ?? []).length === 1) && representation.Items[0].isA("IfcMappedItem") && (mappedRep = representation.Items[0].MappingSource.MappedRepresentation))) {
    return resolveRepresentation(mappedRep);
  }
  return representation;
}

export type ResolvedItemDict = {
  matrix: np.NDArray;
  item: ifcopenshell.EntityInstance;
};

export function resolveItems(representation: ifcopenshell.EntityInstance, options: { matrix?: any; } = {}): Array<ResolvedItemDict> {
  let { matrix = null, } = options;
  let results: any;
  if ((matrix == null)) {
    matrix = (np.eye(4) as np.NDArray);
  }
  results = [];
  for (const item of (representation.Items ?? [])) {
    if (item.isA("IfcMappedItem")) {
      let repMatrix = util_placement.getMappeditemTransformation(item);
      if (!(np.allclose(repMatrix, (np.eye(4) as np.NDArray)))) {
        repMatrix = np.matmul(repMatrix, matrix.copy());
      }
      results.push(...(resolveItems(item.MappingSource.MappedRepresentation, { matrix: repMatrix }) as any));
    } else {
      results.push(({ matrix: matrix.copy(), item }));
    }
  }
  return results;
}

export function resolveBaseItems(representation: ifcopenshell.EntityInstance): any[] {
  let queue: any;
  const yielded: any[] = [];
  queue = Array.from<any>(representation.Items);
  while (queue.length > 0) {
    const item = queue.pop();
    if (item.isA("IfcMappedItem")) {
      yielded.push(...resolveBaseItems(item.MappingSource.MappedRepresentation));
    } else if (item.isA("IfcBooleanResult")) {
      queue.push(item.FirstOperand);
      queue.push(item.SecondOperand);
    } else {
      yielded.push(item);
    }
  }
  return yielded;
}

export function getPrioritisedContexts(ifcFile: ifcopenshell.File): Array<ifcopenshell.EntityInstance> {
  let priority: any;
  const typePriority = ["Model", "Plan", "Annotation"];
  const identifierPriority = ["Body", "Body-FallBack", "Facetation", "FootPrint", "Profile", "Surface", "Reference", "Axis", "Clearance", "Box", "Lighting", "Annotation", "CoG"];
  const targetViewPriority = ["MODEL_VIEW", "PLAN_VIEW", "REFLECTED_PLAN_VIEW", "ELEVATION_VIEW", "SECTION_VIEW", "GRAPH_VIEW", "SKETCH_VIEW", "USERDEFINED", "NOTDEFINED"];
  function sortContext(context: ifcopenshell.EntityInstance): Array<number> {
    const priority = [];
    if (typePriority.includes(context.ContextType)) {
      priority.push((typePriority.length - typePriority.indexOf(context.ContextType)));
    } else {
      priority.push(0);
    }
    if (identifierPriority.includes(context.ContextIdentifier)) {
      priority.push((identifierPriority.length - identifierPriority.indexOf(context.ContextIdentifier)));
    } else {
      priority.push(0);
    }
    if (targetViewPriority.includes(("TargetView" in Object(context) ? context["TargetView"] : null))) {
      priority.push((targetViewPriority.length - targetViewPriority.indexOf(context.TargetView)));
    } else {
      priority.push(0);
    }
    priority.push((("TargetScale" in Object(context) ? context["TargetScale"] : null) || 0));
    return (Array.from<any>(priority) as any);
  }

  return [...ifcFile.byType("IfcGeometricRepresentationContext")].sort((a: any, b: any) => { const x = (sortContext)(b), y = (sortContext)(a); for (let i = 0; i < x.length; i++) { if (x[i] < y[i]) return -1; if (x[i] > y[i]) return 1; } return x.length - y.length; });
}

export function getPartOfProduct(element: ifcopenshell.EntityInstance, context: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null {
  let maps: any;
  if (element.isA("IfcProduct")) {
    return element.Representation;
  } else if ((element.isA("IfcTypeProduct") && (element.file().schema() !== "IFX2X3"))) {
    if ((maps = element.RepresentationMaps.filter((r: any) => (r.MappedRepresentation.ContextOfItems === context))).length > 0) {
      return maps[0];
    }
  }
  return null;
}

export function getItemShapeAspect(representation: ifcopenshell.EntityInstance, item: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null {
  let ofShapeAspect: any;
  for (const inverse of item.file().getInverse(item)) {
    if (((t: any) => !(t) ? t : ((t: any) => !(t) ? t : (ofShapeAspect = inverse.OfShapeAspect))((inverse.ContextOfItems === representation.ContextOfItems)))(inverse.isA("IfcShapeRepresentation"))?.length > 0) {
      return ofShapeAspect[0];
    }
  }
  return null;
}

export function getMaterialStyle(material: ifcopenshell.EntityInstance, context: ifcopenshell.EntityInstance, options: { ifcClass?: string; } = {}): ifcopenshell.EntityInstance | null {
  let { ifcClass = "IfcSurfaceStyle", } = options;
  let definitionRepresentation: any;
  if ((definitionRepresentation = material.HasRepresentation).length > 0) {
    for (const styledRep of definitionRepresentation[0].Representations) {
      if ((styledRep.ContextOfItems === context)) {
        for (const item of styledRep.Items) {
          for (const style of item.Styles) {
            if (style.isA(ifcClass)) {
              return style;
            }
          }
        }
      }
    }
  }
  return null;
}

export function getReferenceLine(wall: ifcopenshell.EntityInstance, options: { fallbackLength?: number; } = {}): Array<np.NDArray> {
  let { fallbackLength = 1.0, } = options;
  let axis: any, extrusions: any, points: any, x: any;
  if ((axis = getRepresentation(wall, "Plan", { subcontext: "Axis", targetView: "GRAPH_VIEW" }))) {
    for (const item of resolveRepresentation(axis).Items) {
      if (item.isA("IfcPolyline")) {
        points = Array.from<any>(item.Points).map((p: any) => (p[0]));
      } else if (item.isA("IfcIndexedPolyCurve")) {
        points = item.Points.CoordList;
      } else {
        continue;
      }
      if ((points[0][0] < points[1][0])) {
        return [np.asarray(points[0]), np.asarray(points[1])];
      }
      return [np.asarray(points[1]), np.asarray(points[0])];
    }
  } else if ((extrusions = util_shape.getBaseExtrusions(wall))?.length > 0) {
    for (const extrusion of extrusions) {
      const profile = extrusion.SweptArea;
      const curve = ("OuterCurve" in Object(profile) ? profile["OuterCurve"] : null);
      if (!(curve)) {
        continue;
      } else if (curve.isA("IfcPolyline")) {
        x = Array.from<any>(curve.Points).map((p: any) => (p[0][0]));
      } else if (curve.isA("IfcIndexedPolyCurve")) {
        x = curve.Points.CoordList.map((p: any) => (p[0]));
      } else {
        continue;
      }
      return [ndarray.asarray([Math.min(...x), 0.0]), ndarray.asarray([Math.max(...x), 0.0])];
    }
  }
  return [np.asarray([0.0, 0.0]), np.asarray([fallbackLength, 0.0])];
}
