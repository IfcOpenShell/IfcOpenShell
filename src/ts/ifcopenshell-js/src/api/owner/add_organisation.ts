// Transpiled from src/ifcopenshell-python/ifcopenshell/api/owner/add_organisation.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function addOrganisation(file: ifcopenshell.File, options: { identification?: string; name?: string; } = {}): ifcopenshell.EntityInstance {
  let { identification = "APTR", name = "Aperture Science", } = options;
  const data: any = ({ "Name": name });
  if ((file.schema() === "IFC2X3")) {
    data["Id"] = identification;
  } else {
    data["Identification"] = identification;
  }
  return file.create("IfcOrganization", { ...data });
}
