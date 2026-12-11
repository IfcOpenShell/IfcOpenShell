// This file was generated with the assistance of an AI coding tool.
// SPDX-License-Identifier: LGPL-3.0-or-later

// Python's decimal.Decimal and fractions.Fraction, as util uses them (see `runtime_modules` in
// src/transpiler/ts.yaml): exact decimal and rational numbers on BigInt. A Decimal is digits times
// 10 ** -scale; division keeps 28 significant digits, as Python's default context.

/** decimal.InvalidOperation: the text of a Decimal is not a number. */
export class InvalidOperation extends Error {
  override name = 'InvalidOperation';
}

export const ROUND_HALF_UP = 'ROUND_HALF_UP';
export const ROUND_HALF_EVEN = 'ROUND_HALF_EVEN';

const PRECISION = 28;

function pow10(n: number): bigint {
  return 10n ** BigInt(n);
}

/** Round digits / divisor to an integer: half away from zero (ROUND_HALF_UP) or half to even. */
function divideRound(digits: bigint, divisor: bigint, rounding: string): bigint {
  const negative = digits < 0n !== divisor < 0n;
  const a = digits < 0n ? -digits : digits;
  const b = divisor < 0n ? -divisor : divisor;
  let q = a / b;
  const twice = (a % b) * 2n;
  if (twice > b || (twice === b && (rounding === ROUND_HALF_UP || q % 2n === 1n))) q += 1n;
  return negative ? -q : q;
}

export class Decimal {
  constructor(
    readonly digits: bigint,
    readonly scale: number,
  ) {}

  /** decimal.Decimal(value): of a text, an integer, a number (by its shortest text) or a Decimal. */
  static from(value: unknown = 0): Decimal {
    if (value instanceof Decimal) return value;
    if (typeof value === 'bigint') return new Decimal(value, 0);
    if (typeof value === 'number') {
      if (!Number.isFinite(value)) throw new InvalidOperation(`Decimal of ${value}`);
      if (Number.isInteger(value)) return new Decimal(BigInt(value), 0);
      // The exact value of the binary number, as Python's Decimal(float): mantissa * 2 ** exponent.
      const view = new DataView(new ArrayBuffer(8));
      view.setFloat64(0, value);
      const bits = view.getBigUint64(0);
      const negative = bits >> 63n === 1n;
      const biased = Number((bits >> 52n) & 0x7ffn);
      let mantissa = bits & 0xfffffffffffffn;
      let exponent = biased === 0 ? -1074 : biased - 1075;
      if (biased !== 0) mantissa |= 1n << 52n;
      while (mantissa % 2n === 0n && exponent < 0) {
        mantissa /= 2n;
        exponent += 1;
      }
      // mantissa / 2 ** k is mantissa * 5 ** k / 10 ** k.
      const digits = mantissa * 5n ** BigInt(-exponent);
      return new Decimal(negative ? -digits : digits, -exponent);
    }
    const text = String(value).trim().replace(/_/g, '');
    const match = /^([+-])?(\d*)(?:\.(\d*))?(?:[eE]([+-]?\d+))?$/.exec(text);
    if (!match || (match[2] === '' && (match[3] ?? '') === '')) throw new InvalidOperation(`Invalid literal for Decimal: ${JSON.stringify(value)}`);
    const fraction = match[3] ?? '';
    let digits = BigInt((match[2] || '0') + fraction);
    if (match[1] === '-') digits = -digits;
    return new Decimal(digits, fraction.length - Number(match[4] ?? 0));
  }

  private aligned(other: Decimal): [bigint, bigint, number] {
    const scale = Math.max(this.scale, other.scale);
    return [this.digits * pow10(scale - this.scale), other.digits * pow10(scale - other.scale), scale];
  }

  add(other: unknown): Decimal {
    const [a, b, scale] = this.aligned(Decimal.from(other));
    return new Decimal(a + b, scale);
  }

  sub(other: unknown): Decimal {
    const [a, b, scale] = this.aligned(Decimal.from(other));
    return new Decimal(a - b, scale);
  }

  mul(other: unknown): Decimal {
    const o = Decimal.from(other);
    return new Decimal(this.digits * o.digits, this.scale + o.scale);
  }

