// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/add_zero_length_segment.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_alignment__get_segment_endpoint from "../../api/alignment/_get_segment_endpoint.js";
import * as api_alignment__update_curve_segment_transition_code from "../../api/alignment/_update_curve_segment_transition_code.js";
import * as api_alignment__update_zero_length_segment_placement from "../../api/alignment/_update_zero_length_segment_placement.js";
import * as api_alignment_has_zero_length_segment from "../../api/alignment/has_zero_length_segment.js";
import * as api_nest_assign_object from "../../api/nest/assign_object.js";
import * as util_unit from "../../util/unit.js";

export function addZeroLengthSegment(file: ifcopenshell.File, layout: ifcopenshell.EntityInstance): boolean {
  let designParameters: any, e: any, lastSegment: any, lastSegmentDistAlong: any, placement: any, rel: any, unitScale: any, zeroLengthCurveSegment: any;
  if ((layout.isA("IfcOffsetCurveByDistances") || layout.isA("IfcPolyline") || layout.isA("IfcIndexedPolyCurve"))) {
    return null;
  }
  const expectedTypes = ["IfcAlignmentHorizontal", "IfcAlignmentVertical", "IfcAlignmentCant", "IfcCompositeCurve", "IfcGradientCurve", "IfcSegmentedReferenceCurve"];
  if (!(expectedTypes.includes(layout.isA()))) {
    throw new Error(`Expected layout type to be one of ${expectedTypes}, instead received ${layout.isA()}`);
  }
  if (api_alignment_has_zero_length_segment.hasZeroLengthSegment(layout)) {
    return false;
  }
  if ((layout.isA("IfcCompositeCurve") || layout.isA("IfcGradientCurve") || layout.isA("IfcSegmentedReferenceCurve"))) {
    const parentCurve = file.create("IfcLine", { Pnt: file.create("IfcCartesianPoint", { Coordinates: [0.0, 0.0] }), Dir: file.create("IfcVector", { Orientation: file.create("IfcDirection", { DirectionRatios: [1.0, 0.0] }), Magnitude: 1.0 }) });
    if (layout.isA("IfcSegmentedReferenceCurve")) {
      placement = file.create("IfcAxis2Placement3D", { Location: file.create("IfcCartesianPoint", [[0.0, 0.0, 0.0]]), RefDirection: file.create("IfcDirection", [[1.0, 0.0, 0.0]]), Axis: file.create("IfcDirection", [[0.0, 0.0, 1.0]]) });
    } else {
      placement = file.create("IfcAxis2Placement2D", { Location: file.create("IfcCartesianPoint", [[0.0, 0.0]]), RefDirection: file.create("IfcDirection", [[1.0, 0.0]]) });
    }
    zeroLengthCurveSegment = file.create("IfcCurveSegment", { Transition: "DISCONTINUOUS", Placement: placement, SegmentStart: file.create("IfcLengthMeasure", [0.0]), SegmentLength: file.create("IfcLengthMeasure", [0.0]), ParentCurve: parentCurve });
    if ((layout.Segments?.length > 0 && (0 < layout.Segments.length))) {
      lastSegment = layout.Segments.at(-1);
      const endPoint = api_alignment__get_segment_endpoint._getSegmentEndpoint(file, lastSegment);
      api_alignment__update_zero_length_segment_placement._updateZeroLengthSegmentPlacement(file, zeroLengthCurveSegment, endPoint);
      api_alignment__update_curve_segment_transition_code._updateCurveSegmentTransitionCode(lastSegment, zeroLengthCurveSegment);
    }
    layout.Segments = [...(layout.Segments ?? []), ...[zeroLengthCurveSegment]];
    if (layout.isA("IfcSegmentedReferenceCurve")) {
      addZeroLengthSegment(file, layout.BaseCurve);
    } else if (layout.isA("IfcGradientCurve")) {
      addZeroLengthSegment(file, layout.BaseCurve);
    }
  } else {
    zeroLengthCurveSegment = null;
    if (layout.isA("IfcAlignmentHorizontal")) {
      let x = 0.0;
      let y = 0.0;
      let dx = 1.0;
      let dy = 0.0;
      lastSegment = null;
      for (rel of layout.IsNestedBy) {
        if ((0 < rel.RelatedObjects.length)) {
          lastSegment = rel.RelatedObjects.at(-1);
          break;
        }
      }
      if (lastSegment) {
        e = api_alignment__get_segment_endpoint._getSegmentEndpoint(file, lastSegment);
        unitScale = util_unit.calculateUnitScale(file);
        x = (Number((e.get([0, 3]) as number)) / unitScale);
        y = (Number((e.get([1, 3]) as number)) / unitScale);
        dx = Number((e.get([0, 0]) as number));
        dy = Number((e.get([1, 0]) as number));
      }
      const angleUnitScale = util_unit.calculateUnitScale(file, { unitType: "PLANEANGLEUNIT" });
      designParameters = file.create("IfcAlignmentHorizontalSegment", { StartPoint: file.create("IfcCartesianPoint", [[x, y]]), StartDirection: (Math.atan2(dy, dx) / angleUnitScale), StartRadiusOfCurvature: 0.0, EndRadiusOfCurvature: 0.0, SegmentLength: 0.0, PredefinedType: "LINE" });
      zeroLengthCurveSegment = file.create("IfcAlignmentSegment", { GlobalId: ifcopenshell.guid.new(), DesignParameters: designParameters });
    } else if (layout.isA("IfcAlignmentVertical")) {
      lastSegmentDistAlong = 0.0;
      let lastSegmentHeight = 0.0;
      let lastSegmentEndGradient = 0.0;
      lastSegment = null;
      for (rel of layout.IsNestedBy) {
        if ((0 < rel.RelatedObjects.length)) {
          lastSegment = rel.RelatedObjects.at(-1);
          break;
        }
      }
      if (lastSegment) {
        lastSegmentDistAlong = (lastSegment.DesignParameters.StartDistAlong + lastSegment.DesignParameters.HorizontalLength);
        lastSegmentEndGradient = lastSegment.DesignParameters.EndGradient;
        e = api_alignment__get_segment_endpoint._getSegmentEndpoint(file, lastSegment);
        unitScale = util_unit.calculateUnitScale(file);
        lastSegmentHeight = (Number((e.get([1, 3]) as number)) / unitScale);
      }
      designParameters = file.create("IfcAlignmentVerticalSegment", { StartDistAlong: lastSegmentDistAlong, HorizontalLength: 0.0, StartHeight: lastSegmentHeight, StartGradient: lastSegmentEndGradient, EndGradient: lastSegmentEndGradient, PredefinedType: "CONSTANTGRADIENT" });
      zeroLengthCurveSegment = file.create("IfcAlignmentSegment", { GlobalId: ifcopenshell.guid.new(), DesignParameters: designParameters });
    } else if (layout.isA("IfcAlignmentCant")) {
      lastSegmentDistAlong = 0.0;
      let lastSegmentCantLeft = 0.0;
      let lastSegmentCantRight = 0.0;
      for (rel of layout.IsNestedBy) {
        if ((0 < rel.RelatedObjects.length)) {
          lastSegment = rel.RelatedObjects.at(-1);
          lastSegmentDistAlong = (lastSegment.DesignParameters.StartDistAlong + lastSegment.DesignParameters.HorizontalLength);
          lastSegmentCantLeft = ((lastSegment.DesignParameters.EndCantLeft != null) ? lastSegment.DesignParameters.EndCantLeft : lastSegment.DesignParameters.StartCantLeft);
          lastSegmentCantRight = ((lastSegment.DesignParameters.EndCantRight != null) ? lastSegment.DesignParameters.EndCantRight : lastSegment.DesignParameters.StartCantRight);
          break;
        }
      }
      designParameters = file.create("IfcAlignmentCantSegment", { StartDistAlong: lastSegmentDistAlong, HorizontalLength: 0.0, StartCantLeft: lastSegmentCantLeft, StartCantRight: lastSegmentCantRight, PredefinedType: "CONSTANTCANT" });
      zeroLengthCurveSegment = file.create("IfcAlignmentSegment", { GlobalId: ifcopenshell.guid.new(), DesignParameters: designParameters });
    }
    api_nest_assign_object.assignObject(file, [zeroLengthCurveSegment], layout);
  }
  return true;
}
