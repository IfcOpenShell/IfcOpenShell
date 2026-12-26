// This file was generated with the assistance of an AI coding tool.
// SPDX-License-Identifier: LGPL-3.0-or-later

// Tuples as keys of Maps and items of Sets, for the generated code (see the `mapkey` filter of
// src/transpiler/transpile.py). Python compares tuple keys by value; a JS Map compares arrays by
// reference. key() gives one array for all tuples with the same items, so the Map finds it, and
// frozenset() gives one Set for all frozensets with the same items.

interface Node {
  values: Map<unknown, Node>;
  // Entities and other objects: weak, so a tuple does not keep the entities of a closed file alive.
  objects: WeakMap<object, Node>;
  tuple?: unknown[];
  set?: Set<unknown>;
}

const root: Node = { values: new Map(), objects: new WeakMap() };
const frozenRoot: Node = { values: new Map(), objects: new WeakMap() };

// A frozenset has no order: its items go through the trie in one order, numbers first, then strings,
// then objects in the order they were first seen.
const objectOrder = new WeakMap<object, number>();
let nextObject = 0;
function rank(item: unknown): [number, number | string] {
  if (typeof item === 'number') return [0, item];
  if (typeof item === 'string' || typeof item === 'boolean' || item === null || item === undefined) return [1, String(item)];
  let order = objectOrder.get(item as object);
  if (order === undefined) objectOrder.set(item as object, (order = nextObject++));
  return [2, order];
}

function child(node: Node, item: unknown): Node {
  const object = item !== null && (typeof item === 'object' || typeof item === 'function');
  let next = object ? node.objects.get(item as object) : node.values.get(item);
  if (next === undefined) {
    next = { values: new Map(), objects: new WeakMap() };
    if (object) node.objects.set(item as object, next);
    else node.values.set(item, next);
  }
  return next;
}

/** The one array for this tuple's items (tuples in it too); any other value as it is. */
export function key<T>(value: T): T {
  if (!Array.isArray(value)) return value;
  const items = value.map(item => key(item));
  let node = root;
  for (const item of items) node = child(node, item);
  return (node.tuple ??= items) as T;
}

/** frozenset(values): the one Set for these items, so Maps and Sets find a frozenset by its items, as in Python. */
export function frozenset<T>(values: Iterable<T> = []): Set<T> {
  const ranked = [...new Set(Array.from(values, item => key(item)))].map(item => [rank(item), item] as const);
  ranked.sort(([a], [b]) => a[0] - b[0] || (a[1] < b[1] ? -1 : a[1] > b[1] ? 1 : 0));
  let node = frozenRoot;
  for (const [, item] of ranked) node = child(node, item);
  return (node.set ??= new Set(ranked.map(([, item]) => item))) as Set<T>;
}

/** The camelCase name of a Python snake_case name, as the transpiler writes it (camel() of transpile.py). */
export function camel(name: string): string {
  const stripped = name.replace(/^_+/, '');
  if (!stripped || stripped.toUpperCase() === stripped) return name;
  const core = stripped.replace(/_+$/, '');
  const [head, ...rest] = core.split('_');
  return name.slice(0, name.length - stripped.length) + head + rest.map(part => (part ? part[0]!.toUpperCase() + part.slice(1) : '_')).join('');
}

/** f(**values) with a dict built at run time: its items as the options of a generated function, by their
 * camelCase names, without the names that the call passes by position. */
export function keywords(values: Record<string, unknown> | Map<string, unknown>, consumed: string[] = []): Record<string, unknown> {
  const entries = values instanceof Map ? [...values.entries()] : Object.entries(values);
  return Object.fromEntries(entries.filter(([name]) => !consumed.includes(name)).map(([name, value]) => [camel(name), value]));
}
