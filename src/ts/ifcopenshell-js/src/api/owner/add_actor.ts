// Transpiled from src/ifcopenshell-python/ifcopenshell/api/owner/add_actor.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_root_create_entity from "../../api/root/create_entity.js";

export type ACTOR_TYPE = "IfcActor" | "IfcOccupant";

export function addActor(file: ifcopenshell.File, actor: ifcopenshell.EntityInstance, options: { ifcClass?: string; } = {}): ifcopenshell.EntityInstance {
  let { ifcClass = "IfcActor", } = options;
  ifcClass = (ifcClass || "IfcActor");
  const actor_ = api_root_create_entity.createEntity(file, { ifcClass });
  actor_.TheActor = actor;
  return actor_;
}
