// Transpiled from src/ifcopenshell-python/ifcopenshell/api/cogo/assign_survey_point.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function assignSurveyPoint(annotation: ifcopenshell.EntityInstance, surveyPoint: ifcopenshell.EntityInstance): any {
  annotation.Representation.Representations[0].Items = [surveyPoint];
  return null;
}
