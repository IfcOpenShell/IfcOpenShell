// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/update_layout_segments.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_alignment__add_segment_to_curve from "../../api/alignment/_add_segment_to_curve.js";
import * as api_alignment__get_segment_endpoint from "../../api/alignment/_get_segment_endpoint.js";
import * as api_alignment__update_zero_length_segment_placement from "../../api/alignment/_update_zero_length_segment_placement.js";
import * as api_alignment_create_segment_representations from "../../api/alignment/create_segment_representations.js";
import * as api_alignment_get_alignment from "../../api/alignment/get_alignment.js";
import * as api_alignment_get_alignment_segment_nest from "../../api/alignment/get_alignment_segment_nest.js";
import * as api_alignment_get_layout_curve from "../../api/alignment/get_layout_curve.js";
import * as api_alignment_get_layout_segments from "../../api/alignment/get_layout_segments.js";
import * as api_alignment_get_mapped_segments from "../../api/alignment/get_mapped_segments.js";
import * as api_alignment_has_zero_length_segment from "../../api/alignment/has_zero_length_segment.js";
import * as api_nest_assign_object from "../../api/nest/assign_object.js";
import * as api_nest_unassign_object from "../../api/nest/unassign_object.js";
import * as api_root_remove_product from "../../api/root/remove_product.js";
import * as util_element from "../../util/element.js";

export function _isZeroLengthSegment(segment: ifcopenshell.EntityInstance): boolean {
  const dp = segment.DesignParameters;
  if (dp.isA("IfcAlignmentHorizontalSegment")) {
    return (dp.SegmentLength === 0.0);
  }
  return (dp.HorizontalLength === 0.0);
}

export function _removeDesignParameters(file: ifcopenshell.File, designParameters: ifcopenshell.EntityInstance): void {
  const startPoint = ("StartPoint" in Object(designParameters) ? designParameters["StartPoint"] : null);
  file.remove(designParameters);
  if (((startPoint != null) && (file.getTotalInverses(startPoint) === 0))) {
    file.remove(startPoint);
  }
}

export function _removeSegmentRepresentation(file: ifcopenshell.File, segment: ifcopenshell.EntityInstance): boolean {
  const product = segment.Representation;
  if ((product == null)) {
    return false;
  }
  segment.Representation = null;
  for (const representation of product.Representations) {
    representation.Items = [];
    if ((file.getTotalInverses(representation) <= 1)) {
      file.remove(representation);
    }
  }
  if ((file.getTotalInverses(product) === 0)) {
    file.remove(product);
  }
  return true;
}

export function _removeCurveSegment(file: ifcopenshell.File, curveSegment: ifcopenshell.EntityInstance): void {
  if ((file.getTotalInverses(curveSegment) > 0)) {
    return null;
  }
  const parts = [curveSegment.Placement, curveSegment.ParentCurve];
  file.remove(curveSegment);
  for (const part of parts) {
    if (((part != null) && (file.getTotalInverses(part) === 0))) {
      util_element.removeDeep2(file, part);
    }
  }
}

