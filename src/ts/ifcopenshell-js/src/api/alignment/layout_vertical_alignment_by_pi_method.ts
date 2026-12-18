// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/layout_vertical_alignment_by_pi_method.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_alignment_create_layout_segment from "../../api/alignment/create_layout_segment.js";

export function layoutVerticalAlignmentByPiMethod(file: ifcopenshell.File, layout: ifcopenshell.EntityInstance, vpoints: Array<Array<number>>, lengths: Array<number>): void {
  let designParameters: any, gradientLength: any, xPBG: any, xPFG: any, xPVI: any, yPBG: any, yPFG: any, yPVI: any;
  if (!(((vpoints.length - 2) === lengths.length))) {
    throw new Error("lengths should have two fewer elements that vpoints");
  }
  [xPBG, yPBG] = vpoints[0];
  [xPVI, yPVI] = vpoints[1];
  let i = 1;
  for (const length of lengths) {
    const dxBG = (xPVI - xPBG);
    const dyBG = (yPVI - yPBG);
    const startSlope = Math.tan(Math.atan2(dyBG, dxBG));
    i += 1;
    [xPFG, yPFG] = vpoints[i];
    const dxFG = (xPFG - xPVI);
    const dyFG = (yPFG - yPVI);
    const endSlope = Math.tan(Math.atan2(dyFG, dxFG));
    const xEVC = (xPVI + (length / 2.0));
    const yEVC = (yPVI + ((endSlope * length) / 2.0));
    gradientLength = (dxBG - (length / 2.0));
    if ((0.001 < gradientLength)) {
      designParameters = file.create("IfcAlignmentVerticalSegment", { StartTag: null, EndTag: null, StartDistAlong: xPBG, HorizontalLength: gradientLength, StartHeight: yPBG, StartGradient: startSlope, EndGradient: startSlope, RadiusOfCurvature: null, PredefinedType: "CONSTANTGRADIENT" });
      api_alignment_create_layout_segment.createLayoutSegment(file, layout, designParameters);
    }
    if ((0.0 < length)) {
      const k = ((endSlope - startSlope) / length);
      const xBVC = (xPVI - (length / 2.0));
      const yBVC = (yPVI - ((startSlope * length) / 2.0));
      designParameters = file.create("IfcAlignmentVerticalSegment", { StartTag: null, EndTag: null, StartDistAlong: xBVC, HorizontalLength: length, StartHeight: yBVC, StartGradient: startSlope, EndGradient: endSlope, RadiusOfCurvature: (1 / k), PredefinedType: "PARABOLICARC" });
      api_alignment_create_layout_segment.createLayoutSegment(file, layout, designParameters);
    }
    xPBG = xEVC;
    yPBG = yEVC;
    xPVI = xPFG;
    yPVI = yPFG;
  }
  const dx = (xPVI - xPBG);
  const dy = (yPVI - yPBG);
  const slope = Math.tan(Math.atan2(dy, dx));
  gradientLength = dx;
  if ((0.001 < gradientLength)) {
    designParameters = file.create("IfcAlignmentVerticalSegment", { StartTag: null, EndTag: null, StartDistAlong: xPBG, HorizontalLength: gradientLength, StartHeight: yPBG, StartGradient: slope, EndGradient: slope, RadiusOfCurvature: null, PredefinedType: "CONSTANTGRADIENT" });
    api_alignment_create_layout_segment.createLayoutSegment(file, layout, designParameters);
  }
}
