// Transpiled from src/ifcopenshell-python/ifcopenshell/util/date.py by src/transpiler.

import * as ifcopenshell from "../index.js";

import * as temporal from "../helpers/temporal.js";

export function timedelta2duration(timedelta: number): any {
  const seconds = Math.floor((((timedelta) % 86400000000) + 86400000000) % 86400000000 / 1000000);
  return Math.round((Math.floor(timedelta / 86400000000)) * 86400000000 + (Math.floor(seconds / 3600)) * 3600000000 + (Math.floor((seconds % 3600) / 60)) * 60000000 + ((seconds % 60)) * 1000000 + 0);
}

export function ifc2datetime(element: any): any {
  if ((typeof element === "string")) {
    if (element.slice(0, 2).includes("P")) {
      const duration = parseDuration(element);
      if ((typeof duration === "number")) {
        return timedelta2duration(duration);
      }
      return duration;
    } else if (((element.length > 3) && (element[2] === ":"))) {
      return temporal.Temporal.PlainTime.from(element);
    } else if (element.includes(":")) {
      return temporal.Temporal.PlainDateTime.from(element);
    } else {
      return temporal.Temporal.PlainDate.from(element);
    }
  } else if (((typeof element === "number" && Number.isInteger(element)))) {
    return temporal.Temporal.Instant.fromEpochMilliseconds(Math.round((element) * 1000)).toZonedDateTimeISO(temporal.Temporal.Now.timeZoneId()).toPlainDateTime();
  } else if ((element instanceof ifcopenshell.EntityInstance)) {
    if (element.isA("IfcDateAndTime")) {
      return new temporal.Temporal.PlainDateTime(element.DateComponent.YearComponent, element.DateComponent.MonthComponent, element.DateComponent.DayComponent, element.TimeComponent.HourComponent, element.TimeComponent.MinuteComponent, Math.trunc(Number(element.TimeComponent.SecondComponent)));
    } else if (element.isA("IfcCalendarDate")) {
      return new temporal.Temporal.PlainDate(element.YearComponent, element.MonthComponent, element.DayComponent);
    }
  }
  return null;
}

export function readableIfcDuration(duration: string): string {
  let designator: any, periodDuration: any, result: any, timeDuration: any, value: any;
  if (duration.includes("T")) {
    [periodDuration, timeDuration] = duration.split("T");
    periodDuration = periodDuration.slice(1);
  } else {
    periodDuration = duration.slice(1);
    timeDuration = "";
  }
  result = [];
  for (designator of ["Y", "M", "W", "D"]) {
    if (periodDuration.includes(designator)) {
      [value, periodDuration] = periodDuration.split(designator);
      if (Number(value)) {
        result.push(`${value}${designator}`);
      }
    }
  }
  if (timeDuration) {
    for (designator of ["H", "M", "S"]) {
      if (timeDuration.includes(designator)) {
        [value, timeDuration] = timeDuration.split(designator);
        if (Number(value)) {
          result.push(`${value}${designator.toLowerCase()}`);
        }
      }
    }
  }
  return result.join(" ");
}

export function datetime2ifc(dt: any, ifcType: string): any {
  if ((typeof dt === "string")) {
    if ((ifcType === "IfcDuration")) {
      return dt;
    }
    try {
      dt = temporal.Temporal.PlainDateTime.from(dt);
    } catch (error) {
      dt = temporal.Temporal.PlainTime.from(dt);
    }
  } else if ((dt == null)) {
    return null;
  }
  if ((ifcType === "IfcDuration")) {
    return ((us: number): string => (us === 0 ? "P0D" : temporal.Temporal.Duration.from({ microseconds: us }).round({ largestUnit: "day" }).toString()))(Math.round(dt));
  } else if ((ifcType === "IfcTimeStamp")) {
    return Math.trunc(Number(dt.timestamp()));
  } else if ((ifcType === "IfcDateTime")) {
    if ((dt instanceof temporal.Temporal.PlainDateTime)) {
      return dt.toString({ fractionalSecondDigits: dt.millisecond || dt.microsecond ? 6 : 0 });
    } else if (((dt instanceof temporal.Temporal.PlainDate || dt instanceof temporal.Temporal.PlainDateTime))) {
      return temporal.Temporal.PlainDate.from(dt).toPlainDateTime(new temporal.Temporal.PlainTime()).toString({ fractionalSecondDigits: temporal.Temporal.PlainDate.from(dt).toPlainDateTime(new temporal.Temporal.PlainTime()).millisecond || temporal.Temporal.PlainDate.from(dt).toPlainDateTime(new temporal.Temporal.PlainTime()).microsecond ? 6 : 0 });
    }
  } else if ((ifcType === "IfcDate")) {
    if ((dt instanceof temporal.Temporal.PlainDateTime)) {
      return dt.toPlainDate().toString();
    } else if (((dt instanceof temporal.Temporal.PlainDate || dt instanceof temporal.Temporal.PlainDateTime))) {
      return dt.toString();
    }
  } else if ((ifcType === "IfcTime")) {
    if ((dt instanceof temporal.Temporal.PlainDateTime)) {
      return dt.toPlainTime().toString({ fractionalSecondDigits: dt.toPlainTime().millisecond || dt.toPlainTime().microsecond ? 6 : 0 });
    } else if ((dt instanceof temporal.Temporal.PlainTime)) {
      return dt.toString({ fractionalSecondDigits: dt.millisecond || dt.microsecond ? 6 : 0 });
    }
  } else if ((ifcType === "IfcCalendarDate")) {
    return ({ "DayComponent": dt.day, "MonthComponent": dt.month, "YearComponent": dt.year });
  } else if ((ifcType === "IfcLocalTime")) {
    return ({ "HourComponent": dt.hour, "MinuteComponent": dt.minute, "SecondComponent": dt.second });
  }
  throw new Error(`Unsupported ifc_type for conversion from datetime.datetime = ${ifcType}, value = ${dt}`);
}

