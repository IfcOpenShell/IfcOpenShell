// Transpiled from src/ifcopenshell-python/ifcopenshell/api/cogo/edit_survey_point.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as derived from "../../helpers/derived.js";

export function editSurveyPoint(annotation: ifcopenshell.EntityInstance, x: number, y: number, options: { z?: number; } = {}): any {
  let { z = 0.0, } = options;
  if ((derived.dim(annotation.Representation.Representations[0].Items[0]) === 2)) {
    annotation.Representation.Representations[0].Items[0].Coordinates = [x, y];
  } else {
    annotation.Representation.Representations[0].Items[0].Coordinates = [x, y, z];
  }
  return null;
}
