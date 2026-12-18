// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/_get_segment_endpoint.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_alignment__map_alignment_segment from "../../api/alignment/_map_alignment_segment.js";
import * as api_alignment_get_layout from "../../api/alignment/get_layout.js";
import * as geom from "../../geom/index.js";
import * as np from "numpy-ts";

export function _getSegmentEndpoint(file: ifcopenshell.File, segment: ifcopenshell.EntityInstance): np.NDArray | null {
  const expectedTypes = ["IfcAlignmentSegment", "IfcCurveSegment"];
  if (!(expectedTypes.includes(segment.isA()))) {
    throw new Error(`Expected entity type to be one of ${expectedTypes}, instead received ${segment.isA()}`);
  }
  file.beginTransaction();
  let curveSegment = segment;
  if (segment.isA("IfcAlignmentSegment")) {
    const layout = api_alignment_get_layout.getLayout(segment);
    const mappedSegments = api_alignment__map_alignment_segment._mapAlignmentSegment(file, layout, segment);
    curveSegment = ((mappedSegments[1] == null) ? mappedSegments[0] : mappedSegments[1]);
    if (layout.isA("IfcAlignmentVertical")) {
      const gc = file.create("IfcGradientCurve", { Segments: [curveSegment] });
    } else if (layout.isA("IfcAlignmentCant")) {
      const Dsl = segment.DesignParameters.StartCantLeft;
      const Dsr = segment.DesignParameters.StartCantRight;
      const Del = ((segment.DesignParameters.EndCantLeft != null) ? segment.DesignParameters.EndCantLeft : Dsl);
      const Der = ((segment.DesignParameters.EndCantRight != null) ? segment.DesignParameters.EndCantRight : Dsr);
      const cant = (Der - Del);
      const rh = layout.RailHeadDistance;
      const Ay = (cant / rh);
      const Az = (Math.sqrt(((rh ** 2) - (cant ** 2))) / rh);
      const src = file.create("IfcSegmentedReferenceCurve", { Segments: [curveSegment], EndPoint: file.create("IfcAxis2Placement3D", { Location: file.create("IfcCartesianPoint", [[segment.DesignParameters.StartDistAlong, (0.5 * (Del + Der)), 0.0]]), RefDirection: file.create("IfcDirection", [[1.0, 0.0, 0.0]]), Axis: file.create("IfcDirection", [[0.0, Ay, Az]]) }) });
    }
  }
  const settings = new geom.Settings();
  const segmentFn = geom.mapShape(settings, curveSegment);
  const segmentEvaluator = geom.functionItemEvaluator(settings, segmentFn);
  const x = geom.functionItemRange(segmentFn)[1];
  const e = geom.evaluateAt(segmentEvaluator, x);
  const end = np.stack(Array.from<any, any>(e, (row: any) => np.asarray(row)));
  file.discardTransaction();
  return end;
}