  div(other: unknown): Decimal {
    const o = Decimal.from(other);
    if (o.digits === 0n) throw new Error('decimal.DivisionByZero');
    // Enough digits for PRECISION significant digits, then the exact quotient when it ends early.
    const extra = PRECISION + Math.max(0, o.digits.toString().length - this.digits.toString().length) + 2;
    const digits = divideRound(this.digits * pow10(extra), o.digits, ROUND_HALF_EVEN);
    return new Decimal(digits, this.scale - o.scale + extra).normalized();
  }

  mod(other: unknown): Decimal {
    // Python's Decimal % has the sign of the dividend.
    const [a, b, scale] = this.aligned(Decimal.from(other));
    return new Decimal(a % b, scale);
  }

  neg(): Decimal {
    return new Decimal(-this.digits, this.scale);
  }

  compare(other: unknown): number {
    const [a, b] = this.aligned(Decimal.from(other));
    return a < b ? -1 : a > b ? 1 : 0;
  }

  /** Without the trailing zeros that division adds, at most PRECISION significant digits. */
  private normalized(): Decimal {
    let { digits, scale } = this;
    const length = (digits < 0n ? -digits : digits).toString().length;
    if (length > PRECISION) {
      const cut = length - PRECISION;
      digits = divideRound(digits, pow10(cut), ROUND_HALF_EVEN);
      scale -= cut;
    }
    while (scale > 0 && digits % 10n === 0n && digits !== 0n) {
      digits /= 10n;
      scale -= 1;
    }
    return new Decimal(digits, scale);
  }

  /** d.quantize(exp, rounding): rounded to the exponent of exp. */
  quantize(exp: unknown, rounding: string = ROUND_HALF_EVEN): Decimal {
    const target = Decimal.from(exp).scale;
    if (target >= this.scale) return new Decimal(this.digits * pow10(target - this.scale), target);
    return new Decimal(divideRound(this.digits, pow10(this.scale - target), rounding), target);
  }

  /** int(d): toward zero. */
  toInt(): number {
    const value = this.scale >= 0 ? this.digits / pow10(this.scale) : this.digits * pow10(-this.scale);
    return Number(value);
  }

  /** round(d): the nearest integer, halves to even, as Python's round() of a Decimal. */
  round(): number {
    return Number(this.scale > 0 ? divideRound(this.digits, pow10(this.scale), ROUND_HALF_EVEN) : this.digits * pow10(-this.scale));
  }

  toNumber(): number {
    return Number(this.toString());
  }

  /** str(d): as Python writes it (exponent form for small and large exponents). */
  toString(): string {
    const negative = this.digits < 0n;
    const coefficient = (negative ? -this.digits : this.digits).toString();
    const exponent = -this.scale;
    const adjusted = exponent + coefficient.length - 1;
    let text: string;
    if (exponent <= 0 && adjusted >= -6) {
      if (exponent === 0) text = coefficient;
      else {
        const point = coefficient.length + exponent;
        text = point > 0 ? `${coefficient.slice(0, point)}.${coefficient.slice(point)}` : `0.${'0'.repeat(-point)}${coefficient}`;
      }
    } else {
      const mantissa = coefficient.length > 1 ? `${coefficient[0]}.${coefficient.slice(1)}` : coefficient;
      text = `${mantissa}E${adjusted >= 0 ? '+' : ''}${adjusted}`;
    }
    return negative ? `-${text}` : text;
  }
}

/** decimal.Decimal(value) as a call, as Python writes it. */
export const decimal = (value: unknown = 0): Decimal => Decimal.from(value);

function gcd(a: bigint, b: bigint): bigint {
  a = a < 0n ? -a : a;
  b = b < 0n ? -b : b;
  while (b) [a, b] = [b, a % b];
  return a;
}

/** fractions.Fraction(numerator, denominator) of integers, in lowest terms with a positive denominator. */
export class Fraction {
  readonly numerator: number;
  readonly denominator: number;
  constructor(numerator: number, denominator = 1) {
    if (!Number.isInteger(numerator) || !Number.isInteger(denominator)) throw new TypeError('Fraction of integers only');
    if (denominator === 0) throw new Error('ZeroDivisionError: Fraction(n, 0)');
    let n = BigInt(numerator);
    let d = BigInt(denominator);
    if (d < 0n) [n, d] = [-n, -d];
    const g = gcd(n, d) || 1n;
    this.numerator = Number(n / g);
    this.denominator = Number(d / g);
  }
}

/** fractions.Fraction(n, d) as a call, as Python writes it. */
export const fraction = (numerator: number, denominator = 1): Fraction => new Fraction(numerator, denominator);
