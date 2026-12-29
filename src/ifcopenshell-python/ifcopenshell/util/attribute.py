# IfcOpenShell - IFC toolkit and geometry engine
# Copyright (C) 2021 Dion Moult <dion@thinkmoult.com>
#
# This file is part of IfcOpenShell.
#
# IfcOpenShell is free software: you can redistribute it and/or modify
# it under the terms of the GNU Lesser General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# IfcOpenShell is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Lesser General Public License for more details.
#
# You should have received a copy of the GNU Lesser General Public License
# along with IfcOpenShell.  If not, see <http://www.gnu.org/licenses/>.

from typing import Literal, Union

import ifcopenshell.ifcopenshell_wrapper as ifcopenshell_wrapper

PrimitiveType = Literal["entity", "string", "float", "integer", "boolean", "enum", "binary"]
ComplexPrimitiveType = Literal["list", "array", "set"]
PrimitiveTypeOutput = Union[
    PrimitiveType,
    tuple[ComplexPrimitiveType, "PrimitiveTypeOutput"],
    tuple[Literal["select"], tuple["PrimitiveTypeOutput", ...]],
    None,
]


def get_primitive_type(
    attribute_or_data_type: Union[ifcopenshell_wrapper.attribute, ifcopenshell_wrapper.parameter_type],
) -> PrimitiveTypeOutput:
    if isinstance(attribute_or_data_type, ifcopenshell_wrapper.attribute):
        return get_primitive_type(attribute_or_data_type.type_of_attribute())
    if named_type := attribute_or_data_type.as_named_type():
        return get_declaration_primitive_type(named_type.declared_type())
    if aggregation := attribute_or_data_type.as_aggregation_type():
        aggregation_type = aggregation.type_of_aggregation_string()
        element_type = get_primitive_type(aggregation.type_of_element())
        if aggregation_type == "bag":
            return element_type
        return (aggregation_type, element_type)
    return SIMPLE_PRIMITIVE_TYPES[attribute_or_data_type.as_simple_type().declared_type()]


SIMPLE_PRIMITIVE_TYPES: dict[str, PrimitiveType] = {
    "binary": "binary",
    "boolean": "boolean",
    "integer": "integer",
    "logical": "enum",
    "number": "integer",
    "real": "float",
    "string": "string",
}


def get_declaration_primitive_type(declaration: ifcopenshell_wrapper.declaration) -> PrimitiveTypeOutput:
    if type_declaration := declaration.as_type_declaration():
        return get_primitive_type(type_declaration.declared_type())
    if select_type := declaration.as_select_type():
        return ("select", tuple(get_declaration_primitive_type(d) for d in select_type.select_list()))
    if declaration.as_enumeration_type():
        return "enum"
    return "entity"


def get_enum_items(attribute: ifcopenshell_wrapper.attribute) -> tuple[str, ...]:
    named_type = attribute.type_of_attribute().as_named_type()
    assert named_type
    enumeration = named_type.declared_type().as_enumeration_type()
    assert enumeration
    return enumeration.enumeration_items()


def get_select_items(attribute: ifcopenshell_wrapper.attribute) -> tuple[ifcopenshell_wrapper.declaration, ...]:
    named_type = attribute.type_of_attribute().as_named_type()
    assert named_type
    select_type = named_type.declared_type().as_select_type()
    assert select_type
    return select_type.select_list()
