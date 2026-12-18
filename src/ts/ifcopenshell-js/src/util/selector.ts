// Transpiled from src/ifcopenshell-python/ifcopenshell/util/selector.py by src/transpiler.

import * as ifcopenshell from "../index.js";

import * as selectorGrammar0 from "./selector_grammar0.js";
import * as selectorGrammar1 from "./selector_grammar1.js";
import * as selectorGrammar2 from "./selector_grammar2.js";
import * as api_geometry_edit_object_placement from "../api/geometry/edit_object_placement.js";
import * as api_pset_add_pset from "../api/pset/add_pset.js";
import * as api_pset_add_qto from "../api/pset/add_qto.js";
import * as api_pset_edit_pset from "../api/pset/edit_pset.js";
import * as api_pset_edit_qto from "../api/pset/edit_qto.js";
import * as lark from "../helpers/lark.js";
import * as np from "numpy-ts";
import * as util_attribute from "../util/attribute.js";
import * as util_classification from "../util/classification.js";
import * as util_element from "../util/element.js";
import * as util_geolocation from "../util/geolocation.js";
import * as util_placement from "../util/placement.js";
import * as util_pset from "../util/pset.js";
import * as util_schema from "../util/schema.js";
import * as util_shape from "../util/shape.js";
import * as util_shape_builder from "../util/shape_builder.js";
import * as util_system from "../util/system.js";
import * as util_unit from "../util/unit.js";

export const filterElementsGrammar: any = selectorGrammar0.get_parser();

export const getElementGrammar: any = selectorGrammar1.get_parser();

export const formatGrammar: any = selectorGrammar2.get_parser();

export class FormatTransformer extends lark.Transformer {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  constructor(options: { element?: ifcopenshell.EntityInstance | null; } = {}) {
    let { element = null, } = options;
    super();
    this.element = element;
  }

  start(args: Array<any>): any {
    if ((Array.isArray(args[0]) || Array.isArray(args[0]))) {
      return args[0].join(", ");
    }
    return args[0];
  }

  expression(args: Array<any>): any {
    return args[0];
  }

  variable(args: Array<any>): any {
    if (this.element) {
      try {
        return getElementValue(this.element, args[0]);
      } catch (error) {
        
      }
    }
    return null;
  }

  queryPath(args: Array<any>): any {
    return String(args[0]).trim();
  }

  add(args: Array<any>): any {
    let left: any, right: any;
    [left, right] = args;
    try {
      const leftVal = (((left !== "None") && (left != null)) ? Number(left) : 0.0);
      const rightVal = (((right !== "None") && (right != null)) ? Number(right) : 0.0);
      const result = (leftVal + rightVal);
      if (((result % 1) === 0)) {
        return String(Math.trunc(Number(result)));
      }
      return String(result);
    } catch (error) {
      return (String(left) + String(right));
    }
    return null;
  }

  subtract(args: Array<any>): any {
    let left: any, right: any;
    [left, right] = args;
    const leftVal = (((left !== "None") && (left != null)) ? Number(left) : 0.0);
    const rightVal = (((right !== "None") && (right != null)) ? Number(right) : 0.0);
    const result = (leftVal - rightVal);
    if (((result % 1) === 0)) {
      return String(Math.trunc(Number(result)));
    }
    return String(result);
  }

  multiply(args: Array<any>): any {
    let left: any, right: any;
    [left, right] = args;
    const leftVal = (((left !== "None") && (left != null)) ? Number(left) : 0.0);
    const rightVal = (((right !== "None") && (right != null)) ? Number(right) : 0.0);
    const result = (leftVal * rightVal);
    if (((result % 1) === 0)) {
      return String(Math.trunc(Number(result)));
    }
    return String(result);
  }

  divide(args: Array<any>): any {
    let left: any, right: any;
    [left, right] = args;
    const leftVal = (((left !== "None") && (left != null)) ? Number(left) : 0.0);
    const rightVal = (((right !== "None") && (right != null)) ? Number(right) : 1.0);
    if ((rightVal === 0)) {
      return "inf";
    }
    const result = (leftVal / rightVal);
    if (((result % 1) === 0)) {
      return String(Math.trunc(Number(result)));
    }
    return String(result);
  }

  function(args: Array<any>): any {
    return args[0];
  }

  ESCAPED_STRING(args: any): any {
    return args.slice(1, (-1)).replaceAll("\\", "");
  }

  NUMBER(args: any): any {
    return String(args);
  }

  static text(value: any): string {
    return ((value == null) ? "None" : String(value));
  }

  lower(args: Array<any>): any {
    return FormatTransformer.text(args[0]).toLowerCase();
  }

  upper(args: Array<any>): any {
    return FormatTransformer.text(args[0]).toUpperCase();
  }

  title(args: Array<any>): any {
    return FormatTransformer.text(args[0]).toLowerCase().replace(/(^|[^a-z])([a-z])/g, (_m: string, before: string, letter: string) => before + letter.toUpperCase());
  }

  concat(args: Array<any>): any {
    return Array.from<any>(args).map((arg: any) => (FormatTransformer.text(arg))).join("");
  }

  substr(args: Array<any>): any {
    if ((args.length === 3)) {
      if ((args[2] == null)) {
        return FormatTransformer.text(args[0]).slice(Math.trunc(Number(args[1])));
      }
      return FormatTransformer.text(args[0]).slice(Math.trunc(Number(args[1])), Math.trunc(Number(args[2])));
    } else if ((args.length === 2)) {
      return FormatTransformer.text(args[0]).slice(Math.trunc(Number(args[1])));
    }
    return null;
  }

  replace(args: Array<any>): any {
    return FormatTransformer.text(args[0]).replaceAll(FormatTransformer.text(args[1]), FormatTransformer.text(args[2]));
  }

  sort(args: Array<Array<string>>): Array<string> {
    return [...args[0]].sort((a: any, b: any) => { const x = (a), y = (b); return x < y ? -1 : x > y ? 1 : 0; });
  }

