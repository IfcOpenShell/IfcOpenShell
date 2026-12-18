// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/_get_segment_start_point_label.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export type LabelCallback = any;

export let _horizontalCallback: LabelCallback | null = null;

export let _verticalCallback: LabelCallback | null = null;

export let _cantCallback: LabelCallback | null = null;

export function registerReferentNameCallback(options: { horizontal?: any; vertical?: any; cant?: any; } = {}): any {
  let { horizontal = null, vertical = null, cant = null, } = options;
  _horizontalCallback = horizontal;
  _verticalCallback = vertical;
  _cantCallback = cant;
  return null;
}

export function _horizontalLabel(prevSegment: ifcopenshell.EntityInstance, segment: ifcopenshell.EntityInstance): string {
  let label: any;
  if (((prevSegment == null) && (segment != null))) {
    label = "P.O.B.";
  } else if (((prevSegment != null) && (segment == null))) {
    label = "P.O.E.";
  } else {
    const lookupTable: any = ({ "BLOSSCURVE": ({ "BLOSSCURVE": "xx", "CIRCULARARC": "S.C.", "CLOTHOID": "xx", "COSINECURVE": "xx", "CUBIC": "xx", "HELMERTCURVE": "xx", "LINE": "S.T.", "SINECURVE": "xx", "VIENNESEBEND": "xx" }), "CIRCULARARC": ({ "BLOSSCURVE": "C.S.", "CIRCULARARC": "P.C.C.", "CLOTHOID": "C.S.", "COSINECURVE": "C.S.", "CUBIC": "C.S.", "HELMERTCURVE": "C.S.", "LINE": "P.T.", "SINECURVE": "C.S.", "VIENNESEBEND": "C.S." }), "CLOTHOID": ({ "BLOSSCURVE": "xx", "CIRCULARARC": "S.C.", "CLOTHOID": "xx", "COSINECURVE": "xx", "CUBIC": "xx", "HELMERTCURVE": "xx", "LINE": "S.T.", "SINECURVE": "xx", "VIENNESEBEND": "xx" }), "COSINECURVE": ({ "BLOSSCURVE": "xx", "CIRCULARARC": "S.C.", "CLOTHOID": "xx", "COSINECURVE": "xx", "CUBIC": "xx", "HELMERTCURVE": "xx", "LINE": "S.T.", "SINECURVE": "xx", "VIENNESEBEND": "xx" }), "CUBIC": ({ "BLOSSCURVE": "xx", "CIRCULARARC": "S.C.", "CLOTHOID": "xx", "COSINECURVE": "xx", "CUBIC": "xx", "HELMERTCURVE": "xx", "LINE": "S.T.", "SINECURVE": "xx", "VIENNESEBEND": "xx" }), "HELMERTCURVE": ({ "BLOSSCURVE": "xx", "CIRCULARARC": "S.C.", "CLOTHOID": "xx", "COSINECURVE": "xx", "CUBIC": "xx", "HELMERTCURVE": "xx", "LINE": "S.T.", "SINECURVE": "xx", "VIENNESEBEND": "xx" }), "LINE": ({ "BLOSSCURVE": "T.S.", "CIRCULARARC": "P.C.", "CLOTHOID": "T.S.", "COSINECURVE": "T.S.", "CUBIC": "T.S.", "HELMERTCURVE": "T.S.", "LINE": "P.I.", "SINECURVE": "T.S.", "VIENNESEBEND": "T.S." }), "SINECURVE": ({ "BLOSSCURVE": "xx", "CIRCULARARC": "S.C.", "CLOTHOID": "xx", "COSINECURVE": "xx", "CUBIC": "xx", "HELMERTCURVE": "xx", "LINE": "S.T.", "SINECURVE": "xx", "VIENNESEBEND": "xx" }), "VIENNESEBEND": ({ "BLOSSCURVE": "xx", "CIRCULARARC": "S.C.", "CLOTHOID": "xx", "COSINECURVE": "xx", "CUBIC": "xx", "HELMERTCURVE": "xx", "LINE": "S.T.", "SINECURVE": "xx", "VIENNESEBEND": "xx" }) });
    label = lookupTable[prevSegment.DesignParameters.PredefinedType][segment.DesignParameters.PredefinedType];
  }
  return label;
}

export function _verticalLabel(prevSegment: ifcopenshell.EntityInstance, segment: ifcopenshell.EntityInstance): string {
  let label: any;
  if (((prevSegment == null) && (segment != null))) {
    label = "V.P.O.B.";
  } else if (((prevSegment != null) && (segment == null))) {
    label = "V.P.O.E.";
  } else {
    const lookupTable: any = ({ "CIRCULARARC": ({ "CIRCULARARC": "xx", "CLOTHOID": "xx", "CONSTANTGRADIENT": "xx", "PARABOLICARC": "xx" }), "CLOTHOID": ({ "CIRCULARARC": "xx", "CLOTHOID": "xx", "CONSTANTGRADIENT": "xx", "PARABOLICARC": "xx" }), "CONSTANTGRADIENT": ({ "CIRCULARARC": "xx", "CLOTHOID": "xx", "CONSTANTGRADIENT": "P.V.I", "PARABOLICARC": "P.V.C." }), "PARABOLICARC": ({ "CIRCULARARC": "xx", "CLOTHOID": "xx", "CONSTANTGRADIENT": "P.V.T.", "PARABOLICARC": "V.C.C." }) });
    label = lookupTable[prevSegment.DesignParameters.PredefinedType][segment.DesignParameters.PredefinedType];
  }
  return label;
}

