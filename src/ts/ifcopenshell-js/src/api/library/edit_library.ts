// Transpiled from src/ifcopenshell-python/ifcopenshell/api/library/edit_library.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as temporal from "../../helpers/temporal.js";
import * as util_date from "../../util/date.js";

export function editLibrary(file: ifcopenshell.File, library: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  if (Object.hasOwn(attributes as object, "VersionDate")) {
    let dt = attributes["VersionDate"];
    if ((dt instanceof temporal.Temporal.PlainDateTime)) {
      if ((file.schema() !== "IFC2X3")) {
        dt = util_date.datetime2ifc(dt, "IfcDateTime");
      } else {
        const calendarDate = util_date.datetime2ifc(dt, "IfcCalendarDate");
        dt = file.create("IfcCalendarDate", { ...calendarDate });
      }
      attributes = ({ ...attributes });
      attributes["VersionDate"] = dt;
    }
  }
  for (const [name, value] of Object.entries<any>(attributes)) {
    (library[name] = value);
  }
}
