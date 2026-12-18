// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/create_layout_segment.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_alignment__add_segment_to_layout from "../../api/alignment/_add_segment_to_layout.js";
import * as np from "numpy-ts";

export function createLayoutSegment(file: ifcopenshell.File, layout: ifcopenshell.EntityInstance, designParameters: ifcopenshell.EntityInstance): np.NDArray | null {
  const expectedTypes = ["IfcAlignmentHorizontal", "IfcAlignmentVertical", "IfcAlignmentCant"];
  if (!(expectedTypes.includes(layout.isA()))) {
    throw new Error(`Expected entity type to be one of ${expectedTypes}, instead received ${layout.isA()}`);
  }
  if ((layout.isA("IfcAlignmentHorizontal") && !(designParameters.isA("IfcAlignmentHorizontalSegment")))) {
    throw new Error("Expected design_parameters to be IfcAlignmentHorizontalSegment");
  } else if ((layout.isA("IfcAlignmentVertical") && !(designParameters.isA("IfcAlignmentVerticalSegment")))) {
    throw new Error("Expected design_parameters to be IfcAlignmentVerticalSegment");
  } else if ((layout.isA("IfcAlignmentCant") && !(designParameters.isA("IfcAlignmentCantSegment")))) {
    throw new Error("Expected design_parameters to be IfcAlignmentCantSegment");
  }
  const segment = file.create("IfcAlignmentSegment", { GlobalId: ifcopenshell.guid.new(), DesignParameters: designParameters });
  const end = api_alignment__add_segment_to_layout._addSegmentToLayout(file, layout, segment);
  return end;
}
