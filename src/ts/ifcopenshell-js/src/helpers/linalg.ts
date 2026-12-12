// This file was generated with the assistance of an AI coding tool.
// SPDX-License-Identifier: LGPL-3.0-or-later

// The subset of numpy that util and api use, for the generated code (see `runtime_modules` in
// src/transpiler/ts.yaml). An array is a number or a nested JS array of numbers or booleans (a vector is
// number[], a matrix an array of rows). Operations broadcast shapes as numpy does, and take `axis` where
// numpy does. There are no dtypes: integer dtypes only truncate in astype().

/* eslint-disable @typescript-eslint/no-explicit-any */

export type Vector = number[];
export type Matrix = number[][];

/**
 * The type that the generated code gives a value that Python types as a numpy array. Python types do not
 * give the shape, so the generated code cannot tell a vector from a matrix.
 */
export type NDArray = any;

type Scalar = number | boolean;
type Nested = Scalar | Nested[];

// ---------------------------------------------------------------------------------------------- shapes

function isArrayLike(value: unknown): value is ArrayLike<unknown> {
  return Array.isArray(value) || (ArrayBuffer.isView(value) && !(value instanceof DataView));
}

/** numpy's np.array(value): a copy as nested arrays (also of typed arrays, tuples and iterables). */
// The dtype argument is accepted as numpy accepts it, and ignored.
// eslint-disable-next-line @typescript-eslint/no-unused-vars
export function array(value: any, _dtype?: unknown): NDArray {
  if (typeof value === 'number' || typeof value === 'boolean') return value;
  if (value === null || value === undefined) return value;
  if (isArrayLike(value)) return Array.from(value as ArrayLike<unknown>, item => array(item));
  // A string is an item (each character of it is a string again).
  if (typeof value === 'string') return value;
  if (typeof value[Symbol.iterator] === 'function') return Array.from(value as Iterable<unknown>, item => array(item));
  return value;
}
export const asarray = array;
export const copy = array;

/** The shape of an array, as numpy gives it (a number has the shape []). */
export function shape(a: NDArray): number[] {
  const result: number[] = [];
  let value = a;
  while (isArrayLike(value)) {
    result.push(value.length);
    value = (value as ArrayLike<unknown>)[0];
  }
  return result;
}

export const ndim = (a: NDArray): number => shape(a).length;
export const size = (a: NDArray): number => shape(a).reduce((n, m) => n * m, 1);

function flatValues(a: NDArray): Scalar[] {
  if (!isArrayLike(a)) return [a];
  const out: Scalar[] = [];
  for (const item of Array.from(a as ArrayLike<unknown>)) out.push(...flatValues(item));
  return out;
}

function build(values: Scalar[], dims: number[], offset = 0): Nested {
  if (dims.length === 0) return values[offset]!;
  const [n, ...rest] = dims;
  const step = rest.reduce((p, m) => p * m, 1);
  return Array.from({ length: n! }, (_, i) => build(values, rest, offset + i * step));
}

/** a.reshape(shape), with one -1 for the size that the others leave. */
export function reshape(a: NDArray, ...dims: (number | number[])[]): NDArray {
  const wanted = dims.length === 1 && Array.isArray(dims[0]) ? (dims[0] as number[]) : (dims as number[]);
  const values = flatValues(a);
  const known = wanted.filter(d => d !== -1).reduce((p, d) => p * d, 1);
  const resolved = wanted.map(d => (d === -1 ? values.length / known : d));
  if (resolved.reduce((p, d) => p * d, 1) !== values.length) throw new RangeError(`Cannot reshape ${values.length} items into [${wanted}]`);
  return build(values, resolved);
}

/** a.ravel() and a.flatten(): the items in a flat vector. */
export const ravel = (a: NDArray): NDArray => flatValues(a);
export const flatten = ravel;

/** a.tolist(): nested JS arrays (a copy). */
export const tolist = array;

/** a.item() and a.item(i): one item as a number. */
export function item(a: NDArray, index?: number): number {
  const values = flatValues(a);
  if (index === undefined && values.length !== 1) throw new RangeError('item() of an array of more than one item');
  return values[index === undefined ? 0 : index < 0 ? values.length + index : index] as number;
}

/** a.astype(dtype): integer dtypes truncate; others keep the numbers. */
export function astype(a: NDArray, dtype: unknown): NDArray {
  const name = typeof dtype === 'string' ? dtype : String((dtype as { name?: string })?.name ?? dtype);
  if (/^(int|i\d|uint|u\d|intc|int_|long)/i.test(name)) return map(a, x => Math.trunc(Number(x)));
  if (/^(bool|\?)/i.test(name)) return map(a, x => Boolean(x));
  return map(a, x => (typeof x === 'boolean' ? Number(x) : x));
}

