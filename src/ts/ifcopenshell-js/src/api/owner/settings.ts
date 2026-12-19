// Transpiled from src/ifcopenshell-python/ifcopenshell/api/owner/settings.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

/** Replace these functions as Python code assigns to ifcopenshell.api.owner.settings. */
export const overrides: { [name: string]: ((...args: any[]) => any) | undefined } = {};

export function getApplication(ifc: ifcopenshell.File): ifcopenshell.EntityInstance | null {
  if (overrides.getApplication && overrides.getApplication !== getApplication) return overrides.getApplication(ifc);
  const app = ((r: IteratorResult<any>) => (r.done ? null : r.value))(ifc.byType("IfcApplication")[Symbol.iterator]().next());
  if ((!(app) && (ifc.schema() === "IFC2X3"))) {
    throw new Error("Please create an application to continue. See the owner.create_owner_history docs for more info.https://docs.ifcopenshell.org/autoapi/ifcopenshell/api/owner/create_owner_history/index.html");
  }
  return app;
}

export function getUser(ifc: ifcopenshell.File): ifcopenshell.EntityInstance | null {
  if (overrides.getUser && overrides.getUser !== getUser) return overrides.getUser(ifc);
  const pao = ((r: IteratorResult<any>) => (r.done ? null : r.value))(ifc.byType("IfcPersonAndOrganization")[Symbol.iterator]().next());
  if ((!(pao) && (ifc.schema() === "IFC2X3"))) {
    throw new Error("Please create a user to continue. See the owner.create_owner_history docs for more info.https://docs.ifcopenshell.org/autoapi/ifcopenshell/api/owner/create_owner_history/index.html");
  }
  return pao;
}

export let getApplicationFactory: any = (overrides.getApplication ?? getApplication);

export let getApplicationBackup: any = (overrides.getApplication ?? getApplication);

export let getUserFactory: any = (overrides.getUser ?? getUser);

export let getUserBackup: any = (overrides.getUser ?? getUser);

export function factoryReset(): any {
  if (overrides.factoryReset && overrides.factoryReset !== factoryReset) return overrides.factoryReset();
  getApplicationBackup = (overrides.getApplication ?? getApplication);
  overrides.getApplication = getApplicationFactory;
  getUserBackup = (overrides.getUser ?? getUser);
  overrides.getUser = getUserFactory;
  return null;
}

export function restore(): any {
  if (overrides.restore && overrides.restore !== restore) return overrides.restore();
  overrides.getApplication = getApplicationBackup;
  overrides.getUser = getUserBackup;
  return null;
}