  reverse(args: Array<any>): any {
    return Array.from<any>(Array.from<any>(args[0]).reverse());
  }

  join(args: Array<any>): any {
    return Array.from<any>(args[1]).join(args[0]);
  }

  boolean(args: Array<any>): any {
    if (!(args.length > 0)) {
      return true;
    }
    const token = args[0];
    if (("type" in Object(token))) {
      return (token.type === "TRUE");
    }
    let value = String(token).toLowerCase();
    if (("value" in Object(token))) {
      value = String(token.value).toLowerCase();
    }
    return ["true", "1", "yes"].includes(value as any);
  }

  round(args: Array<any>): any {
    let value: any;
    value = ((v: any): number => (typeof v === "string" && v.trim() === "" ? NaN : Number(v)))(((args[0] === "None") ? 0.0 : (args[0] || 0.0)));
    if (Number.isNaN(value)) {
      return args[0];
    }
    const nearest = String(args[1]);
    const result = (Math.round((value / Number(nearest))) * Number(nearest));
    const places = (((Number(nearest) % 1) === 0) ? 0 : ((text: string, sep: string): [string, string, string] => { const i = text.indexOf(sep); return i < 0 ? [text, "", ""] : [text.slice(0, i), sep, text.slice(i + sep.length)]; })(nearest, ".")[2].length);
    return `${result.toFixed(places)}`;
  }

  number(args: Array<string | number | number | null>): string {
    let argVal = args[0];
    if ((typeof argVal === "string")) {
      argVal = (argVal.includes(".") ? Number(argVal) : Math.trunc(Number(argVal)));
    }
    if (((args.length >= 3) && args[2])) {
      return `${String(argVal).replace(/^(-?\d+)/, (m: string) => m.replace(/\B(?=(\d{3})+(?!\d))/g, ","))}`.replaceAll(".", "*").replaceAll(",", String(args[2])).replaceAll("*", String(args[1]));
    } else if (((args.length >= 2) && args[1])) {
      return `${argVal}`.replaceAll(".", String(args[1]));
    }
    return `${String(argVal).replace(/^(-?\d+)/, (m: string) => m.replace(/\B(?=(\d{3})+(?!\d))/g, ","))}`;
  }

  formatLength(args: Array<any>): any {
    return args[0];
  }

  metricLength(args: Array<any>): any {
    let decimalPlaces: any, precision: any, value: any;
    [value, precision, decimalPlaces] = args;
    return util_unit.formatLength(Number(value), Number(precision), { decimalPlaces: Math.trunc(Number(decimalPlaces)), unitSystem: "metric" });
  }

  imperialLength(args: Array<any>): any {
    let inputUnit: any, outputUnit: any, precision: any, suppressZeroInches: any, value: any;
    args = Array.from<any>(Array.from<any>(args).filter(((x: any) => (x != null))));
    if ((args.length === 2)) {
      [inputUnit, outputUnit] = ["foot", "foot"];
      [value, precision] = args;
      suppressZeroInches = true;
    } else if ((args.length === 3)) {
      [value, precision, suppressZeroInches] = args;
      [inputUnit, outputUnit] = ["foot", "foot"];
    } else if ((args.length === 4)) {
      [value, precision, inputUnit, outputUnit] = args;
      inputUnit = ((inputUnit === "inch") ? "inch" : "foot");
      outputUnit = ((outputUnit === "inch") ? "inch" : "foot");
      suppressZeroInches = true;
    } else {
      [value, precision, inputUnit, outputUnit, suppressZeroInches] = args;
      inputUnit = ((inputUnit === "inch") ? "inch" : "foot");
      outputUnit = ((outputUnit === "inch") ? "inch" : "foot");
    }
    return util_unit.formatLength(Number(value), Math.trunc(Number(precision)), { suppressZeroInches: ((suppressZeroInches != null) ? suppressZeroInches : false), unitSystem: "imperial", inputUnit, outputUnit });
  }

  int(args: Array<string>): string {
    const value = ((args[0] === "None") ? 0.0 : (args[0] || 0.0));
    return String(Math.trunc(Number(Number(value))));
  }

}

export class GetElementTransformer extends lark.Transformer {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  start(args: any): any {
    return args[0];
  }

  keys(args: any): any {
    return args;
  }

  key(args: any): any {
    return args[0];
  }

  quotedString(args: any): any {
    return String(args[0]);
  }

  regexString(args: any): any {
    return new RegExp(args[0], "");
  }

  unquotedString(args: any): any {
    return String(args[0]);
  }

  ESCAPED_STRING(args: string): any {
    return args.slice(1, (-1)).replaceAll("\\", "");
  }

}

export function format(query: string, options: { element?: ifcopenshell.EntityInstance | null; } = {}): string {
  let { element = null, } = options;
  return new FormatTransformer({ element }).transform(formatGrammar.parse(query));
}

export function getElementValue(element: ifcopenshell.EntityInstance, query: string): any {
  let keys: any;
  keys = new GetElementTransformer().transform(getElementGrammar.parse(query));
  return _getElementValue(element, keys);
}

