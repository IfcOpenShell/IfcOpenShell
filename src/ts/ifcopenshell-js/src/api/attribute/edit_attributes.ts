// Transpiled from src/ifcopenshell-python/ifcopenshell/api/attribute/edit_attributes.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_update_owner_history from "../../api/owner/update_owner_history.js";
import * as util_element from "../../util/element.js";

export function editAttributes(file: ifcopenshell.File, product: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  let elementType: any, objectType: any, predefinedType: any;
  function getattrSafe(element: ifcopenshell.EntityInstance, attr: string): any {
    return (attr in Object(element) ? element[attr] : undefined);
  }

  for (const [name, value] of Object.entries<any>(attributes)) {
    (product[name] = value);
  }
  if (((predefinedType = getattrSafe(product, "PredefinedType")) !== undefined)) {
    if (((elementType = getattrSafe(product, "ElementType")) !== undefined)) {
      if (((elementType == null) && (predefinedType === "USERDEFINED"))) {
        product.PredefinedType = "NOTDEFINED";
      } else if (((elementType != null) && (predefinedType !== "USERDEFINED"))) {
        product.PredefinedType = "USERDEFINED";
      }
    } else if (((objectType = getattrSafe(product, "ObjectType")) !== undefined)) {
      const relatingType = util_element.getType(product);
      if ((relatingType && !["NOTDEFINED", null].includes(relatingType.PredefinedType))) {
        product.ObjectType = null;
        product.PredefinedType = null;
      } else if (((objectType == null) && (predefinedType === "USERDEFINED"))) {
        product.PredefinedType = "NOTDEFINED";
      } else if (((objectType as string | null) && (predefinedType !== "USERDEFINED"))) {
        product.PredefinedType = "USERDEFINED";
      }
    }
  }
  if (("OwnerHistory" in Object(product))) {
    api_owner_update_owner_history.updateOwnerHistory(file, product);
  }
}
