import { existsSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect } from 'vitest';
import { EntityInstance, init } from 'ifcopenshell';
import type { IfcOpenShell } from 'ifcopenshell';

const wasmDir = process.env.IFCOPENSHELL_WASM_DIR
  ? resolve(process.env.IFCOPENSHELL_WASM_DIR)
  : null;

export const wasmAvailable = wasmDir !== null
  && existsSync(resolve(wasmDir, 'ifcopenshell_api.mjs'))
  && existsSync(resolve(wasmDir, 'ifcopenshell_wasm.node.mjs'))
  && existsSync(resolve(wasmDir, 'ifcopenshell_wasm.wasm'))
  && existsSync(resolve(wasmDir, 'ifcopenshell_plugins.json'));

export const describeOrSkip = wasmAvailable ? describe : describe.skip;

const isPlainObject = (value: unknown): value is Record<string, unknown> =>
  typeof value === 'object' && value !== null && Object.getPrototypeOf(value) === Object.prototype;

// expect().toEqual() in the tests: an open file keeps one wrapper per entity, so entities are equal when they
// are the same object; typed values such as IfcLabel("x") (id 0) are equal by class and value. Numbers are
// equal by ===, as 0 and -0 are. A Python dict is a Map or an object in the generated code: the two are equal
// by their entries. vitest compares other values (lists, sets, maps, objects) by content.
expect.addEqualityTesters([
  function ifcEquality(a: unknown, b: unknown, customTesters) {
    if (typeof a === 'number' && typeof b === 'number') return a === b;
    if (a instanceof Map && isPlainObject(b)) return this.equals(Object.fromEntries(a), b, customTesters);
    if (isPlainObject(a) && b instanceof Map) return this.equals(a, Object.fromEntries(b), customTesters);
    if (!(a instanceof EntityInstance) || !(b instanceof EntityInstance)) return undefined;
    if (a === b) return true;
    return a.id() === 0 && b.id() === 0 && a.isA() === b.isA() && this.equals(a.wrappedValue, b.wrappedValue, customTesters);
  },
]);

export async function createInstance(): Promise<IfcOpenShell> {
  return init();
}