export function updateLayoutSegments(file: ifcopenshell.File, layout: ifcopenshell.EntityInstance, segments: Array<[ifcopenshell.EntityInstance | null, ifcopenshell.EntityInstance]>): Array<ifcopenshell.EntityInstance> {
  let count: any, designParameters: any, existing: any, segment: any;
  const expectedTypes = ["IfcAlignmentHorizontal", "IfcAlignmentVertical", "IfcAlignmentCant"];
  if (!expectedTypes.includes(layout.isA())) {
    throw new Error(`Expected entity type to be one of ${expectedTypes}, instead received ${layout.isA()}`);
  }
  const current = Array.from<any>((api_alignment_get_layout_segments.getLayoutSegments(layout) ?? []));
  const terminator = (Array.from<any>(current).filter((s: any) => _isZeroLengthSegment(s))[0] ?? null);
  const real = current.filter((s: any) => (s !== terminator));
  const realIds = new Set<any>(Array.from<any>(real).map((s: any) => (s.id())));
  const kept = segments.filter(([existing, _]: any) => (existing != null)).map(([existing, _]: any) => (existing));
  const keptIds = new Set<any>(Array.from<any>(kept).map((s: any) => (s.id())));
  if (Array.from<any>(kept).map((existing: any) => (!realIds.has(existing.id()))).some(Boolean)) {
    throw new Error("Every existing segment given must be a real segment of this layout");
  }
  if ((keptIds.size !== kept.length)) {
    throw new Error("An existing segment can only be kept once");
  }
  const curve = api_alignment_get_layout_curve.getLayoutCurve(layout);
  const nest = api_alignment_get_alignment_segment_nest.getAlignmentSegmentNest(layout);
  const oldCurveSegments = [];
  if (((curve != null) && (nest != null))) {
    const curveSegments = (curve.Segments ?? []);
    let index = 0;
    for (segment of nest.RelatedObjects) {
      try {
        count = api_alignment_get_mapped_segments._getCurveSegmentCount(segment);
      } catch (error) {
        break;
      }
      if (realIds.has(segment.id())) {
        oldCurveSegments.push(...(curveSegments.slice(index, (index + count)) as any));
      }
      index += count;
    }
  }
  let hadSegmentRepresentations = false;
  for (segment of real) {
    hadSegmentRepresentations = Boolean(Number(hadSegmentRepresentations) | Number(_removeSegmentRepresentation(file, segment)));
  }
  if (((t: any) => !(t) ? t : curve.Segments)((curve != null))?.length > 0) {
    const keepTerminal = api_alignment_has_zero_length_segment.hasZeroLengthSegment(curve);
    curve.Segments = (keepTerminal ? [curve.Segments.at(-1)] : []);
  }
  for (const curveSegment of oldCurveSegments) {
    _removeCurveSegment(file, curveSegment);
  }
  const removed = real.filter((s: any) => !keptIds.has(s.id()));
  if (removed.length > 0) {
    for (segment of removed) {
      for (const rel of Array.from<any>((segment.PositionedRelativeTo ?? []))) {
        const referent = rel.RelatingPositioningElement;
        if (((referent != null) && referent.isA("IfcReferent"))) {
          api_root_remove_product.removeProduct(file, referent);
        }
      }
    }
    api_nest_unassign_object.unassignObject(file, removed);
    for (segment of removed) {
      if ((segment.DesignParameters != null)) {
        _removeDesignParameters(file, segment.DesignParameters);
      }
      file.remove(segment);
    }
  }
  const ordered = [];
  for ([existing, designParameters] of segments) {
    if ((existing != null)) {
      const old = existing.DesignParameters;
      existing.DesignParameters = designParameters;
      if (((old != null) && (old !== designParameters))) {
        _removeDesignParameters(file, old);
      }
      ordered.push(existing);
    } else {
      segment = file.create("IfcAlignmentSegment", { GlobalId: ifcopenshell.guid.new(), DesignParameters: designParameters });
      api_nest_assign_object.assignObject(file, [segment], layout);
      ordered.push(segment);
    }
  }
  if ((nest != null)) {
    nest.RelatedObjects = [...(Array.from<any>(ordered) as any), ...((terminator != null) ? [terminator] : [])];
  }
  const endPoint = (ordered.length > 0 ? api_alignment__get_segment_endpoint._getSegmentEndpoint(file, ordered.at(-1)) : null);
  if (((t: any) => !(t) ? t : ordered)((curve != null)).length > 0) {
    api_alignment__add_segment_to_curve._addSegmentsToCurve(file, ordered, curve, endPoint);
  }
  if (((terminator != null) && (endPoint != null))) {
    api_alignment__update_zero_length_segment_placement._updateZeroLengthSegmentPlacement(file, terminator, endPoint);
  }
  if (hadSegmentRepresentations) {
    const alignment = api_alignment_get_alignment.getAlignment(layout);
    if ((alignment != null)) {
      api_alignment_create_segment_representations.createSegmentRepresentations(file, alignment);
    }
  }
  return ordered;
}
