// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/layout_horizontal_alignment_by_pi_method.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_alignment_create_layout_segment from "../../api/alignment/create_layout_segment.js";
import * as util_unit from "../../util/unit.js";

export function layoutHorizontalAlignmentByPiMethod(file: ifcopenshell.File, layout: ifcopenshell.EntityInstance, hpoints: Array<Array<number>>, radii: Array<number>): void {
  let angleBT: any, designParameters: any, pt: any, tangentRun: any, xBT: any, xFT: any, xPI: any, yBT: any, yFT: any, yPI: any;
  if (!(((hpoints.length - 2) === radii.length))) {
    throw new Error("radii should have two fewer elements that hpoints");
  }
  const angleUnitScale = util_unit.calculateUnitScale(file, { unitType: "PLANEANGLEUNIT" });
  [xBT, yBT] = hpoints[0];
  [xPI, yPI] = hpoints[1];
  let i = 1;
  for (let radius of radii) {
    const dxBT = (xPI - xBT);
    const dyBT = (yPI - yBT);
    angleBT = Math.atan2(dyBT, dxBT);
    const lengthBT = Math.sqrt(((dxBT * dxBT) + (dyBT * dyBT)));
    i += 1;
    [xFT, yFT] = hpoints[i];
    const dxFT = (xFT - xPI);
    const dyFT = (yFT - yPI);
    const angleFT = Math.atan2(dyFT, dxFT);
    const delta = Math.atan2(Math.sin((angleFT - angleBT)), Math.cos((angleFT - angleBT)));
    if (((delta === 0.0) && (radius !== 0.0))) {
      throw new Error(`PI ${(i - 1)}: deflection angle is zero; a curve cannot be fitted where the alignment goes straight on`);
    }
    const tangent = Math.abs((radius * Math.tan((delta / 2))));
    const lc = Math.abs((radius * delta));
    if ((delta !== 0.0)) {
      radius *= (delta / Math.abs(delta));
    }
    const xPC = (xPI - (tangent * Math.cos(angleBT)));
    const yPC = (yPI - (tangent * Math.sin(angleBT)));
    const xPT = (xPI + (tangent * Math.cos(angleFT)));
    const yPT = (yPI + (tangent * Math.sin(angleFT)));
    tangentRun = (lengthBT - tangent);
    if ((0.001 < tangentRun)) {
      pt = file.create("IfcCartesianPoint", { Coordinates: [xBT, yBT] });
      designParameters = file.create("IfcAlignmentHorizontalSegment", { StartTag: null, EndTag: null, StartPoint: pt, StartDirection: (angleBT / angleUnitScale), StartRadiusOfCurvature: 0.0, EndRadiusOfCurvature: 0.0, SegmentLength: tangentRun, GravityCenterLineHeight: null, PredefinedType: "LINE" });
      api_alignment_create_layout_segment.createLayoutSegment(file, layout, designParameters);
    }
    if ((radius !== 0.0)) {
      const pc = file.create("IfcCartesianPoint", { Coordinates: [xPC, yPC] });
      designParameters = file.create("IfcAlignmentHorizontalSegment", { StartTag: null, EndTag: null, StartPoint: pc, StartDirection: (angleBT / angleUnitScale), StartRadiusOfCurvature: Number(radius), EndRadiusOfCurvature: Number(radius), SegmentLength: lc, GravityCenterLineHeight: null, PredefinedType: "CIRCULARARC" });
      api_alignment_create_layout_segment.createLayoutSegment(file, layout, designParameters);
    }
    xBT = xPT;
    yBT = yPT;
    xPI = xFT;
    yPI = yFT;
  }
  const dx = (xPI - xBT);
  const dy = (yPI - yBT);
  angleBT = Math.atan2(dy, dx);
  tangentRun = Math.sqrt(((dx * dx) + (dy * dy)));
  if ((0.001 < tangentRun)) {
    pt = file.create("IfcCartesianPoint", { Coordinates: [xBT, yBT] });
    designParameters = file.create("IfcAlignmentHorizontalSegment", { StartTag: null, EndTag: null, StartPoint: pt, StartDirection: (angleBT / angleUnitScale), StartRadiusOfCurvature: 0.0, EndRadiusOfCurvature: 0.0, SegmentLength: tangentRun, GravityCenterLineHeight: null, PredefinedType: "LINE" });
    api_alignment_create_layout_segment.createLayoutSegment(file, layout, designParameters);
  }
}