export function _getElementValue(element: ifcopenshell.EntityInstance, keys: Array<string | RegExp>): any {
  let attribute: any, counted: any, entity: any, found: any, items: any, mapping: any, matchingPsets: any, matrix: any, nested: any, result: any, results: any, value: any;
  value = element;
  for (let key of keys) {
    if ((value == null)) {
      return null;
    }
    if ((key === "type")) {
      value = util_element.getType(value);
    } else if (["material", "mat"].includes(key as any)) {
      value = util_element.getMaterial(value, { shouldSkipUsage: true });
    } else if (["materials", "mats"].includes(key as any)) {
      value = util_element.getMaterials(value);
    } else if ((key === "profiles")) {
      value = util_shape.getProfiles(value);
    } else if ((key === "styles")) {
      value = util_element.getStyles(value);
    } else if (["item", "i"].includes(key as any)) {
      if (value.isA("IfcMaterialLayerSet")) {
        value = value.MaterialLayers;
      } else if (value.isA("IfcMaterialProfileSet")) {
        value = value.MaterialProfiles;
      } else if (value.isA("IfcMaterialConstituentSet")) {
        value = value.MaterialConstituents;
      }
    } else if ((key === "container")) {
      value = util_element.getContainer(value);
    } else if ((key === "space")) {
      value = util_element.getParent(value, { ifcClass: "IfcSpace" });
    } else if ((key === "storey")) {
      value = util_element.getParent(value, { ifcClass: "IfcBuildingStorey" });
    } else if ((key === "building")) {
      value = util_element.getParent(value, { ifcClass: "IfcBuilding" });
    } else if ((key === "site")) {
      value = util_element.getParent(value, { ifcClass: "IfcSite" });
    } else if ((key === "parent")) {
      value = util_element.getParent(value);
    } else if (["types", "occurrences"].includes(key as any)) {
      value = util_element.getTypes(value);
    } else if ((key === "count")) {
      if ((value instanceof Set || Array.isArray(value) || Array.isArray(value))) {
        counted = value;
        value = counted.length;
      } else {
        value = 1;
      }
    } else if ((key === "class")) {
      value = value.isA();
    } else if ((key === "predefined_type")) {
      value = util_element.getPredefinedType(value);
    } else if ((key === "id")) {
      value = value.id();
    } else if ((key === "classification")) {
      value = util_classification.getReferences(value);
    } else if ((key === "group")) {
      value = util_element.getGroups(value);
    } else if ((key === "system")) {
      value = util_system.getElementSystems(value);
    } else if ((key === "zone")) {
      value = util_system.getElementZones(value);
    } else if ((["x", "y", "z", "easting", "northing", "elevation"].includes(key as any) && ("ObjectPlacement" in Object(value)))) {
      if (("ObjectPlacement" in Object(value) ? value["ObjectPlacement"] : null)) {
        matrix = util_placement.getPlacement({ placement: value.ObjectPlacement });
        const xyz = matrix.slice(":", "3").slice(":3");
        if (["x", "y", "z"].includes(key as any)) {
          value = (xyz.get(["xyz".indexOf(String(key))]) as number);
        } else {
          const enh = util_geolocation.autoXyz2enh(element.file(), (xyz.get([0]) as number), (xyz.get([1]) as number), (xyz.get([2]) as number));
          value = enh[["easting", "northing", "elevation"].indexOf((key as any))];
        }
      } else {
        value = null;
      }
    } else if ((["rotation_x", "rotation_y", "rotation_z"].includes(key as any) && ("ObjectPlacement" in Object(value)))) {
      if (("ObjectPlacement" in Object(value) ? value["ObjectPlacement"] : null)) {
        matrix = util_placement.getPlacement({ placement: value.ObjectPlacement });
        const euler = util_shape_builder.npMatrixToEuler(matrix);
        value = Number(((v: number) => v * 180 / Math.PI)(euler[["rotation_x", "rotation_y", "rotation_z"].indexOf((key as any))]));
      } else {
        value = null;
      }
    } else if ((value instanceof ifcopenshell.EntityInstance)) {
      entity = value;
      if (((key === "Name") && entity.isA("IfcMaterialLayerSet"))) {
        key = "LayerSetName";
      }
      attribute = null;
      if ((typeof key === "string")) {
        attribute = (key in Object(entity) ? entity[key] : null);
      }
      if ((attribute != null)) {
        value = attribute;
      } else if ((key instanceof RegExp)) {
        matchingPsets = [];
        for (const [psetName, pset] of Object.entries<any>(util_element.getPsets(entity))) {
          if (new RegExp("^(?:" + key.source + ")", key.flags).exec(psetName)) {
            delete pset["id"];
            matchingPsets.push(pset);
          }
        }
        value = ((matchingPsets.length === 1) ? matchingPsets[0] : ((matchingPsets.length > 0) ? matchingPsets : null));
      } else {
        result = util_element.getPset(entity, key);
        if (Object.keys(result ?? {}).length > 0) {
          delete result["id"];
        }
        value = result;
      }
    } else if (((value !== null && Object.getPrototypeOf(value) === Object.prototype))) {
      mapping = value;
      if ((key instanceof RegExp)) {
        results = [];
        for (const [propName, propValue] of Object.entries<any>(mapping)) {
          if (new RegExp("^(?:" + key.source + ")", key.flags).exec(propName)) {
            if ((Array.isArray(propValue) || Array.isArray(propValue))) {
              results.push(...(propValue as any));
            } else {
              results.push(propValue);
            }
          }
        }
        value = ((results.length === 1) ? results[0] : ((results.length > 0) ? results : null));
      } else if (Object.hasOwn(mapping as object, key)) {
        value = mapping[key];
      } else {
        const subprops = (mapping["properties"] ?? null);
        if (((subprops !== null && Object.getPrototypeOf(subprops) === Object.prototype))) {
          nested = subprops;
          value = ((d: any, k: any) => (k in Object(d) ? d[k] : null))(nested, key);
        } else {
          value = null;
        }
      }
    } else if ((Array.isArray(value) || Array.isArray(value) || value instanceof Set)) {
      items = Array.from<any>(value);
      if (((typeof key === "string") && /^\p{N}+$/u.test(key))) {
        const index = Math.trunc(Number(key));
        if ((index >= items.length)) {
          return null;
        }
        value = items[index];
      } else {
        found = [];
        for (const v of items) {
          const subvalue = _getElementValue(v, [key]);
          if ((Array.isArray(subvalue))) {
            found.push(...(subvalue as any));
          } else {
            found.push(subvalue);
          }
        }
        value = found;
      }
    }
  }
  return value;
}