/** np.frombuffer(buffer, dtype): the numbers of a buffer or typed array as a vector. */
export function frombuffer(buffer: any, dtype: unknown = 'float64'): NDArray {
  if (ArrayBuffer.isView(buffer) && !(buffer instanceof DataView)) return Array.from(buffer as unknown as ArrayLike<number>, Number);
  const name = String(dtype);
  const types: Record<string, { new (b: ArrayBuffer, offset?: number, length?: number): ArrayLike<number | bigint>; BYTES_PER_ELEMENT: number }> = {
    d: Float64Array, float64: Float64Array, f8: Float64Array, f: Float32Array, float32: Float32Array, f4: Float32Array,
    i: Int32Array, int32: Int32Array, i4: Int32Array, I: Uint32Array, uint32: Uint32Array, u4: Uint32Array,
    q: BigInt64Array, int64: BigInt64Array, i8: BigInt64Array, Q: BigUint64Array, uint64: BigUint64Array, u8: BigUint64Array,
  };
  const Type = types[name.replace(/^[<>=]/, '')] ?? Float64Array;
  if (buffer instanceof ArrayBuffer) return Array.from(new Type(buffer), Number);
  // A view: only its own bytes of the underlying buffer.
  const view = buffer as ArrayBufferView;
  return Array.from(new Type(view.buffer as ArrayBuffer, view.byteOffset, view.byteLength / Type.BYTES_PER_ELEMENT), Number);
}

// ----------------------------------------------------------------------------------------- creation

function shapeOf(dims: number | number[]): number[] {
  return typeof dims === 'number' ? [dims] : Array.from(dims);
}

/** np.full(shape, value). */
export function full(dims: number | number[], value: Scalar): NDArray {
  const s = shapeOf(dims);
  return build(new Array<Scalar>(s.reduce((p, d) => p * d, 1)).fill(value), s);
}
// The dtype argument is accepted as numpy accepts it, and ignored.
// eslint-disable-next-line @typescript-eslint/no-unused-vars
export const zeros = (dims: number | number[], _dtype?: unknown): NDArray => full(dims, 0);
// eslint-disable-next-line @typescript-eslint/no-unused-vars
export const ones = (dims: number | number[], _dtype?: unknown): NDArray => full(dims, 1);
export const empty = zeros;
export const zerosLike = (a: NDArray): NDArray => map(a, () => 0);
export const onesLike = (a: NDArray): NDArray => map(a, () => 1);

/** np.eye(n, m) and np.identity(n). */
export function identity(n: number, m: number = n): Matrix {
  return Array.from({ length: n }, (_, i) => Array.from({ length: m }, (_, j) => (i === j ? 1 : 0)));
}
export const eye = (n: number, m?: number | null): Matrix => identity(n, m ?? n);

/** np.linspace(start, stop, num, endpoint). */
export function linspace(start: number, stop: number, num = 50, endpoint = true): Vector {
  if (num === 1) return [start];
  const step = (stop - start) / (endpoint ? num - 1 : num);
  return Array.from({ length: num }, (_, i) => (endpoint && i === num - 1 ? stop : start + i * step));
}

/** np.arange(start, stop, step). */
export function arange(start: number, stop?: number, step = 1): Vector {
  if (stop === undefined) [start, stop] = [0, start];
  const n = Math.max(0, Math.ceil((stop - start) / step));
  return Array.from({ length: n }, (_, i) => start + i * step);
}

/** np.tile(a, reps). */
export function tile(a: NDArray, reps: number | number[]): NDArray {
  const r = shapeOf(reps);
  let value = typeof a === 'number' || typeof a === 'boolean' ? [a] : array(a);
  while (ndim(value) < r.length) value = [value];
  const rs = [...new Array<number>(Math.max(0, ndim(value) - r.length)).fill(1), ...r];
  const repeat = (v: NDArray, depth: number): NDArray => {
    if (!isArrayLike(v)) return v;
    const inner = (v as NDArray[]).map(x => repeat(x, depth + 1));
    return Array.from({ length: rs[depth]! }, () => inner.map(x => array(x))).flat(1);
  };
  return repeat(value, 0);
}

// ----------------------------------------------------------------------------------------- elementwise

function map(a: NDArray, f: (x: any) => any): NDArray {
  return isArrayLike(a) ? Array.from(a as ArrayLike<unknown>, x => map(x, f)) : f(a);
}

function broadcastShapes(a: number[], b: number[]): number[] {
  const n = Math.max(a.length, b.length);
  return Array.from({ length: n }, (_, i) => {
    const x = a[a.length - n + i] ?? 1;
    const y = b[b.length - n + i] ?? 1;
    if (x !== y && x !== 1 && y !== 1) throw new RangeError(`Shapes differ: [${a}] and [${b}] do not broadcast`);
    return x === 1 ? y : x;
  });
}

function at(a: NDArray, s: number[], index: number[]): any {
  let value = a;
  const offset = index.length - s.length;
  for (let i = 0; i < s.length; i++) value = (value as NDArray[])[s[i] === 1 ? 0 : index[offset + i]!];
  return value;
}

