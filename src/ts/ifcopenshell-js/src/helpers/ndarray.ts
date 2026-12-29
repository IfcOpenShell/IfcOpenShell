// This file was generated with the assistance of an AI coding tool.
// SPDX-License-Identifier: LGPL-3.0-or-later

// np.array and np.asarray for the generated code (see the numpy rules in src/transpiler/ts.yaml). numpy reads
// lists that hold arrays ([v0, v1] with v0 and v1 arrays); numpy-ts reads nested lists of numbers only, and
// gives NaN for an array in a list. The transpiler uses these functions where it cannot see what a value holds.

import * as np from 'numpy-ts';

function numbers(value: unknown): unknown {
  if (value instanceof np.NDArray) return value.tolist();
  if (Array.isArray(value)) return value.map(numbers);
  if (value !== null && typeof value === 'object' && Symbol.iterator in value && typeof value !== 'string') {
    return Array.from(value as Iterable<unknown>, numbers);
  }
  return value;
}

/** numpy's np.asarray: an array stays as it is, a list (of numbers or of arrays) becomes an array. */
export function asarray(value: unknown, dtype?: np.DType): np.NDArray {
  if (value instanceof np.NDArray && dtype === undefined) return value;
  return np.array(numbers(value) as number[], dtype) as np.NDArray;
}

/** numpy's np.array: always a new array. */
export function array(value: unknown, dtype?: np.DType): np.NDArray {
  return value instanceof np.NDArray && dtype === undefined ? value.copy() : asarray(value, dtype);
}
