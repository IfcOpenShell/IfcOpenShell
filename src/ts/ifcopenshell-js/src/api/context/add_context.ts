// Transpiled from src/ifcopenshell-python/ifcopenshell/api/context/add_context.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function addContext(file: ifcopenshell.File, options: { contextType?: string; contextIdentifier?: string; targetView?: string; targetScale?: number | null; parent?: ifcopenshell.EntityInstance | null; } = {}): ifcopenshell.EntityInstance {
  let { contextType = null, contextIdentifier = null, targetView = null, targetScale = null, parent = null, } = options;
  const usecase = new Usecase();
  usecase.file = file;
  return usecase.execute(contextType, contextIdentifier, targetView, targetScale, parent);
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  execute(contextType: string, contextIdentifier: string, targetView: string, targetScale: number | null, parent: ifcopenshell.EntityInstance | null): ifcopenshell.EntityInstance {
    let context: any, contexts: any, origin: any;
    if (!(parent)) {
      if ((contextType === "Plan")) {
        origin = this.create2dOrigin();
        context = this.file.create("IfcGeometricRepresentationContext", [null, contextType, 2, 1e-05, origin]);
      } else {
        origin = this.create3dOrigin();
        context = this.file.create("IfcGeometricRepresentationContext", [null, contextType, 3, 1e-05, origin]);
      }
      const project = this.file.byType("IfcProject")[0];
      if (project.RepresentationContexts?.length > 0) {
        contexts = Array.from<any>(project.RepresentationContexts);
      } else {
        contexts = [];
      }
      contexts.push(context);
      project.RepresentationContexts = contexts;
      return context;
    }
    return this.file.create("IfcGeometricRepresentationSubContext", { ContextIdentifier: contextIdentifier, ContextType: contextType, ParentContext: parent, TargetView: targetView, TargetScale: targetScale });
  }

  create3dOrigin(): ifcopenshell.EntityInstance {
    return this.file.create("IfcAxis2Placement3D", [this.file.create("IfcCartesianPoint", [[0.0, 0.0, 0.0]]), this.file.create("IfcDirection", [[0.0, 0.0, 1.0]]), this.file.create("IfcDirection", [[1.0, 0.0, 0.0]])]);
  }

  create2dOrigin(): ifcopenshell.EntityInstance {
    return this.file.create("IfcAxis2Placement2D", [this.file.create("IfcCartesianPoint", [[0.0, 0.0]]), this.file.create("IfcDirection", [[1.0, 0.0]])]);
  }

}