function broadcast(a: NDArray, b: NDArray, f: (x: any, y: any) => any): NDArray {
  // Other iterables (sets, entity instances: their attributes), also as items of arrays, as numpy reads them.
  const iterable = (v: any): boolean => {
    while (isArrayLike(v) && v.length > 0) v = v[0];
    return v !== null && typeof v === 'object' && !isArrayLike(v) && typeof v[Symbol.iterator] === 'function';
  };
  if (iterable(a)) a = array(a);
  if (iterable(b)) b = array(b);
  if (!isArrayLike(a) && !isArrayLike(b)) return f(a, b);
  const sa = shape(a);
  const sb = shape(b);
  const out = broadcastShapes(sa, sb);
  const fill = (prefix: number[]): NDArray =>
    prefix.length === out.length ? f(at(a, sa, prefix), at(b, sb, prefix)) : Array.from({ length: out[prefix.length]! }, (_, i) => fill([...prefix, i]));
  return fill([]);
}

const toNumber = (x: Scalar): number => (typeof x === 'boolean' ? Number(x) : x);

// Arithmetic with broadcasting.
export const add = (a: NDArray, b: NDArray): NDArray => broadcast(a, b, (x, y) => toNumber(x) + toNumber(y));
export const subtract = (a: NDArray, b: NDArray): NDArray => broadcast(a, b, (x, y) => toNumber(x) - toNumber(y));
export const multiply = (a: NDArray, b: NDArray): NDArray => broadcast(a, b, (x, y) => toNumber(x) * toNumber(y));
export const divide = (a: NDArray, b: NDArray): NDArray => broadcast(a, b, (x, y) => toNumber(x) / toNumber(y));
export const floorDivide = (a: NDArray, b: NDArray): NDArray => broadcast(a, b, (x, y) => Math.floor(toNumber(x) / toNumber(y)));
export const mod = (a: NDArray, b: NDArray): NDArray => broadcast(a, b, (x, y) => ((toNumber(x) % toNumber(y)) + toNumber(y)) % toNumber(y));
export const power = (a: NDArray, b: NDArray): NDArray => broadcast(a, b, (x, y) => toNumber(x) ** toNumber(y));
export const minimum = (a: NDArray, b: NDArray): NDArray => broadcast(a, b, (x, y) => Math.min(toNumber(x), toNumber(y)));
export const maximum = (a: NDArray, b: NDArray): NDArray => broadcast(a, b, (x, y) => Math.max(toNumber(x), toNumber(y)));
export const arctan2 = (a: NDArray, b: NDArray): NDArray => broadcast(a, b, (x, y) => Math.atan2(toNumber(x), toNumber(y)));
export const negative = (a: NDArray): NDArray => map(a, x => -toNumber(x));

// Comparisons and logic, element by element: arrays of booleans.
export const greater = (a: NDArray, b: NDArray): NDArray => broadcast(a, b, (x, y) => x > y);
export const greaterEqual = (a: NDArray, b: NDArray): NDArray => broadcast(a, b, (x, y) => x >= y);
export const less = (a: NDArray, b: NDArray): NDArray => broadcast(a, b, (x, y) => x < y);
export const lessEqual = (a: NDArray, b: NDArray): NDArray => broadcast(a, b, (x, y) => x <= y);
export const equal = (a: NDArray, b: NDArray): NDArray => broadcast(a, b, (x, y) => x === y);
export const notEqual = (a: NDArray, b: NDArray): NDArray => broadcast(a, b, (x, y) => x !== y);
export const logicalAnd = (a: NDArray, b: NDArray): NDArray => broadcast(a, b, (x, y) => Boolean(x) && Boolean(y));
export const logicalOr = (a: NDArray, b: NDArray): NDArray => broadcast(a, b, (x, y) => Boolean(x) || Boolean(y));
export const logicalNot = (a: NDArray): NDArray => map(a, x => !x);

// Functions of each number.
export const abs = (a: NDArray): NDArray => map(a, x => Math.abs(toNumber(x)));
export const sign = (a: NDArray): NDArray => map(a, x => Math.sign(toNumber(x)));
export const sqrt = (a: NDArray): NDArray => map(a, Math.sqrt);
export const square = (a: NDArray): NDArray => map(a, x => toNumber(x) ** 2);
export const exp = (a: NDArray): NDArray => map(a, Math.exp);
export const log = (a: NDArray): NDArray => map(a, Math.log);
export const sin = (a: NDArray): NDArray => map(a, Math.sin);
export const cos = (a: NDArray): NDArray => map(a, Math.cos);
export const tan = (a: NDArray): NDArray => map(a, Math.tan);
export const arcsin = (a: NDArray): NDArray => map(a, Math.asin);
export const arccos = (a: NDArray): NDArray => map(a, Math.acos);
export const arctan = (a: NDArray): NDArray => map(a, Math.atan);
export const floor = (a: NDArray): NDArray => map(a, Math.floor);
export const ceil = (a: NDArray): NDArray => map(a, Math.ceil);
export const radians = (a: NDArray): NDArray => map(a, x => (toNumber(x) * Math.PI) / 180);
export const degrees = (a: NDArray): NDArray => map(a, x => (toNumber(x) * 180) / Math.PI);
export const isnan = (a: NDArray): NDArray => map(a, x => Number.isNaN(x));
export const isinf = (a: NDArray): NDArray => map(a, x => x === Infinity || x === -Infinity);

