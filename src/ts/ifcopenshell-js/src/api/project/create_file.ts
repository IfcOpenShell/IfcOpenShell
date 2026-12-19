// Transpiled from src/ifcopenshell-python/ifcopenshell/api/project/create_file.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as temporal from "../../helpers/temporal.js";

export function createFile(options: { version?: string; } = {}): ifcopenshell.File {
  let { version = "IFC4", } = options;
  const file = new ifcopenshell.File(version);
  file.header()!.fileName().setname("/dev/null");
  file.header()!.fileName().settimeStamp(temporal.Temporal.Now.plainDateTimeISO().toZonedDateTime(temporal.Temporal.Now.timeZoneId()).with({ millisecond: Math.floor(0 / 1000), microsecond: 0 % 1000, nanosecond: 0, }).toString({ fractionalSecondDigits: temporal.Temporal.Now.plainDateTimeISO().toZonedDateTime(temporal.Temporal.Now.timeZoneId()).with({ millisecond: Math.floor(0 / 1000), microsecond: 0 % 1000, nanosecond: 0, }).millisecond || temporal.Temporal.Now.plainDateTimeISO().toZonedDateTime(temporal.Temporal.Now.timeZoneId()).with({ millisecond: Math.floor(0 / 1000), microsecond: 0 % 1000, nanosecond: 0, }).microsecond ? 6 : 0 }));
  file.header()!.fileName().setpreprocessorVersion(`IfcOpenShell ${"0.9.1"}`);
  file.header()!.fileName().setoriginatingSystem(`IfcOpenShell ${"0.9.1"}`);
  file.header()!.fileName().setauthorization("Nobody");
  file.header()!.fileDescription().setdescription(["ViewDefinition[DesignTransferView]"]);
  return file;
}
