// Transpiled from src/ifcopenshell-python/ifcopenshell/api/cost/add_cost_schedule.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_root_create_entity from "../../api/root/create_entity.js";
import * as api_sequence_add_date_time from "../../api/sequence/add_date_time.js";
import * as temporal from "../../helpers/temporal.js";

export function addCostSchedule(file: ifcopenshell.File, options: { name?: string; predefinedType?: string; } = {}): ifcopenshell.EntityInstance {
  let { name = null, predefinedType = "NOTDEFINED", } = options;
  const costSchedule = api_root_create_entity.createEntity(file, { ifcClass: "IfcCostSchedule", predefinedType, name });
  costSchedule.UpdateDate = api_sequence_add_date_time.addDateTime(file, temporal.Temporal.Now.plainDateTimeISO());
  return costSchedule;
}