export function filterElements(ifcFile: ifcopenshell.File, query: string, options: { elements?: Set<ifcopenshell.EntityInstance> | null; editInPlace?: any; } = {}): Set<ifcopenshell.EntityInstance> {
  let { elements = null, editInPlace = false, } = options;
  if (!(query)) {
    return (((elements?.size ?? 0) > 0) ? elements : new Set<any>());
  }
  if (((elements?.size ?? 0) > 0 && !(editInPlace))) {
    elements = new Set<any>(elements);
  }
  const transformer = new FacetTransformer(ifcFile, { elements });
  transformer.transform(filterElementsGrammar.parse(query));
  return transformer.getResults();
}

export class SetElementValueException extends Error { override name = "SetElementValueException"; }

export function setElementValue(ifcFile: ifcopenshell.File, element: any, query: any, value: any, options: { concat?: string; } = {}): void {
  let { concat = ", ", } = options;
  let availableEnumValues: any, coordinate: any, currentValue: any, elementType: any, entity: any, enumAttr: any, enumItems: any, enumValues: any, enumeration: any, flag: any, foundPset: any, keys: any, matchingPsets: any, matrix: any, members: any, newValue: any, predefinedType: any, prop: any, propTemplate: any, propValue: any, pset: any, psetData: any, psetName: any, psetTemplate: any, result: any, shouldEdit: any, template: any, v: any;
  const originalElement = element;
  if ((Array.isArray(query) || Array.isArray(query))) {
    keys = Array.from<any>(query);
  } else {
    keys = new GetElementTransformer().transform(getElementGrammar.parse(query));
  }
  for (let [i, key] of Array.from<any>(keys).entries()) {
    if ((element == null)) {
      return null;
    }
    if ((key === "type")) {
      element = util_element.getType(element);
    } else if (["material", "mat"].includes(key as any)) {
      element = util_element.getMaterial(element, { shouldSkipUsage: true });
    } else if (["materials", "mats"].includes(key as any)) {
      element = util_element.getMaterials(element);
    } else if ((key === "styles")) {
      element = util_element.getStyles(element);
    } else if (["item", "i"].includes(key as any)) {
      if (element.isA("IfcMaterialLayerSet")) {
        element = element.MaterialLayers;
      } else if (element.isA("IfcMaterialProfileSet")) {
        element = element.MaterialProfiles;
      } else if (element.isA("IfcMaterialConstituentSet")) {
        element = element.MaterialConstituents;
      }
    } else if ((key === "container")) {
      element = util_element.getContainer(element);
    } else if ((key === "space")) {
      element = util_element.getContainer(element, { ifcClass: "IfcSpace" });
    } else if ((key === "storey")) {
      element = util_element.getContainer(element, { ifcClass: "IfcBuildingStorey" });
    } else if ((key === "building")) {
      element = util_element.getContainer(element, { ifcClass: "IfcBuilding" });
    } else if ((key === "site")) {
      element = util_element.getContainer(element, { ifcClass: "IfcSite" });
    } else if ((key === "parent")) {
      element = util_element.getParent(element);
    } else if ((key === "class")) {
      if ((element.isA().toLowerCase() !== value.toLowerCase())) {
        { util_schema.reassignClass(ifcFile, element, value); return; }
      }
      return null;
    } else if ((key === "id")) {
      return null;
    } else if ((key === "predefined_type")) {
      currentValue = util_element.getPredefinedType(element);
      if ((currentValue === value)) {
        return null;
      }
      function setPredefinedType(element: ifcopenshell.EntityInstance, value: string, options: { isType?: boolean; } = {}): void {
        let { isType, } = options;
        const predefinedType = element.PredefinedType;
        const entity: any = element.declaration().asEntity();
        const enumAttr = ((a: any[]) => { if (!a.length) throw new Error("StopIteration"); return a[0]; })(Array.from<any>(entity.attributes()).filter((attr: any) => (attr.name() === "PredefinedType")));
        const enumItems = util_attribute.getEnumItems(enumAttr);
        if ([null, "NOTDEFINED", "USERDEFINED"].includes(value as any)) {
          element.PredefinedType = "NOTDEFINED";
          (element[(isType ? "ElementType" : "ObjectType")] = null);
        } else if (enumItems.includes(value)) {
          if ((predefinedType === value)) {
            return null;
          }
          element.PredefinedType = value;
          return null;
        }
        if ((predefinedType !== "USERDEFINED")) {
          element.PredefinedType = "USERDEFINED";
        }
        (element[(isType ? "ElementType" : "ObjectType")] = value);
        return null;
      }

      if ((elementType = util_element.getType(element))) {
        setPredefinedType(elementType, value, { isType: true });
        return null;
      }
      setPredefinedType(element, value, { isType: false });
      return null;
    } else if ((key === "classification")) {
      element = util_classification.getReferences(element);
    } else if ((["x", "y", "z", "easting", "northing", "elevation", "rotation_x", "rotation_y", "rotation_z"].includes(key as any) && ("ObjectPlacement" in Object(element)))) {
      if (["easting", "northing", "elevation", "rotation_x", "rotation_y", "rotation_z"].includes(key as any)) {
        return null;
      }
      const placement = element.ObjectPlacement;
      if ((placement == null)) {
        matrix = (np.eye(4) as np.NDArray);
      } else {
        matrix = util_placement.getPlacement({ placement });
      }
      const coordI = "xyz".indexOf(String(key));
      const prevValue = (matrix.slice(`${coordI}`).get([3]) as number);
      coordinate = value;
      newValue = (coordinate ? Number(coordinate) : 0.0);
      if (util_shape.isX(newValue, prevValue)) {
        return null;
      }
      matrix.slice(`${coordI}`).set([3], newValue);
      api_geometry_edit_object_placement.editObjectPlacement(ifcFile, element, { matrix, isSi: false });
      return null;
    } else if ((element instanceof ifcopenshell.EntityInstance)) {
      if (((key === "Name") && element.isA("IfcMaterialLayerSet"))) {
        key = "LayerSetName";
      }
      if (((typeof key === "string") && ((currentValue = (key in Object(element) ? element[key] : undefined)) !== undefined))) {
        if ((keys.length !== (i + 1))) {
          element = currentValue;
          continue;
        }
        if ((currentValue === value)) {
          return null;
        } else {
          try {
            { (element[key] = value); return; }
          } catch (error) {
            const dataType: any = util_attribute.getPrimitiveType(element.declaration().asEntity().attributeByIndex(element.getArgumentIndex(key)));
            if ((dataType === "string")) {
              value = String(value);
            } else if ((dataType === "float")) {
              value = Number(value);
            } else if ((dataType === "integer")) {
              value = Math.trunc(Number(value));
            } else if ((dataType === "boolean")) {
              flag = value;
              if (["True", "true", "TRUE", "Yes", "1"].includes(String(flag))) {
                value = true;
              } else if (["False", "false", "FALSE", "No", "0"].includes(String(flag))) {
                value = false;
              } else {
                value = Boolean(flag);
              }
            } else if ((dataType === "entity")) {
              value = ifcFile.byGuid(value);
            }
            if ((currentValue === value)) {
              return null;
            }
            { (element[key] = value); return; }
          }
        }
      } else {
        if ((key instanceof RegExp)) {
          matchingPsets = [];
          for ([psetName, pset] of Object.entries<any>(util_element.getPsets(element))) {
            if (new RegExp("^(?:" + key.source + ")", key.flags).exec(psetName)) {
              matchingPsets.push(pset);
            }
          }
          result = ((matchingPsets.length === 1) ? matchingPsets[0] : ((matchingPsets.length > 0) ? matchingPsets : null));
        } else {
          foundPset = util_element.getPset(element, key);
          result = foundPset;
          newValue = value;
          if ((newValue && !(Object.keys(foundPset ?? {}).length > 0) && (keys.length === (i + 2)))) {
            if ((key.toLowerCase().includes("qto") || key.toLowerCase().includes("quantity") || key.toLowerCase().includes("quantities"))) {
              pset = api_pset_add_qto.addQto(ifcFile, element, key);
            } else {
              pset = api_pset_add_pset.addPset(ifcFile, element, key);
            }
            result = ({ "id": pset.id() });
          }
        }
        element = result;
      }
    } else if (((element !== null && Object.getPrototypeOf(element) === Object.prototype))) {
      psetData = element;
      pset = ifcFile.byId(psetData["id"]);
      if ((key instanceof RegExp)) {
        for ([prop, propValue] of Object.entries<any>(psetData)) {
          if (new RegExp("^(?:" + key.source + ")", key.flags).exec(prop)) {
            if ((pset.isA("IfcPropertySet") && (propValue !== value))) {
              api_pset_edit_pset.editPset(ifcFile, pset, { properties: ({ [prop]: value }) });
            } else if ((pset.isA("IfcElementQuantity") && (propValue !== Number(value)))) {
              api_pset_edit_qto.editQto(ifcFile, pset, { properties: ({ [prop]: Number(value) }) });
            }
          }
        }
      } else if ((pset.isA("IfcPropertySet") && (((d: any, k: any) => (k in Object(d) ? d[k] : null))(psetData, key) !== value))) {
        function processPsetPropValue(pset: ifcopenshell.EntityInstance, prop: string, value: any): [boolean, any] {
          let enumValues: any, enumeration: any;
          if (!((typeof value === "string"))) {
            return [true, value];
          }
          const currentValue = (psetData[key] ?? null);
          if ((Object.hasOwn(psetData as object, key) && !((Array.isArray(currentValue))))) {
            return [true, value];
          }
          if ((Array.isArray(currentValue))) {
            enumValues = value.split(concat);
            if (((enumValues.length === currentValue.length) && ((a: ReadonlySet<any>, b: ReadonlySet<any>) => a.size === b.size && [...a].every((v) => b.has(v)))(new Set<any>(enumValues), new Set<any>(currentValue)))) {
              return [false, value];
            }
          }
          const template = util_pset.getTemplate(ifcFile.schemaIdentifier());
          const psetTemplate = template.getByName(pset.Name);
          if ((psetTemplate == null)) {
            return [true, value];
          }
          for (const propTemplate of psetTemplate.HasPropertyTemplates) {
            if ((propTemplate[2] !== prop)) {
              continue;
            }
            if ((propTemplate[4] !== "P_ENUMERATEDVALUE")) {
              return [true, value];
            }
            if (((enumeration = propTemplate[7]) == null)) {
              return [true, [value]];
            }
            const availableEnumValues = new Set<any>(Array.from<any>(enumeration[1]).map((v: any) => (v.wrappedValue)));
            if (availableEnumValues.has(value)) {
              return [true, [value]];
            }
            enumValues = value.split(concat);
            if (!(Array.from<any>(Array.from<any>(enumValues).map((v: any) => (availableEnumValues.has(v)))).every(Boolean))) {
              throw new Error(`Error setting pset enum property.
              Invalid enum values for property '${prop} in pset '${pset}': '${enumValues.join(", ")}'.
              Possible enum values for this property: ${Array.from<any>(availableEnumValues).join(", ")}.`);
            }
            return [true, enumValues];
          }
          return [true, value];
        }

        [shouldEdit, value] = processPsetPropValue(pset, key, value);
        if (!(shouldEdit)) {
          return null;
        }
        api_pset_edit_pset.editPset(ifcFile, pset, { properties: ({ [key]: value }) });
      } else if (pset.isA("IfcElementQuantity")) {
        try {
          value = Number(value);
          if ((((d: any, k: any) => (k in Object(d) ? d[k] : null))(psetData, key) !== value)) {
            api_pset_edit_qto.editQto(ifcFile, pset, { properties: ({ [key]: value }) });
          }
        } catch (error) {
          
        }
      }
      return null;
    } else if ((Array.isArray(element) || Array.isArray(element) || element instanceof Set)) {
      members = Array.from<any>(element);
      if (((typeof key === "string") && /^\p{N}+$/u.test(key))) {
        if ((Math.trunc(Number(key)) >= members.length)) {
          return null;
        }
        element = members[Math.trunc(Number(key))];
      } else {
        for (v of members) {
          setElementValue(ifcFile, v, keys.slice(i), value);
        }
        return null;
      }
    }
  }
  throw new Error(`Failed to set value '${value}' for element '${originalElement}' with query '${query}' (invalid or unsupported query).`);
}

