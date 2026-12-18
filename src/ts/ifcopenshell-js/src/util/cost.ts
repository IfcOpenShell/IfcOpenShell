// Transpiled from src/ifcopenshell-python/ifcopenshell/util/cost.py by src/transpiler.

import * as ifcopenshell from "../index.js";

import * as costGrammar0 from "./cost_grammar0.js";
import * as util_attribute from "../util/attribute.js";
import * as util_doc from "../util/doc.js";
import * as util_element from "../util/element.js";
import * as util_unit from "../util/unit.js";

export const arithmeticOperatorSymbols: any = ({ "ADD": "+", "DIVIDE": "/", "MULTIPLY": "*", "SUBTRACT": "-" });

export const symbolArithmeticOperators: any = ({ "+": "ADD", "/": "DIVIDE", "*": "MULTIPLY", "-": "SUBTRACT" });

export type FILTER_BY_TYPE = "PRODUCT" | "RESOURCE" | "PROCESS";

export function getPrimitiveAppliedValue(appliedValue: any): number {
  if (!(appliedValue)) {
    return 0.0;
  } else if ((typeof appliedValue === "number")) {
    return appliedValue;
  } else if ((("wrappedValue" in Object(appliedValue)) && (typeof appliedValue.wrappedValue === "number"))) {
    return appliedValue.wrappedValue;
  } else if (appliedValue.isA("IfcMeasureWithUnit")) {
    return appliedValue.ValueComponent;
  }
  if (!(false)) throw new Error(`Applied value ${appliedValue} not implemented`);
  return null;
}

export function getTotalQuantity(rootElement: ifcopenshell.EntityInstance): number | null {
  if (rootElement.isA("IfcCostItem")) {
    const quantities = rootElement.CostQuantities;
    if (!(quantities?.length > 0)) {
      return null;
    }
    return Array.from<any>(quantities.map((q: any) => ((q.get(3) as any)))).reduce((a: any, b: any) => a + b, 0);
  } else if (rootElement.isA("IfcConstructionResource")) {
    const quantity = rootElement.BaseQuantity;
    return (quantity ? (quantity.get(3) as any) : 1.0);
  }
  return null;
}

export function calculateAppliedValue(rootElement: ifcopenshell.EntityInstance, costValue: ifcopenshell.EntityInstance, options: { categoryFilter?: string; } = {}): number {
  let { categoryFilter = null, } = options;
  let value: any;
  if ((!(costValue.ArithmeticOperator) ? costValue.ArithmeticOperator : costValue.Components)?.length > 0) {
    const componentValues = [];
    for (const component of costValue.Components) {
      componentValues.push(calculateAppliedValue(rootElement, component, { categoryFilter }));
    }
    if ((costValue.ArithmeticOperator === "ADD")) {
      return Array.from<any>(componentValues).reduce((a: any, b: any) => a + b, 0);
    }
    let result = componentValues.shift();
    if ((costValue.ArithmeticOperator === "DIVIDE")) {
      for (value of componentValues) {
        try {
          result /= value;
        } catch (error) {
          
        }
      }
    } else if ((costValue.ArithmeticOperator === "MULTIPLY")) {
      for (value of componentValues) {
        result *= value;
      }
    } else if ((costValue.ArithmeticOperator === "SUBTRACT")) {
      for (value of componentValues) {
        result -= value;
      }
    }
    return result;
  }
  if ((costValue.Category == null)) {
    return getPrimitiveAppliedValue(costValue.AppliedValue);
  } else if ((costValue.Category === "*")) {
    if (rootElement.IsNestedBy.length > 0) {
      return sumChildRootElements(rootElement);
    } else {
      return getPrimitiveAppliedValue(costValue.AppliedValue);
    }
  } else if (costValue.Category) {
    if (rootElement.IsNestedBy.length > 0) {
      return sumChildRootElements(rootElement, { categoryFilter: costValue.Category });
    } else {
      return getPrimitiveAppliedValue(costValue.AppliedValue);
    }
  }
  return 0.0;
}

