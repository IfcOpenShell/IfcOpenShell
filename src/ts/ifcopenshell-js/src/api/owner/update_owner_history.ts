// Transpiled from src/ifcopenshell-python/ifcopenshell/api/owner/update_owner_history.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_create_owner_history from "../../api/owner/create_owner_history.js";
import * as api_owner_settings from "../../api/owner/settings.js";
import * as util_element from "../../util/element.js";

export function updateOwnerHistory(file: ifcopenshell.File, element: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null {
  if (!(element.isA("IfcRoot"))) {
    return null;
  }
  const user = api_owner_settings.getUser(file);
  if (!(user)) {
    return null;
  }
  const application = api_owner_settings.getApplication(file);
  if (!(application)) {
    return null;
  }
  let ownerHistory = (element.get(1) as any);
  if (!(ownerHistory)) {
    ownerHistory = api_owner_create_owner_history.createOwnerHistory(file);
    element.set(1, ownerHistory);
    return ownerHistory;
  }
  if ((file.getTotalInverses(ownerHistory) > 1)) {
    ownerHistory = util_element.copy(file, ownerHistory);
    element.set(1, ownerHistory);
  }
  ownerHistory.set(3, "MODIFIED");
  ownerHistory.set(4, Math.trunc(Number((Date.now() / 1000))));
  ownerHistory.set(5, user);
  ownerHistory.set(6, application);
  return ownerHistory;
}