export class FacetTransformer extends lark.Transformer {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  results!: Array<Set<ifcopenshell.EntityInstance>>;
  base_elements!: Set<ifcopenshell.EntityInstance> | null;
  elements!: Set<ifcopenshell.EntityInstance>;
  container_trees!: Map<ifcopenshell.EntityInstance, Array<ifcopenshell.EntityInstance>>;
  constructor(ifcFile: ifcopenshell.File, options: { elements?: Set<ifcopenshell.EntityInstance> | null; } = {}) {
    super();
    let { elements = null, } = options;
    this.file = ifcFile;
    this.results = [];
    if ((elements == null)) {
      this.base_elements = null;
      this.elements = new Set<any>();
    } else {
      this.base_elements = new Set<any>(elements);
      this.elements = new Set<any>();
    }
    this.has_additive_facet_in_current_list = false;
    this.container_trees = new Map<any, any>();
  }

  addDefaultElements(): any {
    if (this.has_additive_facet_in_current_list) {
      return null;
    }
    this.has_additive_facet_in_current_list = true;
    if ((this.base_elements?.size ?? 0) > 0) {
      this.base_elements.forEach((v: any) => this.elements.add(v));
    } else {
      this.file.byType("IfcProduct").forEach((v: any) => this.elements.add(v));
      this.file.byType("IfcTypeProduct").forEach((v: any) => this.elements.add(v));
    }
    return null;
  }

