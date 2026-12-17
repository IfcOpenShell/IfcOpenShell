/** Geometry settings, iteration and individual shapes. */
export { Settings, Dimensionality, IteratorOutput } from './settings.js';
export type { SettingInput } from './settings.js';
export { Iterator } from './iterator.js';
export type { IteratorFilter, IteratorOptions } from './iterator.js';
export {
  createShape,
  mapShape,
  matrixComponents,
  evaluateAt,
  functionItemEvaluator,
  functionItemRange,
  helmertCurvePoint,
  curvePolygon,
  curveEvaluate,
  loopEdges,
  loopClosed,
} from './shape.js';