/** np.round(a, decimals): halves round to the even neighbour, as in numpy. */
export function round(a: NDArray, decimals = 0): NDArray {
  const factor = 10 ** decimals;
  return map(a, x => {
    const v = toNumber(x) * factor;
    const r = Math.round(v);
    const even = Math.abs(v % 1) === 0.5 ? 2 * Math.round(v / 2) : r;
    return even / factor;
  });
}

/** np.clip(a, low, high). */
export const clip = (a: NDArray, low: NDArray, high: NDArray): NDArray => minimum(maximum(a, low), high);

/** np.where(condition, x, y), and np.where(condition) as np.nonzero(condition). */
export function where(condition: NDArray, x?: NDArray, y?: NDArray): NDArray {
  if (x === undefined) return nonzero(condition);
  const shapes = [shape(condition), shape(x), shape(y)];
  const out = broadcastShapes(broadcastShapes(shapes[0]!, shapes[1]!), shapes[2]!);
  const fill = (prefix: number[]): NDArray =>
    prefix.length === out.length
      ? at(condition, shapes[0]!, prefix) ? at(x, shapes[1]!, prefix) : at(y, shapes[2]!, prefix)
      : Array.from({ length: out[prefix.length]! }, (_, i) => fill([...prefix, i]));
  return fill([]);
}

function nonzeroIndices(a: NDArray, prefix: number[] = [], out: number[][] = []): number[][] {
  if (!isArrayLike(a)) {
    if (a) out.push(prefix);
    return out;
  }
  Array.from(a as ArrayLike<unknown>).forEach((value, i) => nonzeroIndices(value, [...prefix, i], out));
  return out;
}

/** np.nonzero(a): for each axis, the indices of the items that are not zero or false. */
export function nonzero(a: NDArray): number[][] {
  const indices = nonzeroIndices(a);
  return Array.from({ length: Math.max(1, ndim(a)) }, (_, axis) => indices.map(index => index[axis]!));
}

/** np.flatnonzero(a). */
export const flatnonzero = (a: NDArray): Vector => flatValues(a).flatMap((x, i) => (x ? [i] : []));

// ------------------------------------------------------------------------------------------ reductions

function normalizeAxis(axis: number, n: number): number {
  return axis < 0 ? axis + n : axis;
}

/** Reduce along an axis (all the items when axis is null). */
function reduce(a: NDArray, axis: number | null | undefined, f: (values: Scalar[]) => Scalar, keepdims = false): NDArray {
  if (axis === null || axis === undefined) {
    const value = f(flatValues(a));
    return keepdims ? reshape(value, shape(a).map(() => 1)) : value;
  }
  const s = shape(a);
  const k = normalizeAxis(axis, s.length);
  const walk = (value: NDArray, depth: number): NDArray => {
    if (depth === k) {
      const items = Array.from(value as ArrayLike<NDArray>);
      // The items along this axis, then reduce each position of what is below it.
      const stacked = (subs: NDArray[]): NDArray =>
        isArrayLike(subs[0])
          ? Array.from(subs[0] as ArrayLike<unknown>, (_, i) => stacked(subs.map(sub => (sub as ArrayLike<NDArray>)[i]!)))
          : f(subs as Scalar[]);
      const result = stacked(items);
      return keepdims ? [result] : result;
    }
    return Array.from(value as ArrayLike<NDArray>, item => walk(item, depth + 1));
  };
  return walk(a, 0);
}

const sumOf = (v: Scalar[]): number => v.reduce<number>((s, x) => s + toNumber(x), 0);
export const sum = (a: NDArray, axis?: number | null, keepdims = false): NDArray => reduce(a, axis, sumOf, keepdims);
export const mean = (a: NDArray, axis?: number | null, keepdims = false): NDArray => reduce(a, axis, v => sumOf(v) / v.length, keepdims);
export const prod = (a: NDArray, axis?: number | null): NDArray => reduce(a, axis, v => v.reduce<number>((p, x) => p * toNumber(x), 1));
export const min = (a: NDArray, axis?: number | null, keepdims = false): NDArray => reduce(a, axis, v => Math.min(...v.map(toNumber)), keepdims);
export const max = (a: NDArray, axis?: number | null, keepdims = false): NDArray => reduce(a, axis, v => Math.max(...v.map(toNumber)), keepdims);
export const amin = min;
export const amax = max;
export const ptp = (a: NDArray, axis?: number | null): NDArray => subtract(max(a, axis), min(a, axis));
export const any = (a: NDArray, axis?: number | null): NDArray => reduce(a, axis, v => v.some(Boolean));
export const all = (a: NDArray, axis?: number | null): NDArray => reduce(a, axis, v => v.every(Boolean));
function argOf(v: Scalar[], better: (x: number, y: number) => boolean): number {
  let best = 0;
  v.forEach((x, i) => {
    if (better(toNumber(x), toNumber(v[best]!))) best = i;
  });
  return best;
}
export const argmax = (a: NDArray, axis?: number | null): NDArray => reduce(a, axis, v => argOf(v, (x, y) => x > y));
export const argmin = (a: NDArray, axis?: number | null): NDArray => reduce(a, axis, v => argOf(v, (x, y) => x < y));

