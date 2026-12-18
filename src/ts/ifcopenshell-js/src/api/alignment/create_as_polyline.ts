// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/create_as_polyline.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_aggregate_assign_object from "../../api/aggregate/assign_object.js";
import * as api_alignment__create_polyline_representation from "../../api/alignment/_create_polyline_representation.js";
import * as api_alignment_add_stationing_referent from "../../api/alignment/add_stationing_referent.js";
import * as api_nest_assign_object from "../../api/nest/assign_object.js";
import * as derived from "../../helpers/derived.js";
import * as util_alignment from "../../util/alignment.js";

export function _createLayout(file: ifcopenshell.File, alignment: ifcopenshell.EntityInstance, points: Array<ifcopenshell.EntityInstance>): any {
  let hsegment: any, vsegment: any, x1: any, x2: any, y1: any, y2: any, z1: any, z2: any;
  const includeVertical = ((derived.dim(points[0]) === 2) ? false : true);
  const alignmentLayouts = [];
  alignmentLayouts.push(file.create("IfcAlignmentHorizontal", { GlobalId: ifcopenshell.guid.new() }));
  if (includeVertical) {
    alignmentLayouts.push(file.create("IfcAlignmentVertical", { GlobalId: ifcopenshell.guid.new() }));
  }
  api_nest_assign_object.assignObject(file, alignmentLayouts, alignment);
  let startDistAlong = 0.0;
  let gradient = null;
  let dir = null;
  for (const [p1, p2] of ((...lists: any[][]) => Array.from({ length: Math.min(...lists.map((list) => list.length)) }, (_, i) => lists.map((list) => list[i])))(Array.from<any>(points), Array.from<any>(points.slice(1)))) {
    [x1, y1, z1] = p1.Coordinates;
    [x2, y2, z2] = p2.Coordinates;
    dir = Math.atan2((y2 - y1), (x2 - x1));
    gradient = ((z2 - z1) / (x2 - x1));
    const length = Math.sqrt((Math.pow((x2 - x1), 2.0) + Math.pow((y2 - y1), 2.0)));
    hsegment = file.create("IfcAlignmentSegment", { ...[ifcopenshell.guid.new()], DesignParameters: file.create("IfcAlignmentHorizontalSegment", { StartPoint: p1, StartDirection: dir, StartRadiusOfCurvature: 0.0, EndRadiusOfCurvature: 0.0, SegmentLength: length, PredefinedType: "LINE" }) });
    api_nest_assign_object.assignObject(file, [hsegment], alignmentLayouts[0]);
    if (includeVertical) {
      vsegment = file.create("IfcAlignmentSegment", { ...[ifcopenshell.guid.new()], DesignParameters: file.create("IfcAlignmentVerticalSegment", { StartDistAlong: startDistAlong, HorizontalLength: length, StartHeight: z1, StartGradient: gradient, EndGradient: gradient, PredefinedType: "CONSTANTGRADIENT" }) });
      api_nest_assign_object.assignObject(file, [vsegment], alignmentLayouts[1]);
    }
    startDistAlong += length;
  }
  if (!((dir != null))) throw new Error("AssertionError: dir is not None");
  hsegment = file.create("IfcAlignmentSegment", { ...[ifcopenshell.guid.new()], DesignParameters: file.create("IfcAlignmentHorizontalSegment", { StartPoint: points.at(-1), StartDirection: dir, StartRadiusOfCurvature: 0.0, EndRadiusOfCurvature: 0.0, SegmentLength: 0.0, PredefinedType: "LINE" }) });
  api_nest_assign_object.assignObject(file, [hsegment], alignmentLayouts[0]);
  if (includeVertical) {
    if (!((gradient != null))) throw new Error("AssertionError: gradient is not None");
    vsegment = file.create("IfcAlignmentSegment", { ...[ifcopenshell.guid.new()], DesignParameters: file.create("IfcAlignmentVerticalSegment", { StartDistAlong: startDistAlong, HorizontalLength: 0.0, StartHeight: points.at(-1).Coordinates.at(-1), StartGradient: gradient, EndGradient: gradient, PredefinedType: "CONSTANTGRADIENT" }) });
    api_nest_assign_object.assignObject(file, [vsegment], alignmentLayouts[1]);
  }
  return null;
}

export function createAsPolyline(file: ifcopenshell.File, name: string, points: Array<ifcopenshell.EntityInstance>, options: { startStation?: number | null; } = {}): ifcopenshell.EntityInstance {
  let { startStation = null, } = options;
  const alignment = file.create("IfcAlignment", { GlobalId: ifcopenshell.guid.new(), Name: name });
  api_alignment__create_polyline_representation._createPolylineRepresentation(file, alignment, points);
  if ((startStation != null)) {
    const referentName = `${alignment.Name} ${util_alignment.stationAsString(file, startStation)}`;
    api_alignment_add_stationing_referent.addStationingReferent(file, referentName, alignment, 0.0, startStation);
  }
  const project = file.byType("IfcProject")[0];
  if (project) {
    api_aggregate_assign_object.assignObject(file, [alignment], project);
  }
  return alignment;
}