export function sumChildRootElements(rootElement: ifcopenshell.EntityInstance, options: { categoryFilter?: string; } = {}): number {
  let { categoryFilter = null, } = options;
  let newChildRootElement: any, values: any;
  let result = 0.0;
  for (const rel of rootElement.IsNestedBy) {
    for (const childRootElement of rel.RelatedObjects) {
      if (getAssignedRateCostItem(childRootElement)) {
        newChildRootElement = getAssignedRateCostItem(childRootElement);
      } else {
        newChildRootElement = childRootElement;
      }
      if (rootElement.isA("IfcCostItem")) {
        values = newChildRootElement.CostValues;
      } else if (rootElement.isA("IfcConstructionResource")) {
        values = childRootElement.BaseCosts;
      } else {
        if (!(false)) throw new Error(String(rootElement));
      }
      for (const childCostValue of (values ?? [])) {
        if ((categoryFilter && (childCostValue.Category !== categoryFilter))) {
          continue;
        }
        const childAppliedValue = calculateAppliedValue(newChildRootElement, childCostValue);
        let childQuantity = getTotalQuantity(childRootElement);
        childQuantity = ((childQuantity == null) ? 1.0 : childQuantity);
        if (childCostValue.UnitBasis) {
          const valueComponent = childCostValue.UnitBasis.ValueComponent.wrappedValue;
          result += ((childQuantity / valueComponent) * childAppliedValue);
        } else {
          result += (childQuantity * childAppliedValue);
        }
      }
    }
  }
  return result;
}

export function serialiseCostValue(costValue: ifcopenshell.EntityInstance): string {
  const result = _serialiseCostValue(costValue);
  if ((result && (result[0] === "(") && (result.at(-1) === ")"))) {
    return result.slice(1, (-1));
  }
  return result;
}

export function getAssignedRateCostItem(costItem: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  for (const assignment of costItem.HasAssignments) {
    if ((assignment.RelatingControl.isA() === "IfcCostItem")) {
      return assignment.RelatingControl;
    }
  }
  return null;
}

export function _serialiseCostValue(costValue: ifcopenshell.EntityInstance): string {
  let value = "";
  if ((!(costValue.ArithmeticOperator) ? costValue.ArithmeticOperator : costValue.Components)?.length > 0) {
    const operator = arithmeticOperatorSymbols[costValue.ArithmeticOperator];
    const serialisedComponents = [];
    for (const component of costValue.Components) {
      serialisedComponents.push(_serialiseCostValue(component));
    }
    value = serialisedComponents.join(operator);
  } else if ((costValue.AppliedValue != null)) {
    value = serialiseAppliedValue(costValue.AppliedValue);
  }
  let category = "";
  if ((costValue.Category === "*")) {
    category = "SUM";
  } else if (costValue.Category) {
    category = costValue.Category;
  }
  if ((!(category) && !(value))) {
    value = "0";
  }
  if (category) {
    return `${category}(${value})`;
  } else if (costValue.Components?.length > 0) {
    return `(${value})`;
  }
  return value;
}

export function serialiseAppliedValue(appliedValue: ifcopenshell.EntityInstance): string {
  if (appliedValue.isA("IfcMonetaryMeasure")) {
    return String(appliedValue);
  }
  return "?";
}

export function unserialiseCostValue(formula: string, costValue: ifcopenshell.EntityInstance): { [key: string]: any } {
  let component: any, i: any;
  const unserialiser = new CostValueUnserialiser();
  const result = unserialiser.parse(formula);
  function mapElementToResult(element: ifcopenshell.EntityInstance, result: any): any {
    result["ifc"] = element;
    for (const [i, component] of Array.from<any>(((d: any, k: any) => (k in Object(d) ? d[k] : []))(result, "Components")).entries()) {
      if ((element.Components?.length > 0 && (i < element.Components.length))) {
        mapElementToResult(element.Components[i], result["Components"][i]);
      }
    }
    return null;
  }

  mapElementToResult(costValue, result);
  return result;
}

export function getCostItemsForProduct(product: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  const costItems = [];
  for (const assignment of (product.HasAssignments ?? [])) {
    if (assignment.isA("IfcRelAssignsToControl")) {
      const control = assignment.RelatingControl;
      if ((control && control.isA("IfcCostItem"))) {
        costItems.push(control);
      }
    }
  }
  return costItems;
}