  getResults(): Set<ifcopenshell.EntityInstance> {
    let results: any;
    results = new Set<any>();
    for (const r of this.results) {
      Array.from<any>(r).forEach((v: any) => results.add(v));
    }
    return results;
  }

  facetList(args: Array<any>): any {
    if ((this.elements?.size ?? 0) > 0) {
      this.results.push(this.elements);
      this.elements = new Set<any>();
    }
    this.has_additive_facet_in_current_list = false;
    return null;
  }

  instance(args: Array<any>): any {
    this.has_additive_facet_in_current_list = true;
    if ((this.base_elements == null)) {
      if ((args[0].data === "globalid")) {
        try {
          this.elements.add(this.file.byGuid(args[0].children[0]));
        } catch (error) {
          
        }
      } else {
        try {
          this.elements.delete(this.file.byGuid(args[1].children[0]));
        } catch (error) {
          
        }
      }
    } else if ((args[0].data === "globalid")) {
      Array.from<any>(new Set<any>(Array.from<any>(this.base_elements).filter((e: any) => (("GlobalId" in Object(e) ? e["GlobalId"] : null) === args[0].children[0])))).forEach((v: any) => this.elements.add(v));
    } else {
      Array.from<any>(new Set<any>(Array.from<any>(this.base_elements).filter((e: any) => (("GlobalId" in Object(e) ? e["GlobalId"] : null) === args[1].children[0])))).forEach((v: any) => this.elements.delete(v));
    }
    return null;
  }

  entity(args: Array<any>): any {
    this.has_additive_facet_in_current_list = true;
    if ((this.base_elements == null)) {
      if ((args[0].data === "ifc_class")) {
        try {
          Array.from<any>(new Set<any>(this.file.byType(args[0].children[0]))).forEach((v: any) => this.elements.add(v));
        } catch (error) {
          
        }
      } else {
        try {
          Array.from<any>(new Set<any>(this.file.byType(args[1].children[0]))).forEach((v: any) => this.elements.delete(v));
        } catch (error) {
          
        }
      }
    } else if ((args[0].data === "ifc_class")) {
      Array.from<any>(new Set<any>(Array.from<any>(this.base_elements).filter((e: any) => e.isA(args[0].children[0])))).forEach((v: any) => this.elements.add(v));
    } else {
      Array.from<any>(new Set<any>(Array.from<any>(this.base_elements).filter((e: any) => e.isA(args[1].children[0])))).forEach((v: any) => this.elements.delete(v));
    }
    return null;
  }

  attribute(args: Array<any>): any {
    let comparison: any, elementValue: any, name: any, value: any;
    [name, comparison, value] = args;
    name = name.children[0];
    const filterFunction = (element: ifcopenshell.EntityInstance): boolean => {
      let elementValue: any;
      if ((name === "PredefinedType")) {
        elementValue = util_element.getPredefinedType(element);
      } else {
        elementValue = (name in Object(element) ? element[name] : null);
      }
      return this.compare(elementValue, comparison, value);
    };

    this.addDefaultElements();
    this.elements = new Set<any>(Array.from<any>(this.elements).filter(filterFunction));
    return null;
  }

  type(args: Array<any>): any {
    let comparison: any, elementType: any, value: any;
    [comparison, value] = args;
    const filterFunction = (element: ifcopenshell.EntityInstance): boolean => {
      const elementType = util_element.getType(element);
      return (this.compare(("Name" in Object(elementType) ? elementType["Name"] : null), comparison, value) || this.compare(("GlobalId" in Object(elementType) ? elementType["GlobalId"] : null), comparison, value));
    };

    this.addDefaultElements();
    this.elements = new Set<any>(Array.from<any>(this.elements).filter(filterFunction));
    return null;
  }