/** np.linalg.norm(a, axis=None): the Euclidean length of a vector, the Frobenius norm of a matrix. */
export function norm(a: NDArray, ord?: number | null, axis?: number | null): NDArray {
  if (ord !== undefined && ord !== null && ord !== 2) throw new RangeError(`norm with ord=${ord}`);
  return reduce(a, axis, v => Math.hypot(...v.map(toNumber)));
}

// ------------------------------------------------------------------------------------ joining, moving

/** np.concatenate(arrays, axis=0); axis null joins the flat items. */
export function concatenate(arrays: Iterable<NDArray>, axis: number | null = 0): NDArray {
  const items = Array.from(arrays, a => array(a));
  if (axis === null) return items.flatMap(a => flatValues(a));
  const n = ndim(items[0]);
  const k = normalizeAxis(axis, n);
  const join = (parts: NDArray[], depth: number): NDArray =>
    depth === k ? parts.flatMap(p => Array.from(p as NDArray[])) : Array.from(parts[0] as NDArray[], (_, i) => join(parts.map(p => p[i]), depth + 1));
  return join(items, 0);
}

const atLeast2d = (a: NDArray): NDArray => (ndim(a) >= 2 ? array(a) : [array(ndim(a) === 0 ? [a] : a)]);

/** np.vstack(arrays): rows on rows. */
export const vstack = (arrays: Iterable<NDArray>): NDArray => concatenate(Array.from(arrays, atLeast2d), 0);
/** np.hstack(arrays): vectors end to end, matrices column on column. */
export const hstack = (arrays: Iterable<NDArray>): NDArray => {
  const items = Array.from(arrays, a => array(a));
  return concatenate(items, ndim(items[0]) === 1 ? 0 : 1);
};
/** np.column_stack(arrays): vectors as columns. */
export const columnStack = (arrays: Iterable<NDArray>): NDArray =>
  concatenate(Array.from(arrays, a => (ndim(a) === 1 ? (a as Vector).map(x => [x]) : array(a))), 1);
export const stack = (arrays: Iterable<NDArray>, axis = 0): NDArray =>
  concatenate(Array.from(arrays, a => expandDims(a, axis)), axis);

/** np.expand_dims(a, axis). */
export function expandDims(a: NDArray, axis: number): NDArray {
  const s = shape(a);
  const k = normalizeAxis(axis, s.length + 1);
  return reshape(a, [...s.slice(0, k), 1, ...s.slice(k)]);
}

/** np.append(a, values, axis=None). */
export function append(a: NDArray, values: NDArray, axis: number | null = null): NDArray {
  if (axis === null) return [...flatValues(a), ...flatValues(values)];
  return concatenate([a, values], axis);
}

/** np.delete(a, indices, axis=None). */
export function del(a: NDArray, indices: number | number[], axis: number | null = null): NDArray {
  const values = axis === null ? flatValues(a) : array(a);
  const n = axis === null ? (values as Scalar[]).length : shape(values)[normalizeAxis(axis, ndim(values))]!;
  const drop = new Set((typeof indices === 'number' ? [indices] : flatValues(indices).map(Number)).map(i => (i < 0 ? n + i : i)));
  if (axis === null) return (values as Scalar[]).filter((_, i) => !drop.has(i));
  const k = normalizeAxis(axis, ndim(values));
  const walk = (v: NDArray, depth: number): NDArray =>
    depth === k ? (v as NDArray[]).filter((_, i) => !drop.has(i)) : (v as NDArray[]).map(x => walk(x, depth + 1));
  return walk(values, 0);
}

/** a.T and np.transpose(a): the axes in reverse order (a vector stays as it is). */
export function transpose(a: NDArray, axes?: number[]): NDArray {
  const s = shape(a);
  if (s.length < 2) return array(a);
  const order = axes ?? s.map((_, i) => s.length - 1 - i);
  const out = order.map(i => s[i]!);
  const fill = (prefix: number[]): NDArray => {
    if (prefix.length === out.length) {
      const source = new Array<number>(s.length);
      order.forEach((from, to) => (source[from] = prefix[to]!));
      return at(a, s, source);
    }
    return Array.from({ length: out[prefix.length]! }, (_, i) => fill([...prefix, i]));
  };
  return fill([]);
}

/** np.roll(a, shift, axis=None). */
export function roll(a: NDArray, shift: number, axis: number | null = null): NDArray {
  const turn = <T>(items: T[]): T[] => {
    const n = items.length;
    const k = ((shift % n) + n) % n;
    return [...items.slice(n - k), ...items.slice(0, n - k)];
  };
  if (axis === null) return reshape(turn(flatValues(a)), shape(a));
  const k = normalizeAxis(axis, ndim(a));
  const walk = (v: NDArray, depth: number): NDArray => (depth === k ? turn(Array.from(v as NDArray[], x => array(x))) : (v as NDArray[]).map(x => walk(x, depth + 1)));
  return walk(a, 0);
}

