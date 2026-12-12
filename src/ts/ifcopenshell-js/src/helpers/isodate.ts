// This file was generated with the assistance of an AI coding tool.
// SPDX-License-Identifier: LGPL-3.0-or-later

// What util/date uses of the Python packages isodate and dateutil, for the generated code (see
// `runtime_modules` in src/transpiler/ts.yaml). A timedelta is a number of microseconds in the generated
// code; a duration with years or months is a Duration, as isodate gives it.

import { Temporal } from './temporal.js';

const SECOND = 1_000_000;
const DAY = 86_400 * SECOND;

/** isodate.Duration: calendar years and months, and a timedelta (`tdelta`, microseconds). */
export class Duration {
  years: number;
  months: number;
  tdelta: number;
  constructor(options: { days?: number; seconds?: number; microseconds?: number; milliseconds?: number; minutes?: number; hours?: number; weeks?: number; months?: number; years?: number } = {}) {
    this.years = options.years ?? 0;
    this.months = options.months ?? 0;
    this.tdelta =
      (options.weeks ?? 0) * 7 * DAY +
      (options.days ?? 0) * DAY +
      (options.hours ?? 0) * 3600 * SECOND +
      (options.minutes ?? 0) * 60 * SECOND +
      (options.seconds ?? 0) * SECOND +
      (options.milliseconds ?? 0) * 1000 +
      (options.microseconds ?? 0);
  }
  // isodate gives the attributes of the timedelta part: days, seconds and microseconds, as timedelta keeps them.
  /** The microseconds of the timedelta part: isodate forwards other attributes (total_seconds()) to it. */
  valueOf(): number {
    return this.tdelta;
  }
  get days(): number {
    return Math.floor(this.tdelta / DAY);
  }
  get seconds(): number {
    return Math.floor((this.tdelta - this.days * DAY) / SECOND);
  }
  get microseconds(): number {
    return this.tdelta - this.days * DAY - this.seconds * SECOND;
  }
}

/** isodate.Duration(...) as a call, as Python writes it. */
export const duration = (options: ConstructorParameters<typeof Duration>[0] = {}): Duration => new Duration(options);

const PATTERN = /^([+-])?P(?:(\d+(?:[.,]\d+)?)Y)?(?:(\d+(?:[.,]\d+)?)M)?(?:(\d+(?:[.,]\d+)?)W)?(?:(\d+(?:[.,]\d+)?)D)?(?:T(?:(\d+(?:[.,]\d+)?)H)?(?:(\d+(?:[.,]\d+)?)M)?(?:(\d+(?:[.,]\d+)?)S)?)?$/;

/** isodate.parse_duration(text): microseconds, or a Duration when the text has years or months. */
// eslint-disable-next-line @typescript-eslint/no-explicit-any -- a timedelta (number) or a Duration, as in isodate
export function parseDuration(text: string): any {
  const match = PATTERN.exec(text.trim());
  if (!match || text.trim() === 'P' || text.trim().endsWith('T')) throw new Error(`Unable to parse duration string ${JSON.stringify(text)}`);
  const n = (i: number) => (match[i] ? Number(match[i]!.replace(',', '.')) : 0);
  const sign = match[1] === '-' ? -1 : 1;
  const duration = new Duration({ years: n(2), months: n(3), weeks: n(4), days: n(5), hours: n(6), minutes: n(7), seconds: n(8) });
  duration.tdelta = Math.round(duration.tdelta);
  if (!duration.years && !duration.months) return sign * duration.tdelta;
  duration.years *= sign;
  duration.months *= sign;
  duration.tdelta *= sign;
  return duration;
}

