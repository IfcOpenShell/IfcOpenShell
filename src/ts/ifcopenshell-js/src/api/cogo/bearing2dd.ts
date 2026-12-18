// Transpiled from src/ifcopenshell-python/ifcopenshell/api/cogo/bearing2dd.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_geolocation from "../../util/geolocation.js";

export function bearing2dd(bearing: any): number {
  let angle: any, dms: any, sign: any;
  const errorMsg = "Invalid bearing string";
  bearing = bearing.trim();
  bearing = bearing.trim().split(/\s+/).join(" ");
  const parts = bearing.trim().split(/\s+/);
  const nParts = parts.length;
  if (((nParts < 3) || (5 < nParts))) {
    throw new Error(errorMsg);
  }
  let cY = parts[0];
  cY = cY.toUpperCase();
  if (((cY !== "N") && (cY !== "S"))) {
    throw new Error(errorMsg);
  }
  let cX = parts.at(-1);
  cX = cX.toUpperCase();
  if (((cX !== "E") && (cX !== "W"))) {
    throw new Error(errorMsg);
  }
  let d = 0;
  let m = 0;
  let s = 0.0;
  let ms = 0;
  if ((nParts === 3)) {
    d = Math.trunc(Number(parts[1]));
  } else if ((nParts === 4)) {
    d = Math.trunc(Number(parts[1]));
    m = Math.trunc(Number(parts[2]));
  } else if ((nParts === 5)) {
    d = Math.trunc(Number(parts[1]));
    m = Math.trunc(Number(parts[2]));
    s = Number(parts[3]);
  }
  ms = (100.0 * (s - Math.trunc(Number(s))));
  s = Math.trunc(Number(s));
  if (((d < 0) || ((m < 0) || (60 <= m)) || ((s < 0) || (60 <= s)) || (ms < 0))) {
    throw new Error(errorMsg);
  }
  if (((cY === "N") && (cX === "E"))) {
    angle = 90.0;
    sign = (-1.0);
  } else if (((cY === "N") && (cX === "W"))) {
    angle = 90.0;
    sign = 1.0;
  } else if (((cY === "S") && (cX === "E"))) {
    angle = 270.0;
    sign = 1.0;
  } else if (((cY === "S") && (cX === "W"))) {
    angle = 270.0;
    sign = (-1.0);
  } else {
    if (!(false)) throw new Error(String([cY, cX]));
  }
  try {
    dms = util_geolocation.dms2dd(d, m, s, { us: ms });
  } catch (error) {
    throw new Error(errorMsg);
  }
  if (((dms < 0.0) || (90.0 < dms))) {
    throw new Error(errorMsg);
  }
  angle += (sign * dms);
  if ((angle === 360.0)) {
    angle = 0.0;
  }
  return angle;
}
