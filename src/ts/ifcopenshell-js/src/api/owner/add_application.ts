// Transpiled from src/ifcopenshell-python/ifcopenshell/api/owner/add_application.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_add_actor from "../../api/owner/add_actor.js";
import * as api_pset_add_pset from "../../api/pset/add_pset.js";
import * as api_pset_edit_pset from "../../api/pset/edit_pset.js";

export function addApplication(file: ifcopenshell.File, options: { applicationDeveloper?: ifcopenshell.EntityInstance | null; version?: string; applicationFullName?: string; applicationIdentifier?: string; } = {}): ifcopenshell.EntityInstance {
  let { applicationDeveloper = null, version = null, applicationFullName = "IfcOpenShell", applicationIdentifier = "IfcOpenShell", } = options;
  const usecase = new Usecase();
  usecase.file = file;
  return usecase.execute(applicationDeveloper, (version || "0.9.1"), applicationFullName, applicationIdentifier);
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  execute(applicationDeveloper: ifcopenshell.EntityInstance | null, version: string, applicationFullName: string, applicationIdentifier: string): ifcopenshell.EntityInstance {
    if (!(applicationDeveloper)) {
      applicationDeveloper = this.createApplicationOrganisation();
    }
    return this.file.create("IfcApplication", { ApplicationDeveloper: applicationDeveloper, Version: version, ApplicationFullName: applicationFullName, ApplicationIdentifier: applicationIdentifier });
  }

  createApplicationOrganisation(): ifcopenshell.EntityInstance {
    const result = this.file.create("IfcOrganization", { ...({ "Name": "IfcOpenShell", "Description": "IfcOpenShell is an open source software library that helps users and software developers to work with IFC data.", "Roles": [this.file.create("IfcActorRole", { ...({ "Role": "USERDEFINED", "UserDefinedRole": "CONTRIBUTOR" }) })] }) });
    result.set(0, "IfcOpenShell");
    if ((this.file.schema() === "IFC4X3")) {
      const actor = api_owner_add_actor.addActor(this.file, result);
      const pset = api_pset_add_pset.addPset(this.file, actor, "PEnum_AddressType");
      api_pset_edit_pset.editPset(this.file, pset, { properties: ({ "Purpose": "OTHER", "UserDefinedPurpose": "WEBPAGE", "WWWHomePageURL": "https://ifcopenshell.org" }) });
    } else {
      result.set(4, [this.file.create("IfcTelecomAddress", { Purpose: "USERDEFINED", UserDefinedPurpose: "WEBPAGE", WWWHomePageURL: "https://ifcopenshell.org" })]);
    }
    return result;
  }

}
