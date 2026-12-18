// Transpiled from src/ifcopenshell-python/ifcopenshell/api/cost/assign_cost_item_quantity.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as assignCostItemQuantityGrammar0 from "./assign_cost_item_quantity_grammar0.js";
import * as api_control_assign_control from "../../api/control/assign_control.js";
import * as api_cost_add_cost_item_quantity from "../../api/cost/add_cost_item_quantity.js";
import * as util_element from "../../util/element.js";

export function assignCostItemQuantity(file: ifcopenshell.File, costItem: ifcopenshell.EntityInstance, products: Array<ifcopenshell.EntityInstance>, options: { propName?: string; formula?: string; ifcClass?: string; } = {}): void {
  let { propName = "", formula = "", ifcClass = "IfcQuantityLength", } = options;
  const usecase = new Usecase();
  usecase.file = file;
  { usecase.execute(costItem, (products ?? []), propName, formula, ifcClass); return; }
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  execute(costItem: ifcopenshell.EntityInstance, products: Array<ifcopenshell.EntityInstance>, propName: string, formula: string, ifcClass: string): any {
    let values: any;
    this.cost_item = costItem;
    this.prop_name = propName;
    if ((this.prop_name || formula)) {
      this.quantities = new Set<any>((costItem.CostQuantities ?? []));
    }
    for (const product of products) {
      if ((product.isA("IfcSpatialElement") && !(product.isA("IfcSpace")))) {
        continue;
      }
      api_control_assign_control.assignControl(this.file, costItem, [product]);
      if (formula) {
        const tree = formulaGrammar.parse(formula);
        const variables = getFormulaVariables(tree);
        values = ({  });
        for (const variable of variables) {
          const getter = (variable.includes(".") ? this.get_value_from_pset : this.get_value_from_qset);
          const value = getter(product, variable);
          values[variable] = value;
          if ((value == null)) {
            console.log(`WARNING: Variable '${variable}' in product '${product.Name}' is missing (None). Check Pset/Qset or property name.`);
          } else if ((value === 0)) {
            console.log(`WARNING: Variable '${variable}' in product '${product.Name}' has value 0. Verify if this is correct.`);
          }
        }
        const result = evaluateFormula(tree, values);
        let newQuantity = null;
        for (const quantity of this.quantities) {
          if (((quantity.Formula === formula) && (products.length === 1))) {
            newQuantity = quantity;
            ifcClass = quantity.isA();
            continue;
          }
        }
        if ((newQuantity == null)) {
          newQuantity = this.file.create(ifcClass, { Name: "Unnamed" });
          newQuantity.Formula = formula;
          this.quantities.add(newQuantity);
        }
        newQuantity.set(3, result);
        continue;
      }
      if (this.prop_name) {
        if ((costItem.CostQuantities?.length > 0 && (costItem.CostQuantities[0].Name.toLowerCase() !== this.prop_name.toLowerCase()))) {
          continue;
        }
        this.addQuantityFromRelatedObject(product);
      }
    }
    if ((this.prop_name || formula)) {
      costItem.CostQuantities = Array.from<any>(this.quantities);
    } else {
      this.updateCostItemCount();
    }
    return null;
  }

  getValueFromPset(product: ifcopenshell.EntityInstance, v: string): number | null {
    const psetName = v.split(".")[0];
    const pset = util_element.getPset(product, psetName);
    const psetPropertyName = v.split(".")[1];
    return ((d: any, k: any) => (k in Object(d) ? d[k] : null))(((Object.keys(pset ?? {}).length > 0) ? pset : ({  })), psetPropertyName);
  }

  getValueFromQset(product: ifcopenshell.EntityInstance, v: string): number | null {
    const qtos = util_element.getPsets(product, { qtosOnly: true });
    const quantities = ((r: IteratorResult<any>) => (r.done ? ({  }) : r.value))(Object.values<any>(qtos)[Symbol.iterator]().next());
    return ((d: any, k: any) => (k in Object(d) ? d[k] : null))(((Object.keys(quantities ?? {}).length > 0) ? quantities : ({  })), v);
  }

  addQuantityFromRelatedObject(element: ifcopenshell.EntityInstance): void {
    for (const relationship of element.IsDefinedBy) {
      if (relationship.isA("IfcRelDefinesByProperties")) {
        this.addQuantityFromQto(relationship.RelatingPropertyDefinition);
      }
    }
  }

  addQuantityFromQto(qto: ifcopenshell.EntityInstance): void {
    if (!(qto.isA("IfcElementQuantity"))) {
      return null;
    }
    for (const prop of qto.Quantities) {
      if ((prop.isA("IfcPhysicalSimpleQuantity") && (prop.Name.toLowerCase() === this.prop_name.toLowerCase()))) {
        this.quantities.add(prop);
      }
    }
  }

  updateCostItemCount(): any {
    const costItem = this.cost_item;
    if (!(costItem.CostQuantities?.length > 0)) {
      api_cost_add_cost_item_quantity.addCostItemQuantity(this.file, costItem, { ifcClass: "IfcQuantityCount" });
    }
    if ((costItem.CostQuantities.length === 1)) {
      const quantity = costItem.CostQuantities[0];
      if (quantity.isA("IfcQuantityCount")) {
        let count = 0;
        for (const rel of costItem.Controls) {
          for (const obj of rel.RelatedObjects) {
            if (!(obj.isA("IfcConstructionResource"))) {
              count += 1;
            }
          }
        }
        quantity.set(3, count);
      }
    }
    return null;
  }

}

export const formulaGrammar: any = assignCostItemQuantityGrammar0.get_parser();

export function getFormulaVariables(node: any): Set<string> {
  let variables: any;
  if ((node.data === "variable")) {
    return new Set<any>([Array.from<any>(node.children).map((token: any) => (token.value)).join(".")]);
  }
  variables = new Set<any>();
  if ((node.data !== "number")) {
    for (const child of node.children) {
      Array.from<any>(getFormulaVariables(child)).forEach((v: any) => variables.add(v));
    }
  }
  return variables;
}

export function evaluateFormula(node: any, values: { [key: string]: number | null }): number | null {
  if ((node.data === "start")) {
    return evaluateFormula(node.children[0], values);
  }
  if ((node.data === "number")) {
    return Number(node.children[0].value);
  }
  if ((node.data === "variable")) {
    return values[Array.from<any>(node.children).map((token: any) => (token.value)).join(".")];
  }
  const left = evaluateFormula(node.children[0], values);
  const right = evaluateFormula(node.children[1], values);
  if ((node.data === "add")) {
    return (left + right);
  }
  if ((node.data === "sub")) {
    return (left - right);
  }
  if ((node.data === "mul")) {
    return (left * right);
  }
  if ((node.data === "truediv")) {
    return (left / right);
  }
  return (left ** right);
}
