// Transpiled from src/ifcopenshell-python/ifcopenshell/api/style/edit_surface_style.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function editSurfaceStyle(file: ifcopenshell.File, style: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
  const usecase = new Usecase();
  usecase.file = file;
  { usecase.execute(style, attributes); return; }
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  execute(style: ifcopenshell.EntityInstance, attributes: { [key: string]: any }): void {
    let attributeTypes: any;
    this.style = style;
    attributeTypes = ({  });
    for (const attribute of style.declaration().asEntity().allAttributes()) {
      let attributeType: any = attribute.typeOfAttribute();
      if ((attributeType.asAggregationType() == null)) {
        attributeType = attributeType.asNamedType().declaredType().name();
      } else {
        attributeType = attributeType.asAggregationType().typeOfElement();
      }
      attributeTypes[attribute.name()] = attributeType;
    }
    for (const [key, value] of Object.entries<any>(attributes)) {
      const attributeClass = (attributeTypes[key] ?? null);
      if ((attributeClass === "IfcColourRgb")) {
        this.editColourRgb(key, value);
      } else if ((key === "SpecularHighlight")) {
        this.editSpecularHighlight(value);
      } else if ((attributeClass === "IfcColourOrFactor")) {
        this.editColourOrFactor(key, value);
      } else {
        (style[key] = value);
      }
    }
  }

  editColourRgb(name: string, value: any): any {
    let attribute: any;
    if (((attribute = this.style[name]) == null)) {
      attribute = this.file.create("IfcColourRgb");
      (this.style[name] = attribute);
    }
    attribute.Name = ((d: any, k: any) => (k in Object(d) ? d[k] : null))(value, "Name");
    attribute.Red = value["Red"];
    attribute.Green = value["Green"];
    attribute.Blue = value["Blue"];
    return null;
  }

  editColourOrFactor(name: string, value: any): any {
    let attribute: any, existingValue: any;
    if (((value !== null && Object.getPrototypeOf(value) === Object.prototype))) {
      attribute = this.style[name];
      if ((!(attribute) || !(attribute.isA("IfcColourRgb")))) {
        const colour = this.file.create("IfcColourRgb", [null, 0, 0, 0]);
        (this.style[name] = colour);
        attribute = this.style[name];
      }
      attribute.set(1, value["Red"]);
      attribute.set(2, value["Green"]);
      attribute.set(3, value["Blue"]);
    } else {
      existingValue = this.style[name];
      if ((existingValue && existingValue.id())) {
        this.file.remove(existingValue);
      }
      if ((value != null)) {
        value = this.file.create("IfcNormalisedRatioMeasure", [value]);
      }
      (this.style[name] = value);
    }
    return null;
  }

  editSpecularHighlight(value: any): void {
    if ((value == null)) {
      this.style.SpecularHighlight = null;
    } else if (((d: any, k: any) => (k in Object(d) ? d[k] : null))(value, "IfcSpecularExponent")) {
      this.style.SpecularHighlight = this.file.create("IfcSpecularExponent", [value["IfcSpecularExponent"]]);
    } else if (((d: any, k: any) => (k in Object(d) ? d[k] : null))(value, "IfcSpecularRoughness")) {
      this.style.SpecularHighlight = this.file.create("IfcSpecularRoughness", [value["IfcSpecularRoughness"]]);
    }
  }

}
