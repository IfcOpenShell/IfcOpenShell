// Transpiled from src/ifcopenshell-python/ifcopenshell/api/material/assign_profile.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_representation from "../../util/representation.js";

export function assignProfile(file: ifcopenshell.File, materialProfile: ifcopenshell.EntityInstance, profile: ifcopenshell.EntityInstance): void {
  const usecase = new Usecase();
  usecase.file = file;
  { usecase.execute(materialProfile, profile); return; }
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  execute(materialProfile: ifcopenshell.EntityInstance, profile: ifcopenshell.EntityInstance): void {
    let element: any, rel: any;
    const oldProfile = materialProfile.Profile;
    materialProfile.Profile = profile;
    for (const profileSet of materialProfile.ToMaterialProfileSet) {
      for (const inverse of this.file.getInverse(profileSet)) {
        if (!(inverse.isA("IfcMaterialProfileSetUsage"))) {
          continue;
        }
        if ((this.file.schema() === "IFC2X3")) {
          for (rel of this.file.getInverse(inverse)) {
            if (!(rel.isA("IfcRelAssociatesMaterial"))) {
              continue;
            }
            for (element of rel.RelatedObjects) {
              this.changeProfile(element, profile);
            }
          }
        } else {
          for (rel of inverse.AssociatedTo) {
            for (element of rel.RelatedObjects) {
              this.changeProfile(element, profile);
            }
          }
        }
      }
    }
    if ((oldProfile && (this.file.getTotalInverses(oldProfile) === 0))) {
      this.file.remove(oldProfile);
    }
  }

  changeProfile(element: ifcopenshell.EntityInstance, profile: ifcopenshell.EntityInstance): void {
    const representation = util_representation.getRepresentation(element, "Model", { subcontext: "Body", targetView: "MODEL_VIEW" });
    if (!(representation)) {
      return null;
    }
    for (const subelement of this.file.traverse(representation, -1)) {
      if (subelement.isA("IfcSweptAreaSolid")) {
        subelement.SweptArea = profile;
      }
    }
  }

}