export function getRootCostItems(costSchedule: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
  return Array.from<any>((costSchedule.Controls ?? [])).flatMap((rel: any) => Array.from<any>(rel.RelatedObjects).filter((relatedObject: any) => relatedObject.isA("IfcCostItem")).map((relatedObject: any) => (relatedObject)));
}

export function getAllNestedCostItems(costItem: ifcopenshell.EntityInstance): any[] {
  const yielded: any[] = [];
  for (costItem of getNestedCostItems(costItem)) {
    yielded.push(costItem);
    yielded.push(...getAllNestedCostItems(costItem));
  }
  return yielded;
}

export function getNestedCostItems(costItem: ifcopenshell.EntityInstance, options: { isDeep?: any; } = {}): Array<ifcopenshell.EntityInstance> {
  let { isDeep = false, } = options;
  if (isDeep) {
    return Array.from<any>(getAllNestedCostItems(costItem));
  } else {
    return util_element.getComponents(costItem);
  }
  return null;
}

export function getScheduleCostItems(costSchedule: ifcopenshell.EntityInstance): any[] {
  const yielded: any[] = [];
  for (const costItem of getRootCostItems(costSchedule)) {
    yielded.push(costItem);
    yielded.push(...getAllNestedCostItems(costItem));
  }
  return yielded;
}

export function getCostAssignmentsByType(costItem: ifcopenshell.EntityInstance, options: { filterByType?: string; } = {}): Array<ifcopenshell.EntityInstance> {
  let { filterByType = null, } = options;
  if ((filterByType != null)) {
    if ((filterByType === "PRODUCT")) {
      filterByType = "IfcElement";
    } else if ((filterByType === "RESOURCE")) {
      filterByType = "IfcResource";
    } else if ((filterByType === "PROCESS")) {
      filterByType = "IfcProcess";
    }
  }
  return Array.from<any>((costItem.Controls ?? [])).flatMap((r: any) => Array.from<any>(r.RelatedObjects).filter((relatedObject: any) => (!(filterByType) || relatedObject.isA(filterByType))).map((relatedObject: any) => (relatedObject)));
}

export function getCostItemAssignments(costItem: ifcopenshell.EntityInstance, options: { filterByType?: string; isDeep?: boolean; } = {}): Array<ifcopenshell.EntityInstance> {
  let { filterByType = null, isDeep = false, } = options;
  if (!(isDeep)) {
    return getCostAssignmentsByType(costItem, { filterByType });
  } else {
    const currentAssignments = getCostAssignmentsByType(costItem, { filterByType });
    const nestedAssignments = Array.from<any>(getAllNestedCostItems(costItem)).flatMap((nestedCostItem: any) => Array.from<any>(getCostAssignmentsByType(nestedCostItem, { filterByType })).map((product: any) => (product)));
    return [...currentAssignments, ...nestedAssignments];
  }
  return null;
}

export function getCostValues(costItem: ifcopenshell.EntityInstance): Array<{ [key: string]: string }> {
  const results = [];
  for (const costValue of (costItem.CostValues ?? [])) {
    let label = `${calculateAppliedValue(costItem, costValue).toFixed(2)}`;
    label += ` = ${serialiseCostValue(costValue)}`;
    const unitData: any = ({ "value_component": null, "unit_component": null, "unit_symbol": "" });
    if (costValue.UnitBasis) {
      const data = costValue.UnitBasis.getInfo();
      unitData["value_component"] = data["ValueComponent"].wrappedValue;
      unitData["unit_component"] = data["UnitComponent"].id();
      unitData["unit_symbol"] = util_unit.getUnitSymbol(costValue.UnitBasis.UnitComponent);
    }
    results.push(({ "id": costValue.id(), "label": label, "name": costValue.Name, "category": costValue.Category, "applied_value": (costValue.AppliedValue ? getPrimitiveAppliedValue(costValue.AppliedValue) : null), "unit_data": unitData }));
  }
  return results;
}

