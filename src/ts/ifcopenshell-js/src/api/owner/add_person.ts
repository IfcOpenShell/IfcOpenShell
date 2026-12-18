// Transpiled from src/ifcopenshell-python/ifcopenshell/api/owner/add_person.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function addPerson(file: ifcopenshell.File, options: { identification?: string; familyName?: string; givenName?: string; } = {}): ifcopenshell.EntityInstance {
  let { identification = "HSeldon", familyName = "Seldon", givenName = "Hari", } = options;
  const data: any = ({ "FamilyName": familyName, "GivenName": givenName });
  if ((file.schema() === "IFC2X3")) {
    data["Id"] = identification;
  } else {
    data["Identification"] = identification;
  }
  return file.create("IfcPerson", { ...data });
}