export function _cantLabel(prevSegment: ifcopenshell.EntityInstance, segment: ifcopenshell.EntityInstance): string {
  let label: any;
  if (((prevSegment == null) && (segment != null))) {
    label = "C.P.O.B.";
  } else if (((prevSegment != null) && (segment == null))) {
    label = "C.P.O.E.";
  } else {
    const lookupTable: any = ({ "BLOSSCURVE": ({ "BLOSSCURVE": "xx", "CONSTANTCANT": "xx", "COSINECURVE": "xx", "HELMERTCURVE": "xx", "LINEARTRANSITION": "xx", "SINECURVE": "xx", "VIENNESEBEND": "xx" }), "CONSTANTCANT": ({ "BLOSSCURVE": "xx", "CONSTANTCANT": "xx", "COSINECURVE": "xx", "HELMERTCURVE": "xx", "LINEARTRANSITION": "xx", "SINECURVE": "xx", "VIENNESEBEND": "xx" }), "COSINECURVE": ({ "BLOSSCURVE": "xx", "CONSTANTCANT": "xx", "COSINECURVE": "xx", "HELMERTCURVE": "xx", "LINEARTRANSITION": "xx", "SINECURVE": "xx", "VIENNESEBEND": "xx" }), "HELMERTCURVE": ({ "BLOSSCURVE": "xx", "CONSTANTCANT": "xx", "COSINECURVE": "xx", "HELMERTCURVE": "xx", "LINEARTRANSITION": "xx", "SINECURVE": "xx", "VIENNESEBEND": "xx" }), "LINEARTRANSITION": ({ "BLOSSCURVE": "xx", "CONSTANTCANT": "xx", "COSINECURVE": "xx", "HELMERTCURVE": "xx", "LINEARTRANSITION": "xx", "SINECURVE": "xx", "VIENNESEBEND": "xx" }), "SINECURVE": ({ "BLOSSCURVE": "xx", "CONSTANTCANT": "xx", "COSINECURVE": "xx", "HELMERTCURVE": "xx", "LINEARTRANSITION": "xx", "SINECURVE": "xx", "VIENNESEBEND": "xx" }), "VIENNESEBEND": ({ "BLOSSCURVE": "xx", "CONSTANTCANT": "xx", "COSINECURVE": "xx", "HELMERTCURVE": "xx", "LINEARTRANSITION": "xx", "SINECURVE": "xx", "VIENNESEBEND": "xx" }) });
    label = lookupTable[prevSegment.DesignParameters.PredefinedType][segment.DesignParameters.PredefinedType];
  }
  return label;
}

export function _getSegmentStartPointLabel(prevSegment: ifcopenshell.EntityInstance, segment: ifcopenshell.EntityInstance): string {
  let label: any;
  if (((prevSegment != null) && (segment != null) && (prevSegment.isA() !== segment.isA()))) {
    throw new Error(`Expected entity type to be the same type, instead received ${prevSegment.isA()} and ${segment.isA()}`);
  }
  const expectedTypes = ["IfcAlignmentHorizontalSegment", "IfcAlignmentVerticalSegment", "IfcAlignmentCantSegment"];
  if (((prevSegment != null) && !(expectedTypes.includes(prevSegment.DesignParameters.isA())))) {
    throw new Error(`Expected prev_segment.DesignParameters type to be one of ${expectedTypes}, instead received ${prevSegment.DesignParameters.isA()}`);
  }
  if (((segment != null) && !(expectedTypes.includes(segment.DesignParameters.isA())))) {
    throw new Error(`Expected segment.DesignParameters type to be one of ${expectedTypes}, instead received ${segment.DesignParameters.isA()}`);
  }
  const s = ((segment != null) ? segment : prevSegment);
  if (s.DesignParameters.isA("IfcAlignmentHorizontalSegment")) {
    if (_horizontalCallback) {
      label = _horizontalCallback(prevSegment, segment);
    } else {
      label = _horizontalLabel(prevSegment, segment);
    }
  } else if (s.DesignParameters.isA("IfcAlignmentVerticalSegment")) {
    if (_verticalCallback) {
      label = _verticalCallback(prevSegment, segment);
    } else {
      label = _verticalLabel(prevSegment, segment);
    }
  } else if (s.DesignParameters.isA("IfcAlignmentCantSegment")) {
    if (_cantCallback) {
      label = _cantCallback(prevSegment, segment);
    } else {
      label = _cantLabel(prevSegment, segment);
    }
  } else {
    if (!(false)) throw new Error(String(s.DesignParameters));
  }
  return label;
}
