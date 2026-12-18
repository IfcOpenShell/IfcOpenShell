// Transpiled from src/ifcopenshell-python/ifcopenshell/api/material/edit_profile_usage.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as geom from "../../geom/index.js";
import * as util_representation from "../../util/representation.js";
import * as util_shape from "../../util/shape.js";

export function editProfileUsage(file: ifcopenshell.File, usage: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  const usecase = new Usecase();
  usecase.file = file;
  { usecase.execute(usage, attributes); return; }
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  execute(usage: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
    this.usage = usage;
    this.attributes = attributes;
    this.cardinal_point = (attributes["CardinalPoint"] ?? null);
    if ((this.cardinal_point && (this.cardinal_point !== usage.CardinalPoint))) {
      this.updateCardinalPoint();
    }
    for (const [name, value] of Object.entries<any>(attributes)) {
      (usage[name] = value);
    }
  }

  updateCardinalPoint(): any {
    let element: any, rel: any;
    const materialSet = this.usage.ForProfileSet;
    this.profile = materialSet.CompositeProfile;
    if (((t: any) => !(t) ? t : materialSet.MaterialProfiles)(!(this.profile))?.length > 0) {
      this.profile = materialSet.MaterialProfiles[0].Profile;
    }
    if (!(this.profile)) {
      return null;
    }
    this.position = this.calculatePosition();
    if ((this.file.schema() === "IFC2X3")) {
      for (rel of this.file.getInverse(this.usage)) {
        if (!(rel.isA("IfcRelAssociatesMaterial"))) {
          continue;
        }
        for (element of rel.RelatedObjects) {
          this.updateRepresentation(element);
        }
      }
    } else {
      for (rel of this.usage.AssociatedTo) {
        for (element of rel.RelatedObjects) {
          this.updateRepresentation(element);
        }
      }
    }
    return null;
  }

  calculatePosition(): any {
    this.dummy = new ifcopenshell.File(this.file.schema());
    const dummyProfile = this.dummy.add(this.profile);
    for (const [i, attribute] of Array.from<any>(dummyProfile.entries().map(([, v]) => v)).entries()) {
      const name = dummyProfile.attributeName(i);
      if ((name.includes("Radius") && (name !== "RoundingRadius"))) {
        dummyProfile.set(i, null);
      }
    }
    const dummySolid = this.dummy.create("IfcExtrudedAreaSolid", { ...({ "SweptArea": dummyProfile, "ExtrudedDirection": this.dummy.create("IfcDirection", [[0.0, 0.0, 1.0]]), "Depth": 1 }) });
    this.settings_2d = new geom.Settings();
    this.settings_2d.set("dimensionality", geom.Dimensionality.CURVES_SURFACES_AND_SOLIDS);
    const shape = geom.createShape(this.settings_2d, dummySolid);
    if ((this.cardinal_point === 1)) {
      return this.getBottomLeft(shape);
    } else if ((this.cardinal_point === 2)) {
      return this.getBottomCentre(shape);
    } else if ((this.cardinal_point === 3)) {
      return this.getBottomRight(shape);
    } else if ((this.cardinal_point === 4)) {
      return this.getMidDepthLeft(shape);
    } else if ((this.cardinal_point === 5)) {
      return this.getMidDepthCentre(shape);
    } else if ((this.cardinal_point === 6)) {
      return this.getMidDepthRight(shape);
    } else if ((this.cardinal_point === 7)) {
      return this.getTopLeft(shape);
    } else if ((this.cardinal_point === 8)) {
      return this.getTopCentre(shape);
    } else if ((this.cardinal_point === 9)) {
      return this.getTopRight(shape);
    }
    return null;
  }

  getBottomLeft(shape: any): ifcopenshell.EntityInstance {
    const width = util_shape.getX(shape);
    const height = util_shape.getY(shape);
    return this.file.create("IfcAxis2Placement3D", [this.file.create("IfcCartesianPoint", [[((-width) / 2), (height / 2), 0.0]])]);
  }

  getBottomCentre(shape: any): ifcopenshell.EntityInstance {
    const height = util_shape.getY(shape);
    return this.file.create("IfcAxis2Placement3D", [this.file.create("IfcCartesianPoint", [[0.0, (height / 2), 0.0]])]);
  }

  getBottomRight(shape: any): ifcopenshell.EntityInstance {
    const width = util_shape.getX(shape);
    const height = util_shape.getY(shape);
    return this.file.create("IfcAxis2Placement3D", [this.file.create("IfcCartesianPoint", [[(width / 2), (height / 2), 0.0]])]);
  }

  getMidDepthLeft(shape: any): ifcopenshell.EntityInstance {
    const width = util_shape.getX(shape);
    return this.file.create("IfcAxis2Placement3D", [this.file.create("IfcCartesianPoint", [[((-width) / 2), 0.0, 0.0]])]);
  }

  getMidDepthCentre(shape: any): ifcopenshell.EntityInstance {
    return this.file.create("IfcAxis2Placement3D", [this.file.create("IfcCartesianPoint", [[0.0, 0.0, 0.0]])]);
  }

  getMidDepthRight(shape: any): ifcopenshell.EntityInstance {
    const width = util_shape.getX(shape);
    return this.file.create("IfcAxis2Placement3D", [this.file.create("IfcCartesianPoint", [[(width / 2), 0.0, 0.0]])]);
  }

  getTopLeft(shape: any): ifcopenshell.EntityInstance {
    const width = util_shape.getX(shape);
    const height = util_shape.getY(shape);
    return this.file.create("IfcAxis2Placement3D", [this.file.create("IfcCartesianPoint", [[((-width) / 2), ((-height) / 2), 0.0]])]);
  }

  getTopCentre(shape: any): ifcopenshell.EntityInstance {
    const height = util_shape.getY(shape);
    return this.file.create("IfcAxis2Placement3D", [this.file.create("IfcCartesianPoint", [[0.0, ((-height) / 2), 0.0]])]);
  }

  getTopRight(shape: any): ifcopenshell.EntityInstance {
    const width = util_shape.getX(shape);
    const height = util_shape.getY(shape);
    return this.file.create("IfcAxis2Placement3D", [this.file.create("IfcCartesianPoint", [[(width / 2), ((-height) / 2), 0.0]])]);
  }

  updateRepresentation(element: ifcopenshell.EntityInstance): void {
    const representation = util_representation.getRepresentation(element, "Model", { subcontext: "Body", targetView: "MODEL_VIEW" });
    if (!(representation)) {
      return null;
    }
    for (const subelement of this.file.traverse(representation, -1)) {
      if ((subelement.isA("IfcSweptAreaSolid") && (subelement.SweptArea === this.profile))) {
        this.updateSweptAreaSolid(subelement);
      }
    }
  }

  updateSweptAreaSolid(element: ifcopenshell.EntityInstance): void {
    element.Position = this.position;
  }

}
