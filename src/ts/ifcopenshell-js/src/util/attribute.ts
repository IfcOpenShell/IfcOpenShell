// Transpiled from src/ifcopenshell-python/ifcopenshell/util/attribute.py by src/transpiler.

import * as ifcopenshell from "../index.js";

export type PrimitiveType = "entity" | "string" | "float" | "integer" | "boolean" | "enum" | "binary";

export type ComplexPrimitiveType = "list" | "array" | "set";

export type PrimitiveTypeOutput = PrimitiveType | [ComplexPrimitiveType, PrimitiveTypeOutput] | ["select", Array<PrimitiveTypeOutput>] | null;

export function getPrimitiveType(attributeOrDataType: any): PrimitiveTypeOutput {
  let aggregation: any, namedType: any;
  if ((attributeOrDataType instanceof ifcopenshell.ifcopenshell.IfcOpenShellAttribute)) {
    return getPrimitiveType(attributeOrDataType.typeOfAttribute());
  }
  if ((namedType = attributeOrDataType.asNamedType())) {
    return getDeclarationPrimitiveType(namedType.declaredType());
  }
  if ((aggregation = attributeOrDataType.asAggregationType())) {
    const aggregationType = aggregation.asAggregationType().typeOfAggregationString();
    const elementType = getPrimitiveType(aggregation.asAggregationType().typeOfElement());
    if ((aggregationType === "bag")) {
      return elementType;
    }
    return [aggregationType, elementType];
  }
  return SIMPLE_PRIMITIVE_TYPES[attributeOrDataType.asSimpleType()!.kind().toLowerCase()];
}

export const SIMPLE_PRIMITIVE_TYPES: { [key: string]: PrimitiveType } = ({ "binary": "binary", "boolean": "boolean", "integer": "integer", "logical": "enum", "number": "integer", "real": "float", "string": "string" });

export function getDeclarationPrimitiveType(declaration: any): PrimitiveTypeOutput {
  let selectType: any, typeDeclaration: any;
  if ((typeDeclaration = declaration.asTypeDeclaration())) {
    return getPrimitiveType(typeDeclaration.declaredType());
  }
  if ((selectType = declaration.asSelectType())) {
    return ["select", (Array.from<any>(Array.from<any>(selectType.asSelectType().selectList()).map((d: any) => (getDeclarationPrimitiveType(d)))) as any)];
  }
  if (declaration.asEnumerationType()) {
    return "enum";
  }
  return "entity";
}

export function getEnumItems(attribute: any): Array<string> {
  const namedType: any = attribute.typeOfAttribute().asNamedType();
  if (!(namedType)) throw new Error("AssertionError: named_type");
  const enumeration = namedType.declaredType().asEnumerationType();
  if (!(enumeration)) throw new Error("AssertionError: enumeration");
  return enumeration.asEnumerationType().enumerationItems();
}

export function getSelectItems(attribute: any): Array<any> {
  const namedType: any = attribute.typeOfAttribute().asNamedType();
  if (!(namedType)) throw new Error("AssertionError: named_type");
  const selectType = namedType.declaredType().asSelectType();
  if (!(selectType)) throw new Error("AssertionError: select_type");
  return selectType.asSelectType().selectList();
}
