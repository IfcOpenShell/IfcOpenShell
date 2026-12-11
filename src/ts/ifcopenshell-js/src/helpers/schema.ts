// This file was generated with the assistance of an AI coding tool.
// SPDX-License-Identifier: LGPL-3.0-or-later

// Schema classes of the WASM build as the generated code sees ifcopenshell_wrapper: isinstance() and the
// text that str() and repr() give in Python (the __repr__ methods of src/ifcwrap/IfcParseWrapper.i).
// In the WASM build a subclass (entity, named_type) is not a JS subclass of its base, so isInstance() tests
// each class that Python counts.

import { ifcopenshell } from '../init.js';

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type Native = any;

const SUBCLASSES: Record<string, string[]> = {
  IfcOpenshellDeclaration: ['IfcOpenshellDeclaration', 'IfcOpenshellEntity', 'IfcOpenshellTypeDeclaration', 'IfcOpenshellSelectType', 'IfcOpenshellEnumeration'],
  IfcOpenshellParameterType: ['IfcOpenshellParameterType', 'IfcOpenshellNamedType', 'IfcOpenshellSimpleType', 'IfcOpenshellAggregationType'],
};

/** Python's isinstance(value, ifcopenshell_wrapper.<class>), with the class by its WASM name. */
// A base handle (a declaration, a parameter type) is a subclass when its cast to that subclass succeeds.
const CASTS: Record<string, string> = {
  IfcOpenshellEntity: 'asEntity',
  IfcOpenshellTypeDeclaration: 'asTypeDeclaration',
  IfcOpenshellSelectType: 'asSelectType',
  IfcOpenshellEnumeration: 'asEnumerationType',
  IfcOpenshellNamedType: 'asNamedType',
  IfcOpenshellSimpleType: 'asSimpleType',
  IfcOpenshellAggregationType: 'asAggregationType',
};

export function isInstance(value: unknown, className: string): boolean {
  const module = ifcopenshell as unknown as Record<string, new (...args: never[]) => unknown>;
  if ((SUBCLASSES[className] ?? [className]).some(name => module[name] !== undefined && value instanceof module[name])) return true;
  const cast = CASTS[className];
  const method = cast ? (value as Record<string, unknown> | null)?.[cast] : undefined;
  return typeof method === 'function' && (method as () => unknown).call(value) !== null;
}

const DATA_TYPES = ['binary', 'boolean', 'integer', 'logical', 'number', 'real', 'string'];
const AGGREGATIONS = ['array', 'bag', 'list', 'set'];

function bound(value: number): string {
  return value === -1 ? '?' : String(value);
}

function declarationRepr(declaration: Native): string {
  const name = declaration.name();
  const typeDeclaration = declaration.asTypeDeclaration?.();
  if (typeDeclaration) return `<type ${name}: ${repr(typeDeclaration.declaredType())}>`;
  const select = declaration.asSelectType?.();
  if (select) return `<select ${name}: (${select.selectList().map((d: Native) => repr(d)).join(' | ')})>`;
  const enumeration = declaration.asEnumerationType?.();
  if (enumeration) return `<enumeration ${name}: (${enumeration.enumerationItems().join(', ')})>`;
  return `<entity ${name}>`;
}

/** Python's repr() of an ifcopenshell_wrapper schema value (str() gives the same text). */
export function repr(value: Native): string {
  if (value === null || value === undefined) return 'None';
  if (isInstance(value, 'IfcOpenshellAttribute')) {
    return `<attribute ${value.name()}${value.optional() ? '?' : ''}: ${repr(value.typeOfAttribute())}>`;
  }
  if (isInstance(value, 'IfcOpenshellDeclaration') && typeof value.name === 'function') return declarationRepr(value);
  if (isInstance(value, 'IfcOpenshellParameterType')) {
    const named = value.asNamedType?.();
    if (named) return declarationRepr(named.declaredType());
    const simple = value.asSimpleType?.();
    if (simple) return `<${DATA_TYPES[simple.declaredType()]}>`;
    const aggregation = value.asAggregationType?.();
    if (aggregation) {
      const kind = AGGREGATIONS[aggregation.typeOfAggregation()];
      return `<${kind} [${bound(aggregation.bound1())}:${bound(aggregation.bound2())}] of ${repr(aggregation.typeOfElement())}>`;
    }
  }
  return String(value);
}