/** np.pad(a, pad_width, mode="constant", constant_values=0). */
export function pad(a: NDArray, width: number | number[] | number[][], mode = 'constant', constantValues = 0): NDArray {
  if (mode !== 'constant') throw new RangeError(`pad with mode ${mode}`);
  const value = constantValues;
  const s = shape(a);
  const widths: number[][] = s.map((_, i) => {
    if (typeof width === 'number') return [width, width];
    if (typeof width[0] === 'number') return width.length === 2 && s.length === 1 ? (width as number[]) : [(width as number[])[0]!, (width as number[])[1] ?? (width as number[])[0]!];
    const w = (width as number[][])[(width as number[][]).length === 1 ? 0 : i]!;
    return [w[0]!, w[1] ?? w[0]!];
  });
  const walk = (v: NDArray, depth: number): NDArray => {
    if (depth === s.length) return v;
    const inner = (v as NDArray[]).map(x => walk(x, depth + 1));
    const blank = full(s.slice(depth + 1).map((d, i) => d + widths[depth + 1 + i]![0]! + widths[depth + 1 + i]![1]!), value);
    return [...Array.from({ length: widths[depth]![0]! }, () => array(blank)), ...inner, ...Array.from({ length: widths[depth]![1]! }, () => array(blank))];
  };
  return walk(a, 0);
}

// ------------------------------------------------------------------------------------- linear algebra

const isMatrix = (a: NDArray): boolean => ndim(a) >= 2;

function dotVectors(a: Vector, b: Vector): number {
  if (a.length !== b.length) throw new RangeError(`Shapes differ: ${a.length} and ${b.length} items`);
  return a.reduce((s, x, i) => s + toNumber(x) * toNumber(b[i]!), 0);
}

/** np.dot(a, b): of two vectors, a number; with matrices, their product. A number multiplies. */
export function dot(a: NDArray, b: NDArray): NDArray {
  if (!isArrayLike(a) || !isArrayLike(b)) return multiply(a, b);
  if (!isMatrix(a)) return isMatrix(b) ? (transpose(b) as Matrix).map(column => dotVectors(a as Vector, column)) : dotVectors(a as Vector, b as Vector);
  if (!isMatrix(b)) return (a as Matrix).map(row => dotVectors(row, b as Vector));
  const columns = transpose(b) as Matrix;
  return (a as Matrix).map(row => columns.map(column => dotVectors(row, column)));
}

/** a @ b and np.matmul(a, b). */
export const matmul = dot;

/** np.cross(a, b) of 3D vectors (rows of matrices too); of 2D vectors, the z of their cross product. */
export function cross(a: NDArray, b: NDArray): NDArray {
  if (isMatrix(a) || isMatrix(b)) {
    // Row by row, a vector pairing with each row of a matrix.
    const count = Math.max(isMatrix(a) ? (a as NDArray[]).length : 1, isMatrix(b) ? (b as NDArray[]).length : 1);
    return Array.from({ length: count }, (_, i) => cross(isMatrix(a) ? (a as NDArray[])[i] : a, isMatrix(b) ? (b as NDArray[])[i] : b));
  }
  const [ax = 0, ay = 0, az] = a as number[];
  const [bx = 0, by = 0, bz] = b as number[];
  if (az === undefined && bz === undefined) return ax * by - ay * bx;
  const [aZ, bZ] = [az ?? 0, bz ?? 0];
  return [ay * bZ - aZ * by, aZ * bx - ax * bZ, ax * by - ay * bx];
}


/** np.outer(a, b). */
export const outer = (a: NDArray, b: NDArray): Matrix => flatValues(a).map(x => flatValues(b).map(y => toNumber(x) * toNumber(y)));

/** np.tensordot(a, b, axes): axes as a number, or as two lists of axes. */
export function tensordot(a: NDArray, b: NDArray, axes: number | [number | number[], number | number[]] = 2): NDArray {
  const sa = shape(a);
  const sb = shape(b);
  const [ia, ib] =
    typeof axes === 'number'
      ? [Array.from({ length: axes }, (_, i) => sa.length - axes + i), Array.from({ length: axes }, (_, i) => i)]
      : [typeof axes[0] === 'number' ? [axes[0]] : axes[0], typeof axes[1] === 'number' ? [axes[1]] : axes[1]];
  const freeA = sa.map((_, i) => i).filter(i => !(ia as number[]).includes(i));
  const freeB = sb.map((_, i) => i).filter(i => !(ib as number[]).includes(i));
  const ta = reshape(transpose(a, [...freeA, ...(ia as number[])]), [freeA.reduce((p, i) => p * sa[i]!, 1), -1]);
  const tb = reshape(transpose(b, [...(ib as number[]), ...freeB]), [-1, freeB.reduce((p, i) => p * sb[i]!, 1)]);
  const product = dot(ta, tb);
  const outShape = [...freeA.map(i => sa[i]!), ...freeB.map(i => sb[i]!)];
  return outShape.length === 0 ? item(product) : reshape(product, outShape);
}

