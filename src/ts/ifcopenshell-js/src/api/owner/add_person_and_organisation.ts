// Transpiled from src/ifcopenshell-python/ifcopenshell/api/owner/add_person_and_organisation.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function addPersonAndOrganisation(file: ifcopenshell.File, person: ifcopenshell.EntityInstance, organisation: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  return file.create("IfcPersonAndOrganization", [person, organisation]);
}
