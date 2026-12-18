// Transpiled from src/ifcopenshell-python/ifcopenshell/api/root/create_entity.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_create_owner_history from "../../api/owner/create_owner_history.js";

export function createEntity(file: ifcopenshell.File, options: { ifcClass?: string; predefinedType?: string; name?: string; } = {}): ifcopenshell.EntityInstance {
  let { ifcClass = "IfcBuildingElementProxy", predefinedType = null, name = null, } = options;
  const usecase = new Usecase();
  usecase.file = file;
  return usecase.execute(ifcClass, { predefinedType, name });
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  execute(ifcClass: string, options: { predefinedType?: string; name?: string; } = {}): ifcopenshell.EntityInstance {
    let { predefinedType = null, name = null, } = options;
    const element = this.file.create(ifcClass, { ...({ "GlobalId": ifcopenshell.guid.new(), "OwnerHistory": api_owner_create_owner_history.createOwnerHistory(this.file) }) });
    element.Name = (name || null);
    if (predefinedType) {
      if (("PredefinedType" in Object(element))) {
        try {
          element.PredefinedType = predefinedType;
        } catch (error) {
          element.PredefinedType = "USERDEFINED";
          if (("ObjectType" in Object(element))) {
            element.ObjectType = predefinedType;
          } else if (("ElementType" in Object(element))) {
            element.ElementType = predefinedType;
          } else if (("ProcessType" in Object(element))) {
            element.ProcessType = predefinedType;
          }
        }
      } else if (("ObjectType" in Object(element))) {
        element.ObjectType = predefinedType;
      }
    }
    if ((this.file.schema() === "IFC2X3")) {
      this.handle2x3Defaults(element);
    } else {
      this.handle4Defaults(element);
    }
    return element;
  }

  handle2x3Defaults(element: ifcopenshell.EntityInstance): void {
    if (element.isA("IfcElementType")) {
      if ((("PredefinedType" in Object(element)) && !(element.PredefinedType))) {
        element.PredefinedType = "NOTDEFINED";
      }
    }
    if (element.isA("IfcSpatialStructureElement")) {
      element.CompositionType = "ELEMENT";
    } else if (element.isA("IfcRoof")) {
      element.ShapeType = "NOTDEFINED";
    } else if (element.isA("IfcFurnitureType")) {
      element.AssemblyPlace = "NOTDEFINED";
    } else if ((element.isA("IfcDoorStyle") || element.isA("IfcWindowStyle"))) {
      element.OperationType = "NOTDEFINED";
      element.ConstructionType = "NOTDEFINED";
      element.ParameterTakesPrecedence = false;
      element.Sizeable = false;
    }
  }

  handle4Defaults(element: ifcopenshell.EntityInstance): void {
    if (element.isA("IfcElementType")) {
      if ((("PredefinedType" in Object(element)) && !(element.PredefinedType))) {
        element.PredefinedType = "NOTDEFINED";
      }
    }
    if (((element.file().schema() === "IFC4") && (element.isA("IfcDoorStyle") || element.isA("IfcWindowStyle")))) {
      element.OperationType = "NOTDEFINED";
      element.ConstructionType = "NOTDEFINED";
      element.ParameterTakesPrecedence = false;
      element.Sizeable = false;
    } else if (element.isA("IfcDoorType")) {
      element.OperationType = "NOTDEFINED";
    } else if (element.isA("IfcWindowType")) {
      element.PartitioningType = "NOTDEFINED";
    } else if (element.isA("IfcFurnitureType")) {
      element.AssemblyPlace = "NOTDEFINED";
    }
  }

}