  material(args: Array<any>): any {
    let comparison: any, material: any, materials: any, result: any, value: any;
    [comparison, value] = args;
    const filterFunction = (element: ifcopenshell.EntityInstance): boolean => {
      const materials = util_element.getMaterials(element);
      let result = (materials.length > 0 ? false : null);
      for (const material of materials) {
        if (this.compare(material.Name, comparison, value)) {
          result = true;
        }
        if (this.compare(("Category" in Object(material) ? material["Category"] : null), comparison, value)) {
          result = true;
        }
      }
      if ((result != null)) {
        return ((comparison === "=") ? result : !(result));
      }
      return this.compare(null, comparison, value);
    };

    this.addDefaultElements();
    this.elements = new Set<any>(Array.from<any>(this.elements).filter(filterFunction));
    return null;
  }

  property(args: Array<any>): any {
    let comparison: any, elementProp: any, elementProps: any, elementPset: any, elementPsets: any, elementValue: any, prop: any, pset: any, value: any;
    [pset, prop, comparison, value] = args;
    const filterFunction = (element: ifcopenshell.EntityInstance): boolean => {
      let elementProp: any, elementProps: any, elementPset: any, elementValue: any;
      if (((typeof pset === "string") && (typeof prop === "string"))) {
        elementValue = util_element.getPset(element, pset, { prop });
        return this.compare(elementValue, comparison, value);
      } else if (((typeof pset === "string") && (prop instanceof RegExp))) {
        elementProps = ((t: any) => (Object.keys(t ?? {}).length > 0) ? t : ({  }))(util_element.getPset(element, pset));
        for ([elementProp, elementValue] of Object.entries<any>(elementProps)) {
          if (new RegExp("^(?:" + prop.source + ")", prop.flags).exec(elementProp)) {
            return this.compare(elementValue, comparison, value);
          }
        }
      } else if ((pset instanceof RegExp)) {
        const elementPsets = util_element.getPsets(element);
        for ([elementPset, elementProps] of Object.entries<any>(elementPsets)) {
          if (!(new RegExp("^(?:" + pset.source + ")", pset.flags).exec(elementPset))) {
            continue;
          }
          if ((typeof prop === "string")) {
            elementValue = ((d: any, k: any) => (k in Object(d) ? d[k] : null))(elementProps, prop);
            if ((elementValue != null)) {
              return this.compare(elementValue, comparison, value);
            }
          } else if ((prop instanceof RegExp)) {
            for ([elementProp, elementValue] of Object.entries<any>(elementProps)) {
              if (new RegExp("^(?:" + prop.source + ")", prop.flags).exec(elementProp)) {
                return this.compare(elementValue, comparison, value);
              }
            }
          }
        }
      }
      return this.compare(null, comparison, value);
    };

    this.addDefaultElements();
    this.elements = new Set<any>(Array.from<any>(this.elements).filter(filterFunction));
    return null;
  }

  classification(args: Array<any>): any {
    let comparison: any, reference: any, references: any, result: any, value: any;
    [comparison, value] = args;
    const filterFunction = (element: ifcopenshell.EntityInstance): boolean => {
      const references = util_classification.getReferences(element);
      let result = ((references?.size ?? 0) > 0 ? false : null);
      for (const reference of references) {
        if (this.compare(reference.Name, comparison, value)) {
          result = true;
        }
        if (this.compare(("Identification" in Object(reference) ? reference["Identification"] : ("ItemReference" in Object(reference) ? reference["ItemReference"] : null)), comparison, value)) {
          result = true;
        }
      }
      if ((result != null)) {
        return ((comparison === "=") ? result : !(result));
      }
      return this.compare(null, comparison, value);
    };

    this.addDefaultElements();
    this.elements = new Set<any>(Array.from<any>(this.elements).filter(filterFunction));
    return null;
  }

  location(args: Array<any>): any {
    let comparison: any, container: any, containers: any, result: any, value: any;
    [comparison, value] = args;
    const filterFunction = (element: ifcopenshell.EntityInstance): boolean => {
      let container = util_element.getContainer(element);
      if (!(container)) {
        container = util_element.getAggregate(element);
      }
      const containers = this.getContainerTree(container);
      let result = (containers.length > 0 ? false : null);
      for (container of containers) {
        if ((this.compare(container.Name, "=", value) || this.compare(container.GlobalId, "=", value))) {
          result = true;
        }
      }
      if ((result != null)) {
        return ((comparison === "=") ? result : !(result));
      }
      return this.compare(null, comparison, value);
    };

    this.addDefaultElements();
    this.elements = new Set<any>(Array.from<any>(this.elements).filter(filterFunction));
    return null;
  }

  group(args: Array<any>): any {
    let comparison: any, rel: any, result: any, value: any;
    [comparison, value] = args;
    const filterFunction = (element: ifcopenshell.EntityInstance): boolean => {
      let result = false;
      for (const rel of ("HasAssignments" in Object(element) ? element["HasAssignments"] : [])) {
        if ((rel.isA("IfcRelAssignsToGroup") && rel.RelatingGroup)) {
          if (this.compare(rel.RelatingGroup.Name, "=", value)) {
            result = true;
          } else if (this.compare(rel.RelatingGroup.GlobalId, "=", value)) {
            result = true;
          }
        }
      }
      return ((comparison === "=") ? result : !(result));
    };

    this.addDefaultElements();
    this.elements = new Set<any>(Array.from<any>(this.elements).filter(filterFunction));
    return null;
  }