/** The inverse of a square matrix (Gauss-Jordan elimination with partial pivoting). */
export function inverse(m: Matrix): Matrix {
  const a = m.map(row => row.map(toNumber));
  const n = a.length;
  const result = identity(n);
  for (let column = 0; column < n; column++) {
    let pivot = column;
    for (let row = column + 1; row < n; row++) if (Math.abs(a[row]![column]!) > Math.abs(a[pivot]![column]!)) pivot = row;
    if (a[pivot]![column] === 0) throw new Error('Singular matrix');
    [a[column], a[pivot]] = [a[pivot]!, a[column]!];
    [result[column], result[pivot]] = [result[pivot]!, result[column]!];
    const p = a[column]![column]!;
    for (let k = 0; k < n; k++) {
      a[column]![k]! /= p;
      result[column]![k]! /= p;
    }
    for (let row = 0; row < n; row++) {
      if (row === column) continue;
      const f = a[row]![column]!;
      if (f === 0) continue;
      for (let k = 0; k < n; k++) {
        a[row]![k]! -= f * a[column]![k]!;
        result[row]![k]! -= f * result[column]![k]!;
      }
    }
  }
  return result;
}
export const inv = inverse;

/** np.linalg.det(m). */
export function det(m: Matrix): number {
  const a = m.map(row => row.map(toNumber));
  const n = a.length;
  let result = 1;
  for (let column = 0; column < n; column++) {
    let pivot = column;
    for (let row = column + 1; row < n; row++) if (Math.abs(a[row]![column]!) > Math.abs(a[pivot]![column]!)) pivot = row;
    if (a[pivot]![column] === 0) return 0;
    if (pivot !== column) {
      [a[column], a[pivot]] = [a[pivot]!, a[column]!];
      result = -result;
    }
    result *= a[column]![column]!;
    for (let row = column + 1; row < n; row++) {
      const f = a[row]![column]! / a[column]![column]!;
      for (let k = column; k < n; k++) a[row]![k]! -= f * a[column]![k]!;
    }
  }
  return result;
}

// ------------------------------------------------------------------------------------- comparisons

/** np.isclose(a, b): |a - b| <= atol + rtol * |b|, of numbers or element by element. */
export function isclose(a: NDArray, b: NDArray, rtol = 1e-5, atol = 1e-8): NDArray {
  return broadcast(a, b, (x, y) => Math.abs(toNumber(x) - toNumber(y)) <= atol + rtol * Math.abs(toNumber(y)));
}

/** np.allclose(a, b): whether all the numbers are close. */
export function allclose(a: NDArray, b: NDArray, rtol = 1e-5, atol = 1e-8): boolean {
  return flatValues(isclose(a, b, rtol, atol)).every(Boolean);
}

/** np.array_equal(a, b): the same shape and equal numbers. */
export function arrayEqual(a: NDArray, b: NDArray): boolean {
  const sa = shape(a);
  const sb = shape(b);
  return sa.length === sb.length && sa.every((d, i) => d === sb[i]) && flatValues(a).every((x, i) => toNumber(x) === toNumber(flatValues(b)[i]!));
}

// -------------------------------------------------------------------------------------------- indexing

/** A slice start:stop:step of an index (null for an omitted bound). */
export interface Slice {
  slice: true;
  start: number | null;
  stop: number | null;
  step: number | null;
}

/** start:stop:step in an index of get() and set(). */
export const slice = (start: number | null = null, stop: number | null = null, step: number | null = null): Slice => ({ slice: true, start, stop, step });

/** np.newaxis in an index. */
export const newaxis = null;

type Index = number | Slice | null | NDArray;

function sliceIndices(s: Slice, n: number): number[] {
  const step = s.step ?? 1;
  const clamp = (v: number, low: number, high: number) => Math.min(Math.max(v, low), high);
  const norm = (v: number | null, fallback: number) => (v === null ? fallback : v < 0 ? v + n : v);
  if (step > 0) {
    const start = clamp(norm(s.start, 0), 0, n);
    const stop = clamp(norm(s.stop, n), 0, n);
    return Array.from({ length: Math.max(0, Math.ceil((stop - start) / step)) }, (_, i) => start + i * step);
  }
  const start = clamp(norm(s.start, n - 1), -1, n - 1);
  const stop = clamp(s.stop === null ? -1 : norm(s.stop, -1), -1, n - 1);
  return Array.from({ length: Math.max(0, Math.ceil((stop - start) / step)) }, (_, i) => start + i * step);
}

const isSlice = (value: unknown): value is Slice => typeof value === 'object' && value !== null && (value as Slice).slice === true;

