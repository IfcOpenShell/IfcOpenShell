// This file was generated with the assistance of an AI coding tool.
// SPDX-License-Identifier: LGPL-3.0-or-later

// Python's random.Random, as the tests use it (see `runtime_modules` in src/transpiler/ts.yaml):
// the Mersenne Twister of CPython, seeded from an integer as CPython seeds it. The same seed gives
// the same numbers, choices and samples as in Python.

const N = 624;
const M = 397;

/** random.Random: a Mersenne Twister with CPython's seeding and its methods. */
export class Random {
  private readonly state = new Uint32Array(N);
  private index = N;

  constructor(seed = 0) {
    this.seed(seed);
  }

  /** random.seed(n) of an integer: the 32-bit words of abs(n), the lowest first. */
  seed(seed: number): void {
    let value = BigInt(Math.abs(Math.trunc(seed)));
    const key: number[] = [];
    do {
      key.push(Number(value & 0xffffffffn));
      value >>= 32n;
    } while (value > 0n);
    this.initByArray(key);
  }

  private initGenrand(seed: number): void {
    const mt = this.state;
    mt[0] = seed >>> 0;
    for (let i = 1; i < N; i++) {
      const previous = mt[i - 1]! ^ (mt[i - 1]! >>> 30);
      mt[i] = (Math.imul(1812433253, previous) + i) >>> 0;
    }
    this.index = N;
  }

  private initByArray(key: number[]): void {
    const mt = this.state;
    this.initGenrand(19650218);
    let i = 1;
    let j = 0;
    for (let k = Math.max(N, key.length); k > 0; k--) {
      const previous = mt[i - 1]! ^ (mt[i - 1]! >>> 30);
      mt[i] = ((mt[i]! ^ Math.imul(previous, 1664525)) + key[j]! + j) >>> 0;
      i++;
      j++;
      if (i >= N) {
        mt[0] = mt[N - 1]!;
        i = 1;
      }
      if (j >= key.length) j = 0;
    }
    for (let k = N - 1; k > 0; k--) {
      const previous = mt[i - 1]! ^ (mt[i - 1]! >>> 30);
      mt[i] = ((mt[i]! ^ Math.imul(previous, 1566083941)) - i) >>> 0;
      i++;
      if (i >= N) {
        mt[0] = mt[N - 1]!;
        i = 1;
      }
    }
    mt[0] = 0x80000000;
  }

  private next(): number {
    const mt = this.state;
    if (this.index >= N) {
      for (let k = 0; k < N; k++) {
        const y = (mt[k]! & 0x80000000) | (mt[(k + 1) % N]! & 0x7fffffff);
        mt[k] = mt[(k + M) % N]! ^ (y >>> 1) ^ (y & 1 ? 0x9908b0df : 0);
      }
      this.index = 0;
    }
    let y = mt[this.index++]!;
    y ^= y >>> 11;
    y ^= (y << 7) & 0x9d2c5680;
    y ^= (y << 15) & 0xefc60000;
    y ^= y >>> 18;
    return y >>> 0;
  }

  /** random(): a float in [0, 1) from 53 random bits. */
  random(): number {
    const a = this.next() >>> 5;
    const b = this.next() >>> 6;
    return (a * 67108864 + b) / 9007199254740992;
  }

  /** getrandbits(k) for k up to 32. */
  getrandbits(k: number): number {
    if (k <= 0) return 0;
    if (k > 32) throw new RangeError('getrandbits() of more than 32 bits is not ported');
    return this.next() >>> (32 - k);
  }

  // _randbelow(n): an integer in [0, n), by rejection of getrandbits(n.bit_length()).
  private below(n: number): number {
    const bits = 32 - Math.clz32(n);
    let r = this.getrandbits(bits);
    while (r >= n) r = this.getrandbits(bits);
    return r;
  }

  /** randrange(start, stop): an integer in [start, stop). */
  randrange(start: number, stop?: number): number {
    if (stop === undefined) return this.below(start);
    if (stop <= start) throw new RangeError(`empty range in randrange(${start}, ${stop})`);
    return start + this.below(stop - start);
  }

  /** randint(a, b): an integer in [a, b]. */
  randint(a: number, b: number): number {
    return this.randrange(a, b + 1);
  }

  /** choice(seq): one item of a sequence. */
  choice<T>(seq: ArrayLike<T>): T {
    if (!seq.length) throw new RangeError('Cannot choose from an empty sequence');
    return seq[this.below(seq.length)]!;
  }

  /** sample(population, k): k distinct items, in the order of selection. */
  sample<T>(population: Iterable<T> | ArrayLike<T>, k: number | { k: number }): T[] {
    const count = typeof k === 'number' ? k : k.k;
    const items = Array.from(population as Iterable<T>);
    const n = items.length;
    if (count < 0 || count > n) throw new RangeError('Sample larger than population or is negative');
    let setsize = 21;
    if (count > 5) setsize += 4 ** Math.ceil(Math.log(count * 3) / Math.log(4));
    const result: T[] = [];
    if (n <= setsize) {
      const pool = [...items];
      for (let i = 0; i < count; i++) {
        const j = this.below(n - i);
        result.push(pool[j]!);
        pool[j] = pool[n - i - 1]!;
      }
      return result;
    }
    const selected = new Set<number>();
    for (let i = 0; i < count; i++) {
      let j = this.below(n);
      while (selected.has(j)) j = this.below(n);
      selected.add(j);
      result.push(items[j]!);
    }
    return result;
  }
}

/** random.Random(seed) as a call, as Python writes it. */
export const random = (seed = 0): Random => new Random(seed);
