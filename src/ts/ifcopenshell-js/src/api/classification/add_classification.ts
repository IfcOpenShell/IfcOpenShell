// Transpiled from src/ifcopenshell-python/ifcopenshell/api/classification/add_classification.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as util_date from "../../util/date.js";
import * as util_schema from "../../util/schema.js";

export function addClassification(file: ifcopenshell.File, classification: string | ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  const usecase = new Usecase();
  usecase.file = file;
  return usecase.execute(classification);
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  execute(classification: any): ifcopenshell.EntityInstance {
    this.classification = classification;
    if ((typeof this.classification === "string")) {
      classification = this.file.create("IfcClassification", { Name: this.classification });
      this.relateToProject(classification);
      return classification;
    }
    return this.addFromLibrary();
  }

  addFromLibrary(): ifcopenshell.EntityInstance {
    let editionDate: any;
    editionDate = null;
    if (this.classification.EditionDate) {
      editionDate = util_date.ifc2datetime(this.classification.EditionDate);
      this.classification.EditionDate = null;
    }
    const migrator = new util_schema.Migrator();
    const result = migrator.migrate(this.classification, this.file);
    if (((this.file.schema() === "IFC2X3") && editionDate)) {
      result.EditionDate = this.file.create("IfcCalendarDate", { ...util_date.datetime2ifc(editionDate, "IfcCalendarDate") });
    } else if (editionDate) {
      result.EditionDate = util_date.datetime2ifc(editionDate, "IfcDate");
    } else {
      result.EditionDate = null;
    }
    this.relateToProject(result);
    return result;
  }

  relateToProject(classification: any): void {
    this.file.create("IfcRelAssociatesClassification", { GlobalId: ifcopenshell.guid.new(), RelatedObjects: [this.file.byType("IfcProject")[0]], RelatingClassification: classification });
  }

}
