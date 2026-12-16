// This file was generated with the assistance of an AI coding tool.
// SPDX-License-Identifier: LGPL-3.0-or-later

// Python's == for the generated code (see the comparison rules in src/transpiler/ts.yaml): sets, dicts and
// lists compare by their items, as in Python. Entities compare by identity, as a File keeps one wrapper per
// entity. A dict is a Map or an object in the generated code, and the two compare as dicts.

function isMapping(value: unknown): value is Map<unknown, unknown> | Record<string, unknown> {
  if (value instanceof Map) return true;
  if (value === null || typeof value !== 'object' || Array.isArray(value) || ArrayBuffer.isView(value)) return false;
  const prototype = Object.getPrototypeOf(value);
  return prototype === Object.prototype || prototype === null;
}

function entries(value: Map<unknown, unknown> | Record<string, unknown>): [unknown, unknown][] {
  return value instanceof Map ? [...value.entries()] : Object.entries(value);
}

function lookup(value: Map<unknown, unknown> | Record<string, unknown>, key: unknown): [boolean, unknown] {
  if (value instanceof Map) return [value.has(key), value.get(key)];
  return typeof key === 'string' && Object.hasOwn(value, key) ? [true, value[key]] : [false, undefined];
}

/** Python's a == b. */
export function equals(a: unknown, b: unknown): boolean {
  if (a === b) return true;
  // None == None; JS has null and undefined for it.
  if (a === null || a === undefined || b === null || b === undefined) return (a ?? null) === (b ?? null);
  // Typed values (IfcLabel('x'), id 0) compare by class and value, as entity_instance.__eq__ does.
  const typed = (v: unknown): v is { id(): number; isA(withSchema?: boolean): string; wrappedValue: unknown } =>
    typeof v === 'object' && v !== null && typeof (v as { isA?: unknown }).isA === 'function' && typeof (v as { id?: unknown }).id === 'function' && (v as { id(): number }).id() === 0;
  if (typed(a) && typed(b)) return a.isA(true) === b.isA(true) && equals(a.wrappedValue, b.wrappedValue);
  if (typed(a) !== typed(b) && (typeof a !== 'object' || typeof b !== 'object')) return equals(typed(a) ? a.wrappedValue : a, typed(b) ? b.wrappedValue : b);
  if (a instanceof Set || b instanceof Set) {
    if (!(a instanceof Set && b instanceof Set) || a.size !== b.size) return false;
    for (const item of a) {
      if (!b.has(item) && ![...b].some(other => equals(item, other))) return false;
    }
    return true;
  }
  if (isMapping(a) || isMapping(b)) {
    if (!(isMapping(a) && isMapping(b))) return false;
    const items = entries(a);
    if (items.length !== entries(b).length) return false;
    return items.every(([key, value]) => {
      const [found, other] = lookup(b, key);
      return found && equals(value, other);
    });
  }
  // Values that compare themselves (Temporal dates and times): their equals(), between values of one class.
  if (typeof a === 'object' && typeof b === 'object' && Object.getPrototypeOf(a) === Object.getPrototypeOf(b)) {
    const own = (a as { equals?: unknown }).equals;
    if (typeof own === 'function') return Boolean((own as (other: unknown) => unknown).call(a, b));
  }
  const sequence = (value: unknown): value is ArrayLike<unknown> => Array.isArray(value) || (ArrayBuffer.isView(value) && !(value instanceof DataView));
  if (sequence(a) || sequence(b)) {
    if (!(sequence(a) && sequence(b)) || a.length !== b.length) return false;
    return Array.from(a).every((item, index) => equals(item, b[index]));
  }
  return false;
}

// Python's truth, len(), in and copy() of a value of any type. The generated tests use them where the Python
// tests leave a value untyped; util and api get the types of their values instead.

/** Python's bool(value). */
export function truthy(value: unknown): boolean {
  if (value === null || value === undefined) return false;
  if (typeof value === 'number') return value !== 0 && !Number.isNaN(value);
  if (typeof value === 'string' || Array.isArray(value)) return value.length > 0;
  if (value instanceof Set || value instanceof Map) return value.size > 0;
  if (ArrayBuffer.isView(value)) return (value as unknown as ArrayLike<unknown>).length > 0;
  if (isMapping(value)) return Object.keys(value).length > 0;
  return Boolean(value);
}

/**
 * Python's ordering of a and b: below 0 when a < b, 0 when equal, above 0 when a > b. Numbers, strings,
 * Temporal dates and times (their static compare()), and lists and tuples item by item. Other values
 * throw, as Python's TypeError.
 */
export function order(a: unknown, b: unknown): number {
  if (typeof a === 'number' && typeof b === 'number') return a - b;
  if (typeof a === 'boolean' || typeof b === 'boolean') return order(Number(a), Number(b));
  if (typeof a === 'string' && typeof b === 'string') return a < b ? -1 : a > b ? 1 : 0;
  if (Array.isArray(a) && Array.isArray(b)) {
    for (let i = 0; i < Math.min(a.length, b.length); i++) {
      const result = order(a[i], b[i]);
      if (result !== 0) return result;
    }
    return a.length - b.length;
  }
  if (typeof a === 'object' && a !== null && typeof b === 'object' && b !== null && Object.getPrototypeOf(a) === Object.getPrototypeOf(b)) {
    const compare = (a.constructor as { compare?: unknown }).compare;
    if (typeof compare === 'function') return Number((compare as (x: unknown, y: unknown) => unknown)(a, b));
  }
  throw new TypeError(`'<' not supported between ${typeof a} and ${typeof b}`);
}

/** Python's str(value) for None and booleans ("None", "True", "False"); String() of anything else. */
export function str(value: unknown): string {
  if (value === null || value === undefined) return 'None';
  if (typeof value === 'boolean') return value ? 'True' : 'False';
  return String(value);
}

/** Python's len(value). */
export function len(value: unknown): number {
  if (typeof value === 'string' || Array.isArray(value) || ArrayBuffer.isView(value)) return (value as ArrayLike<unknown>).length;
  if (value instanceof Set || value instanceof Map) return value.size;
  if (isMapping(value)) return Object.keys(value).length;
  const length = (value as { length?: unknown } | null)?.length;
  if (typeof length === 'number') return length;
  // An iterable that has no length (an entity instance: its attribute count).
  if (value !== null && typeof value === 'object' && Symbol.iterator in value) return Array.from(value as Iterable<unknown>).length;
  throw new TypeError(`object of type ${typeof value} has no len()`);
}

/** Python's item in container. */
export function contains(container: unknown, item: unknown): boolean {
  if (typeof container === 'string') return container.includes(String(item));
  if (container instanceof Set || container instanceof Map) return container.has(item) || [...container.keys()].some(key => equals(key, item));
  if (Array.isArray(container) || ArrayBuffer.isView(container)) return Array.from(container as ArrayLike<unknown>).some(value => equals(value, item));
  if (isMapping(container)) return typeof item === 'string' && Object.hasOwn(container, item);
  if (container !== null && typeof container === 'object' && Symbol.iterator in container) return [...(container as Iterable<unknown>)].some(value => equals(value, item));
  throw new TypeError(`argument of type ${typeof container} is not iterable`);
}

/** Python's value.copy(): a shallow copy of a list, set or dict. */
export function copy<T>(value: T): T {
  if (Array.isArray(value)) return [...value] as T;
  if (value instanceof Set) return new Set(value) as T;
  if (value instanceof Map) return new Map(value) as T;
  if (isMapping(value)) return { ...value } as T;
  return value;
}
