// Transpiled from src/ifcopenshell-python/ifcopenshell/api/cogo/add_survey_point.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_spatial_assign_container from "../../api/spatial/assign_container.js";
import * as util_representation from "../../util/representation.js";

export function addSurveyPoint(file: ifcopenshell.File, surveyPoint: ifcopenshell.EntityInstance, options: { site?: any; } = {}): ifcopenshell.EntityInstance {
  let { site = null, } = options;
  const context = util_representation.getContext(file, "Model", { subcontext: "Annotation", targetView: "MODEL_VIEW" });
  const shapeRepresentation = file.create("IfcShapeRepresentation", { ContextOfItems: context, RepresentationIdentifier: "Annotation", RepresentationType: "Point", Items: [surveyPoint] });
  const representation = file.create("IfcProductDefinitionShape", { Representations: [shapeRepresentation] });
  const annotation = file.create("IfcAnnotation", { ...[ifcopenshell.guid.new()], ObjectPlacement: context.WorldCoordinateSystem, Representation: representation, PredefinedType: "SURVEY" });
  if ((site == null)) {
    site = file.byType("IfcSite")[0];
  }
  api_spatial_assign_container.assignContainer(file, [annotation], site);
  return annotation;
}