  parent(args: Array<any>): any {
    let children: any, comparison: any, parent: any, rel: any, value: any;
    [comparison, value] = args;
    const parents = new Set<any>();
    for (rel of this.file.byType("IfcRelAggregates")) {
      parent = rel.RelatingObject;
      if ((parent && (this.compare(parent.Name, comparison, value) || this.compare(parent.GlobalId, comparison, value)))) {
        parents.add(parent);
      }
    }
    for (rel of this.file.byType("IfcRelContainedInSpatialStructure")) {
      parent = rel.RelatingStructure;
      if ((parent && (this.compare(parent.Name, comparison, value) || this.compare(parent.GlobalId, comparison, value)))) {
        parents.add(parent);
      }
    }
    for (rel of this.file.byType("IfcRelNests")) {
      parent = rel.RelatingObject;
      if ((parent && (this.compare(parent.Name, comparison, value) || this.compare(parent.GlobalId, comparison, value)))) {
        parents.add(parent);
      }
    }
    for (rel of this.file.byType("IfcRelVoidsElement")) {
      parent = rel.RelatingBuildingElement;
      if ((parent && (this.compare(parent.Name, comparison, value) || this.compare(parent.GlobalId, comparison, value)))) {
        parents.add(parent);
      }
    }
    for (rel of this.file.byType("IfcRelFillsElement")) {
      parent = rel.RelatingOpeningElement;
      if ((parent && (this.compare(parent.Name, comparison, value) || this.compare(parent.GlobalId, comparison, value)))) {
        parents.add(parent);
      }
    }
    children = new Set<any>();
    for (parent of parents) {
      Array.from<any>(new Set<any>(util_element.getDecomposition(parent))).forEach((v: any) => children.add(v));
    }
    const result = new Set<any>([...parents, ...children]);
    this.addDefaultElements();
    if ((comparison === "=")) {
      this.elements = ((other: Set<any>) => new Set<any>([...this.elements].filter((v: any) => other.has(v))))(new Set<any>(result));
    } else {
      Array.from<any>(result).forEach((v: any) => this.elements.delete(v));
    }
    return null;
  }

  query(args: Array<any>): any {
    let comparison: any, keys: any, value: any;
    [keys, comparison, value] = args;
    const filterFunction = (element: ifcopenshell.EntityInstance): boolean => {
      return this.compare(getElementValue(element, keys), comparison, value);
    };

    this.addDefaultElements();
    this.elements = new Set<any>(Array.from<any>(this.elements).filter(filterFunction));
    return null;
  }

  getContainerTree(container: ifcopenshell.EntityInstance): Array<ifcopenshell.EntityInstance> {
    let tree: any;
    tree = (this.container_trees.has(container) ? this.container_trees.get(container) : null);
    if (tree?.length > 0) {
      return tree;
    }
    tree = [];
    while (container) {
      if (container.isA("IfcProject")) {
        break;
      }
      tree.push(container);
      container = util_element.getAggregate(container);
    }
    for (const [i, item] of Array.from<any>(tree).entries()) {
      this.container_trees.set(item, tree.slice(i));
    }
    return tree;
  }

  comparison(args: Array<any>): any {
    let comparison: any, isNot: any;
    if ((args[0].data === "not")) {
      comparison = args[1].data;
      isNot = "!";
    } else {
      comparison = args[0].data;
      isNot = "";
    }
    return (isNot + ({ "equals": "=", "morethanequalto": ">=", "lessthanequalto": "<=", "morethan": ">", "lessthan": "<", "contains": "*=" })[comparison]);
  }

  keys(args: Array<any>): any {
    return this.value(args);
  }

  pset(args: Array<any>): any {
    return this.value(args);
  }

  prop(args: Array<any>): any {
    return this.value(args);
  }

  value(args: Array<any>): any {
    if ((args[0].data === "unquoted_string")) {
      return args[0].children[0];
    } else if ((args[0].data === "decimal_string")) {
      return args[0].children[0];
    } else if ((args[0].data === "quoted_string")) {
      return args[0].children[0].slice(1, (-1)).replaceAll("\\\"", "\"");
    } else if ((args[0].data === "regex_string")) {
      return new RegExp(args[0].children[0], "");
    } else if ((args[0].data === "special")) {
      if ((args[0].children[0].data === "null")) {
        return null;
      } else if ((args[0].children[0].data === "true")) {
        return true;
      } else if ((args[0].children[0].data === "false")) {
        return false;
      }
    }
    return null;
  }

  compare(elementValue: any, comparison: any, value: any): boolean {
    let operator: any, result: any;
    if ((Array.isArray(elementValue) || Array.isArray(elementValue))) {
      result = Array.from<any>(elementValue).map((ev: any) => (this.compare(ev, comparison.replace(/^[!]+/g, ""), value))).some(Boolean);
      if (comparison.startsWith("!")) {
        return !(result);
      }
      return result;
    } else if ((typeof value === "string")) {
      try {
        if (((typeof elementValue === "number" && Number.isInteger(elementValue)))) {
          value = Math.trunc(Number(value));
        } else if (((typeof elementValue === "number" && !Number.isInteger(elementValue)))) {
          value = Number(value);
        }
        if (((typeof elementValue === "number" && Number.isInteger(elementValue)) || typeof elementValue === "number")) {
          operator = comparison.replace(/^[!]+/g, "");
          if ((operator === ">=")) {
            result = (elementValue >= value);
          } else if ((operator === "<=")) {
            result = (elementValue <= value);
          } else if ((operator === ">")) {
            result = (elementValue > value);
          } else if ((operator === "<")) {
            result = (elementValue < value);
          } else {
            result = (elementValue === value);
          }
        } else if ((typeof elementValue === "string")) {
          operator = comparison.replace(/^[!]+/g, "");
          if ((operator === "*=")) {
            result = elementValue.includes(value);
          } else {
            result = (elementValue === value);
          }
        } else {
          result = (elementValue === value);
        }
      } catch (error) {
        result = false;
      }
    } else if ((value instanceof RegExp)) {
      result = ((elementValue != null) ? Boolean(new RegExp("^(?:" + value.source + ")", value.flags).exec(elementValue)) : false);
    } else if ([null, true, false].includes(value as any)) {
      result = (elementValue === value);
    } else {
      if (!(false)) throw new Error(String(value));
    }
    if (comparison.startsWith("!")) {
      return !(result);
    }
    return result;
  }

}
