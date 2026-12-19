// This file was generated with the assistance of an AI coding tool.
// SPDX-License-Identifier: LGPL-3.0-or-later

// Derived attributes that the generated code reads (see the `.Dim` rule in src/transpiler/ts.yaml). The
// WASM build does not evaluate EXPRESS derivations, so they are written here from the schemas: IFC2X3,
// IFC4 and IFC4X3 give Dim the same derivations, IFC4X3 adds some classes.

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type Entity = any;

/** The function IfcCurveDim of the schemas. */
function curveDim(curve: Entity): number | null {
  if (curve.isA('IfcLine')) return dim(curve.Pnt);
  if (curve.isA('IfcConic')) return dim(curve.Position);
  if (curve.isA('IfcPolyline')) return dim(curve.Points[0]);
  if (curve.isA('IfcTrimmedCurve')) return dim(curve.BasisCurve);
  if (curve.isA('IfcCompositeCurve')) return dim(curve.Segments[0]);
  if (curve.isA('IfcBSplineCurve')) return dim(curve.ControlPointsList[0]);
  if (curve.isA('IfcOffsetCurve2D')) return 2;
  if (curve.isA('IfcOffsetCurve3D')) return 3;
  if (curve.isA('IfcPcurve')) return 3;
  if (curve.isA('IfcIndexedPolyCurve')) return dim(curve.Points);
  if (curve.isA('IfcOffsetCurveByDistances') || curve.isA('IfcOffsetCurve')) return dim(curve.BasisCurve);
  if (curve.isA('IfcSurfaceCurve')) return dim(curve.Curve3D);
  if (curve.isA('IfcGradientCurve') || curve.isA('IfcSegmentedReferenceCurve')) return 3;
  if (curve.isA('IfcPolynomialCurve') || curve.isA('IfcSpiral')) return dim(curve.Position);
  return null;
}

/** The derived attribute Dim of a geometric representation item, or null where the schema gives none. */
export function dim(item: Entity): number | null {
  if (item === null || item === undefined) return null;
  if (item.isA('IfcCartesianPoint')) return item.Coordinates.length;
  if (item.isA('IfcDirection')) return item.DirectionRatios.length;
  if (item.isA('IfcVector')) return dim(item.Orientation);
  if (item.isA('IfcAxis2Placement2D')) return 2;
  if (item.isA('IfcAxis2Placement3D') || item.isA('IfcAxis1Placement')) return 3;
  if (item.isA('IfcPlacement')) return dim(item.Location);
  if (item.isA('IfcCartesianTransformationOperator')) return dim(item.LocalOrigin);
  if (item.isA('IfcCartesianPointList2D')) return 2;
  if (item.isA('IfcCartesianPointList3D')) return 3;
  if (item.isA('IfcCompositeCurveSegment') || item.isA('IfcReparametrisedCompositeCurveSegment')) return dim(item.ParentCurve);
  if (item.isA('IfcCurveSegment')) return dim(item.Placement);
  if (item.isA('IfcCurve')) return curveDim(item);
  if (item.isA('IfcPointOnCurve')) return dim(item.BasisCurve);
  if (item.isA('IfcPointOnSurface')) return dim(item.BasisSurface);
  if (item.isA('IfcPointByDistanceExpression')) return 3;
  if (item.isA('IfcBooleanResult')) return dim(item.FirstOperand);
  if (item.isA('IfcGeometricSet')) return item.Elements.length ? dim([...item.Elements][0]) : null;
  if (item.isA('IfcTessellatedFaceSet')) return dim(item.Coordinates);
  if (item.isA('IfcSurface') || item.isA('IfcSolidModel') || item.isA('IfcHalfSpaceSolid') || item.isA('IfcCsgPrimitive3D')) return 3;
  if (item.isA('IfcFaceBasedSurfaceModel') || item.isA('IfcShellBasedSurfaceModel') || item.isA('IfcSectionedSpine')) return 3;
  return null;
}