export function stringToDate(string: string): any {
  if (!(string)) {
    return null;
  }
  try {
    return temporal.Temporal.PlainDateTime.from(string);
  } catch (error) {
    try {
      return ((text: string): never => { throw new RangeError(`Not an ISO 8601 date: ${text}`); })(string);
    } catch (error) {
      return null;
    }
  }
  return null;
}

export function stringToDuration(durationString: string): string {
  let days = 0;
  let hours = 0;
  let minutes = 0;
  let seconds = 0;
  let match = [...durationString.matchAll(/(\d+\.?\d*)d/g)].map((m: RegExpExecArray) => m[1] ?? "");
  if (match.length > 0) {
    days = Number(match[0]);
  }
  match = [...durationString.matchAll(/(\d+\.?\d*)h/g)].map((m: RegExpExecArray) => m[1] ?? "");
  if (match.length > 0) {
    hours = Number(match[0]);
  }
  match = [...durationString.matchAll(/(\d+\.?\d*)m/g)].map((m: RegExpExecArray) => m[1] ?? "");
  if (match.length > 0) {
    minutes = Number(match[0]);
  }
  match = [...durationString.matchAll(/(\d+\.?\d*)s/g)].map((m: RegExpExecArray) => m[1] ?? "");
  if (match.length > 0) {
    seconds = Number(match[0]);
  }
  return ((us: number): string => (us === 0 ? "P0D" : temporal.Temporal.Duration.from({ microseconds: us }).round({ largestUnit: "day" }).toString()))(Math.round(Math.round((days) * 86400000000 + (hours) * 3600000000 + (minutes) * 60000000 + (seconds) * 1000000 + 0)));
}

export function parseDuration(value: string): number | null {
  if (!(value)) {
    return null;
  }
  if ((typeof value === "string")) {
    if (value.includes("P")) {
      try {
        return ((d: temporal.Temporal.Duration) => d.total({ unit: "microsecond", relativeTo: d.years || d.months ? undefined : "2000-01-01" }))(temporal.Temporal.Duration.from(value.replace(/(\d+(?:[.,]\d+)?)D$/, (_m: string, days: string) => `T${Math.round(Number(days.replace(",", ".")) * 86400e6) / 1e6}S`)));
      } catch (error) {
        console.log("Error parsing ISO string duration");
      }
      return null;
    } else {
      try {
        let finalString = "P";
        const valueUpper = value.toUpperCase();
        for (const char of valueUpper) {
          if (/^[0-9]+$/u.test(char)) {
            finalString += char;
          } else if ((char === "D")) {
            finalString += "D";
            if ((valueUpper.includes("H") || valueUpper.includes("S") || valueUpper.includes("MIN"))) {
              finalString += "T";
            }
          } else if ((char === "W")) {
            finalString += "W";
          } else if ((char === "M")) {
            finalString += "M";
          } else if ((char === "Y")) {
            finalString += "Y";
          } else if ((char === "H")) {
            finalString = (!finalString.includes("T") ? ((finalString.slice(0, 1) + "T") + finalString.slice(1)) : finalString);
            finalString += "H";
          } else if ((char === "M")) {
            if ((valueUpper.includes("MIN") && !finalString.includes("T"))) {
              finalString = ((finalString.slice(0, 1) + "T") + finalString.slice(1));
            }
            finalString += "M";
          } else if ((char === "S")) {
            finalString = (!finalString.includes("T") ? ((finalString.slice(0, 1) + "T") + finalString.slice(1)) : finalString);
            finalString += "S";
          }
        }
        return ((d: temporal.Temporal.Duration) => d.total({ unit: "microsecond", relativeTo: d.years || d.months ? undefined : "2000-01-01" }))(temporal.Temporal.Duration.from(finalString.replace(/(\d+(?:[.,]\d+)?)D$/, (_m: string, days: string) => `T${Math.round(Number(days.replace(",", ".")) * 86400e6) / 1e6}S`)));
      } catch (error) {
        console.log("error fuzzy parsing duration");
        return null;
      }
    }
  }
  return null;
}

export function canonicaliseTime(time: temporal.Temporal.PlainDateTime | null): string {
  if (!(time)) {
    return "-";
  }
  return ((d: any) => `${String(d.day).padStart(2, "0")}/${String(d.month).padStart(2, "0")}/${String(d.year % 100).padStart(2, "0")}`)(time);
}