/** isodate.duration_isoformat(duration): P...Y...M...DT...H...M...S, as isodate writes it (P%P). */
export function durationIsoformat(value: number | Duration): string {
  const years = typeof value === 'number' ? 0 : value.years;
  const months = typeof value === 'number' ? 0 : value.months;
  let micro = typeof value === 'number' ? value : value.tdelta;
  const negative = micro < 0 && !years && !months;
  if (negative) micro = -micro;
  // timedelta keeps days, seconds and microseconds, with only days negative.
  const days = Math.floor(micro / DAY);
  let rest = micro - days * DAY;
  const hours = Math.floor(rest / (3600 * SECOND));
  rest -= hours * 3600 * SECOND;
  const minutes = Math.floor(rest / (60 * SECOND));
  rest -= minutes * 60 * SECOND;
  const seconds = rest / SECOND;
  let out = 'P';
  if (years) out += `${years}Y`;
  if (months) out += `${months}M`;
  if (days) out += `${days}D`;
  if (hours || minutes || seconds) {
    out += 'T';
    if (hours) out += `${hours}H`;
    if (minutes) out += `${minutes}M`;
    if (seconds) out += `${Number.isInteger(seconds) ? seconds : Number(seconds.toFixed(6))}S`;
  }
  if (out === 'P') out = 'P0D';
  return negative ? `-${out}` : out;
}

/** dateutil.parser.isoparse(text): a PlainDateTime (a date alone is at midnight). */
export function isoparse(text: string): Temporal.PlainDateTime {
  const value = text.trim().replace(/Z$|[+-]\d\d:?\d\d$/, '');
  return value.includes('T') || value.includes(' ') ? Temporal.PlainDateTime.from(value.replace(' ', 'T')) : Temporal.PlainDate.from(value).toPlainDateTime();
}

const MONTHS = ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'];

/** dateutil.parser.parse(text, dayfirst=, fuzzy=): the numeric and month-name forms that util/date meets. */
export function parse(text: string, options: { dayfirst?: boolean; fuzzy?: boolean } = {}): Temporal.PlainDateTime {
  try {
    return isoparse(text);
  } catch {
    // Not ISO 8601: day, month and year in another order.
  }
  const lower = text.toLowerCase();
  const time = /(\d{1,2}):(\d{2})(?::(\d{2}))?/.exec(lower);
  const withoutTime = time ? lower.replace(time[0], ' ') : lower;
  const monthName = MONTHS.findIndex(m => new RegExp(`\\b${m}`).test(withoutTime));
  const numbers = (withoutTime.match(/\d+/g) ?? []).map(Number);
  let year: number | undefined;
  let month: number | undefined;
  let day: number | undefined;
  if (monthName >= 0) {
    month = monthName + 1;
    year = numbers.find(n => n > 31) ?? numbers[1];
    day = numbers.find(n => n !== year);
  } else if (numbers.length >= 3) {
    const yearIndex = numbers.findIndex(n => n > 31);
    if (yearIndex === 0) [year, month, day] = numbers as [number, number, number];
    else {
      const [a, b, c] = numbers as [number, number, number];
      year = c < 100 ? 2000 + c : c;
      [day, month] = options.dayfirst ? [a, b] : [b, a];
      if (month > 12) [day, month] = [month, day];
    }
  }
  if (year === undefined || month === undefined || day === undefined) throw new Error(`String does not contain a date: ${text}`);
  return Temporal.PlainDateTime.from({ year, month, day, hour: time ? Number(time[1]) : 0, minute: time ? Number(time[2]) : 0, second: time?.[3] ? Number(time[3]) : 0 });
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const STRFTIME: Record<string, (d: any) => string> = {
  d: d => String(d.day).padStart(2, '0'),
  m: d => String(d.month).padStart(2, '0'),
  y: d => String(d.year % 100).padStart(2, '0'),
  Y: d => String(d.year).padStart(4, '0'),
  H: d => String(d.hour ?? 0).padStart(2, '0'),
  M: d => String(d.minute ?? 0).padStart(2, '0'),
  S: d => String(d.second ?? 0).padStart(2, '0'),
  f: d => String((d.millisecond ?? 0) * 1000 + (d.microsecond ?? 0)).padStart(6, '0'),
  j: d => String(d.dayOfYear).padStart(3, '0'),
  b: d => ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'][d.month - 1]!,
  B: d => ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'][d.month - 1]!,
  a: d => ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'][d.dayOfWeek - 1]!,
  A: d => ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'][d.dayOfWeek - 1]!,
  '%': () => '%',
};

/** date.strftime(format) of a Temporal date or date and time (the C locale). */
export function strftime(value: Temporal.PlainDate | Temporal.PlainDateTime | Temporal.PlainTime, format: string): string {
  return format.replace(/%(.)/g, (whole, code: string) => (STRFTIME[code] ? STRFTIME[code](value) : whole));
}
