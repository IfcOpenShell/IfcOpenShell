// Transpiled from src/ifcopenshell-python/ifcopenshell/api/geometry/edit_object_placement.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_update_owner_history from "../../api/owner/update_owner_history.js";
import * as np from "numpy-ts";
import * as util_element from "../../util/element.js";
import * as util_placement from "../../util/placement.js";
import * as util_shape_builder from "../../util/shape_builder.js";
import * as util_unit from "../../util/unit.js";

export type ChildPlacement = [ifcopenshell.EntityInstance, np.NDArray];

export function editObjectPlacement(file: ifcopenshell.File, product: ifcopenshell.EntityInstance, options: { matrix?: np.NDArray | null; isSi?: boolean; shouldTransformChildren?: boolean; } = {}): ifcopenshell.EntityInstance {
  let { matrix = null, isSi = true, shouldTransformChildren = false, } = options;
  const usecase = new Usecase();
  usecase.file = file;
  return usecase.execute(product, ((matrix != null) ? matrix : (np.eye(4) as np.NDArray)), isSi, shouldTransformChildren);
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  builder!: util_shape_builder.ShapeBuilder;
  unit_scale!: number;
  execute(product: ifcopenshell.EntityInstance, matrix: any, isSi: boolean, shouldTransformChildren: boolean): ifcopenshell.EntityInstance | null {
    let children: any;
    if (!(("ObjectPlacement" in Object(product)))) {
      return null;
    }
    this.unit_scale = util_unit.calculateUnitScale(this.file);
    this.builder = new util_shape_builder.ShapeBuilder(this.file);
    matrix = matrix.astype("float64");
    if (!(isSi)) {
      this.convertMatrixToSi(matrix);
    }
    children = [];
    if (!(shouldTransformChildren)) {
      children = this.getChildren(product.ObjectPlacement);
    }
    const placementRelTo = this.getPlacementRelTo(product);
    const relativePlacement = this.getRelativePlacement(matrix, placementRelTo);
    const newPlacement = this.file.create("IfcLocalPlacement", { RelativePlacement: relativePlacement });
    const oldPlacement = product.ObjectPlacement;
    if (oldPlacement) {
      for (const inverse of this.file.getInverse(oldPlacement)) {
        if (inverse.isA("IfcLocalPlacement")) {
          util_element.replaceAttribute(inverse, oldPlacement, newPlacement);
        }
      }
      if ((this.file.getTotalInverses(oldPlacement) === 1)) {
        product.ObjectPlacement = null;
        oldPlacement.PlacementRelTo = null;
        util_element.removeDeep2(this.file, oldPlacement);
      }
    }
    newPlacement.PlacementRelTo = placementRelTo;
    product.ObjectPlacement = newPlacement;
    api_owner_update_owner_history.updateOwnerHistory(this.file, product);
    for (const [child, childMatrix] of children) {
      this.execute(child, childMatrix, false, true);
    }
    return newPlacement;
  }

  convertMatrixToSi(matrix: np.NDArray): void {
    ((view: any) => np.copyto(view, np.multiply(view, this.unit_scale)))(matrix.slice(":3", "3"));
  }

  getPlacementRelTo(product: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null {
    let rels: any;
    let relatingObject = null;
    if ((rels = ("Decomposes" in Object(product) ? product["Decomposes"] : null))?.length > 0) {
      relatingObject = rels[0].RelatingObject;
    } else if ((rels = ("Nests" in Object(product) ? product["Nests"] : null))?.length > 0) {
      relatingObject = rels[0].RelatingObject;
    } else if ((rels = ("ContainedIn" in Object(product) ? product["ContainedIn"] : null))?.length > 0) {
      relatingObject = rels[0].RelatedElement;
    } else if ((rels = ("VoidsElements" in Object(product) ? product["VoidsElements"] : null))?.length > 0) {
      relatingObject = rels[0].RelatingBuildingElement;
    } else if ((rels = ("FillsVoids" in Object(product) ? product["FillsVoids"] : null))?.length > 0) {
      relatingObject = rels[0].RelatingOpeningElement;
    } else if ((rels = ("ProjectsElements" in Object(product) ? product["ProjectsElements"] : null))?.length > 0) {
      relatingObject = rels[0].RelatingElement;
    } else if ((rels = ("AdheresToElement" in Object(product) ? product["AdheresToElement"] : null))?.length > 0) {
      relatingObject = rels[0].RelatingElement;
    } else if ((rels = ("ContainedInStructure" in Object(product) ? product["ContainedInStructure"] : null))?.length > 0) {
      return rels[0].RelatingStructure.ObjectPlacement;
    }
    if (relatingObject) {
      return ("ObjectPlacement" in Object(relatingObject) ? relatingObject["ObjectPlacement"] : null);
    }
    return null;
  }

  getChildren(placement: ifcopenshell.EntityInstance | null): Array<ChildPlacement> {
    let results: any;
    if (!(placement)) {
      return [];
    }
    results = [];
    for (const referencedPlacement of placement.ReferencedByPlacements) {
      const matrix = util_placement.getPlacement({ placement: referencedPlacement });
      for (const obj of referencedPlacement.PlacesObject) {
        if (obj.isA("IfcDistributionPort")) {
          continue;
        } else if (obj.isA("IfcFeatureElement")) {
          const placement2 = obj.ObjectPlacement;
          for (const referencedPlacement2 of placement2.ReferencedByPlacements) {
            const matrix2 = util_placement.getPlacement({ placement: referencedPlacement2 });
            for (const obj2 of referencedPlacement2.PlacesObject) {
              results.push([obj2, matrix2]);
            }
          }
          continue;
        }
        results.push([obj, matrix]);
      }
    }
    return results;
  }

  getRelativePlacement(matrix: np.NDArray, placementRelTo: ifcopenshell.EntityInstance | null): ifcopenshell.EntityInstance {
    let relatingObjectMatrix: any;
    if (placementRelTo) {
      relatingObjectMatrix = util_placement.getPlacement({ placement: placementRelTo, shouldReturnSi: true });
    } else {
      relatingObjectMatrix = (np.eye(4) as np.NDArray);
    }
    const x = matrix.slice(":3", "0");
    const z = matrix.slice(":3", "2");
    const o = matrix.slice(":3", "3");
    const objectMatrix = util_placement.a2p(o, z, x);
    const relativePlacementMatrix = np.matmul(np.linalg.inv(np.ascontiguousarray(relatingObjectMatrix)), objectMatrix);
    return this.builder.createAxis2Placement3d({ position: this.convertSiToUnit(relativePlacementMatrix.slice(":", "3").slice("0:3")), zAxis: relativePlacementMatrix.slice(":", "2").slice("0:3"), xAxis: relativePlacementMatrix.slice(":", "0").slice("0:3") });
  }

  convertSiToUnit(co: np.NDArray): np.NDArray {
    return np.divide(co, this.unit_scale);
  }

  convertUnitToSi(co: np.NDArray): np.NDArray {
    return np.multiply(co, this.unit_scale);
  }

}