/** The positions an index item takes along an axis of length n: a number, a slice, integers or booleans. */
function positions(index: Index, n: number): { indices: number[]; keep: boolean } {
  if (typeof index === 'number') return { indices: [index < 0 ? index + n : index], keep: false };
  if (isSlice(index)) return { indices: sliceIndices(index, n), keep: true };
  const values = flatValues(index);
  if (values.length > 0 && typeof values[0] === 'boolean') return { indices: values.flatMap((v, i) => (v ? [i] : [])), keep: true };
  return { indices: values.map(v => (toNumber(v) < 0 ? toNumber(v) + n : toNumber(v))), keep: true };
}

/** a[index]: numbers, slices, np.newaxis, and one list of integers or booleans per axis. */
export function get(a: NDArray, ...index: Index[]): NDArray {
  // A boolean mask of the whole array: the selected items in a vector.
  if (index.length === 1 && !isSlice(index[0]) && isArrayLike(index[0]) && ndim(index[0]) > 1) {
    const mask = flatValues(index[0]);
    return flatValues(a).filter((_, i) => mask[i]);
  }
  const walk = (value: NDArray, items: Index[]): NDArray => {
    if (items.length === 0) return array(value);
    const [first, ...rest] = items;
    if (first === null) return [walk(value, rest)];
    const n = (value as NDArray[]).length;
    const { indices, keep } = positions(first, n);
    if (!keep) {
      const i = indices[0]!;
      if (i < 0 || i >= n) throw new RangeError(`Index ${first} is out of bounds for an axis of size ${n}`);
      return walk((value as NDArray[])[i], rest);
    }
    return indices.map(i => walk((value as NDArray[])[i], rest));
  };
  return walk(a, index);
}

/** a[index] = value, with the index of get(); the value broadcasts to the selected items. */
export function set(a: NDArray, ...args: [...Index[], NDArray]): void {
  const value = args[args.length - 1];
  const index = args.slice(0, -1) as Index[];
  if (index.length === 1 && !isSlice(index[0]) && isArrayLike(index[0]) && ndim(index[0]) > 1 && ndim(index[0]) === ndim(a)) {
    const mask = index[0];
    const assign = (target: NDArray, m: NDArray, v: NDArray): void => {
      (target as NDArray[]).forEach((item, i) => {
        if (isArrayLike(item)) assign(item, (m as NDArray[])[i], isArrayLike(v) ? (v as NDArray[])[i] : v);
        else if ((m as NDArray[])[i]) (target as NDArray[])[i] = isArrayLike(v) ? (v as NDArray[])[i] : v;
      });
    };
    assign(a, mask, value);
    return;
  }
  const walk = (target: NDArray, items: Index[], v: NDArray): void => {
    const [first, ...rest] = items;
    const n = (target as NDArray[]).length;
    const { indices, keep } = positions(first, n);
    const selected = keep ? indices : [indices[0]!];
    const vs = shape(v);
    selected.forEach((i, j) => {
      const part = keep && vs.length > 0 && isArrayLike(v) && vs.length >= 1 + rest.filter(r => isSlice(r) || isArrayLike(r)).length + (shape((target as NDArray[])[i]).length - rest.length > 0 ? shape((target as NDArray[])[i]).length - rest.length : 0)
        ? (v as NDArray[])[vs[0] === 1 ? 0 : j]
        : v;
      if (rest.length === 0) {
        if (isArrayLike((target as NDArray[])[i])) {
          const sub = (target as NDArray[])[i];
          const filled = broadcast(sub, part, (_, y) => y);
          (sub as NDArray[]).splice(0, (sub as NDArray[]).length, ...(filled as NDArray[]));
        } else (target as NDArray[])[i] = isArrayLike(part) ? item(part) : part;
      } else walk((target as NDArray[])[i], rest, part);
    });
  };
  walk(a, index, value);
}

// Kept for code generated before get() and set(): a part of a column, a row, or a block of a matrix.

/** Set a part of a column of a matrix, from the row `rowStart`. */
export function setColumn(m: Matrix, column: number, values: Iterable<number>, rowStart = 0): void {
  Array.from(values).forEach((value, i) => (m[rowStart + i]![column] = value));
}

/** Set a part of a row of a matrix, from the column `columnStart`. */
export function setRow(m: Matrix, row: number, values: Iterable<number>, columnStart = 0): void {
  Array.from(values).forEach((value, j) => (m[row]![columnStart + j] = value));
}

/** Set a block of a matrix, from the row `rowStart` and the column `columnStart`. */
export function setSubMatrix(m: Matrix, block: Iterable<Iterable<number>>, rowStart = 0, columnStart = 0): void {
  Array.from(block).forEach((values, i) => setRow(m, rowStart + i, values, columnStart));
}

// numpy dtypes as values (np.float64 in np.array(..., dtype=np.float64) or a.astype(np.int32)): their names.
export const float64 = 'float64';
export const float32 = 'float32';
export const int32 = 'int32';
export const int64 = 'int64';
export const uint32 = 'uint32';
export const intc = 'intc';
export const bool_ = 'bool';