export function getCostScheduleTypes(file: ifcopenshell.File): Array<{ [key: string]: string }> {
  let results: any;
  const schema: any = ifcopenshell.schemaByName(file.schemaIdentifier());
  results = [];
  const declaration: any = schema.declarationByName("IfcCostSchedule").asEntity();
  if (!(declaration)) throw new Error("AssertionError: declaration");
  const version = file.schemaIdentifier();
  for (const attribute of declaration.attributes()) {
    if ((attribute.name() === "PredefinedType")) {
      for (const enumeration of util_attribute.getEnumItems(attribute)) {
        results.push(({ "name": enumeration, "description": util_doc.getPredefinedTypeDoc(version, "IfcCostSchedule", enumeration) }));
      }
      break;
    }
  }
  return results;
}

export function getProductQuantityNames(elements: Array<ifcopenshell.EntityInstance>): Array<string> {
  let names = new Set<any>();
  for (const element of (elements ?? [])) {
    const potentialNames = new Set<any>();
    const qtos = util_element.getPsets(element, { qtosOnly: true });
    for (const [qset, quantities] of Object.entries<any>(qtos)) {
      Object.keys(quantities).forEach((v: any) => potentialNames.add(v));
    }
    names = ((names?.size ?? 0) > 0 ? names.intersection(potentialNames) : potentialNames);
  }
  return Array.from<any>(names).filter((n: any) => (n !== "id"));
}

export function getCostSchedule(costItem: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
  let rel: any;
  for (rel of (costItem.HasAssignments ?? [])) {
    if ((rel.isA("IfcRelAssignsToControl") && rel.RelatingControl.isA("IfcCostSchedule"))) {
      return rel.RelatingControl;
    }
  }
  for (rel of (costItem.Nests ?? [])) {
    return getCostSchedule(rel.RelatingObject);
  }
  return null;
}

export function getCostRate(file: any, costItem: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance | null {
  if ((getCostSchedule(costItem).PredefinedType === "SCHEDULEOFRATES")) {
    return null;
  }
  if (costItem.CostValues?.length > 0) {
    const potentialRates = file.getInverse(costItem.CostValues[0]);
    for (const potentialRate of potentialRates) {
      const schedule = getCostSchedule(potentialRate);
      if ((schedule.PredefinedType === "SCHEDULEOFRATES")) {
        return potentialRate;
      }
    }
  }
  return null;
}

export class CostValueUnserialiser {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  parse(formula: any): any {
    const l = costGrammar0.get_parser();
    const start = l.parse(formula);
    return this.getFormula(start.children[0]);
  }

  getFormula(formula: any): { [key: string]: any } {
    if ((formula.children.length === 1)) {
      return this.getOperand(formula.children[0]);
    }
    const results: any = ({ "Components": [] });
    for (const child of formula.children) {
      if ((child.data === "operand")) {
        results["Components"].push(this.getOperand(child));
      } else if ((child.data === "operator")) {
        results["ArithmeticOperator"] = this.getOperator(child);
      }
    }
    return results;
  }

  getOperand(operand: any): { [key: string]: any } {
    const child = operand.children[0];
    if ((child.data === "value")) {
      const value = this.getValue(child);
      return ({ "AppliedValue": (value ? Number(value) : null) });
    } else if ((child.data === "category")) {
      const data: any = ({  });
      let category = this.getCategory(child);
      if (category) {
        if ((category.toLowerCase() === "sum")) {
          category = "*";
        }
        data["Category"] = category;
      }
      const formula = this.getFormula(operand.children[1]);
      if (Object.hasOwn(formula as object, "Components")) {
        data["Components"] = formula["Components"];
        data["ArithmeticOperator"] = formula["ArithmeticOperator"];
      } else {
        data["AppliedValue"] = formula["AppliedValue"];
      }
      return data;
    }
    return null;
  }

  getValue(value: any): string | null {
    if (value.children.length > 0) {
      return value.children[0].value;
    }
    return null;
  }

  getCategory(category: any): string | null {
    if (category.children.length > 0) {
      return category.children[0].value;
    }
    return null;
  }

  getOperator(operator: any): any {
    return operator.children[0].data.toUpperCase();
  }

}
