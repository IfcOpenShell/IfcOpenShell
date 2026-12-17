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

import re
from typing import Any, Optional, Union

import lark
import numpy as np

import ifcopenshell.api.geometry
import ifcopenshell.api.pset
import ifcopenshell.util
import ifcopenshell.util.attribute
import ifcopenshell.util.classification
import ifcopenshell.util.element
import ifcopenshell.util.geolocation
import ifcopenshell.util.placement
import ifcopenshell.util.pset
import ifcopenshell.util.schema
import ifcopenshell.util.shape
import ifcopenshell.util.shape_builder
import ifcopenshell.util.system
import ifcopenshell.util.unit

filter_elements_grammar = lark.Lark(
    """start: filter_group
    filter_group: facet_list ("+" facet_list)* "+"?
    facet_list: facet ("," facet)*

    facet: instance | entity | attribute | type | material | query | classification | location | property | group | parent

    instance: not? globalid
    globalid: GLOBALID
    entity: not? ifc_class
    attribute: attribute_name comparison value
    type: "type" comparison value
    material: "material" comparison value
    property: pset "." prop comparison value
    classification: "classification" comparison value
    location: "location" comparison value
    group: "group" comparison value
    parent: "parent" comparison value
    query: _QUERY keys comparison value

    pset: quoted_string | regex_string | unquoted_string
    prop: quoted_string | regex_string | unquoted_string
    keys: quoted_string | unquoted_string

    attribute_name: ATTRIBUTE_NAME | IFC_CLASS
    ifc_class: IFC_CLASS

    value: special | quoted_string | regex_string | decimal_string | unquoted_string
    // The LALR lexer gives one terminal for each word, so a word that is also a GlobalId, a class
    // or an attribute name is an unquoted string where the grammar expects one.
    unquoted_string: UNQUOTED | ATTRIBUTE_NAME | IFC_CLASS | GLOBALID
    decimal_string: SIGNED_DECIMAL

    // Terminals that match the same text are tried in the order of their priorities. A name ends
    // at a separator: , . = > < * ! + or white space. Terminals that start with _ are not in the tree.
    GLOBALID.5: /[0-3][a-zA-Z0-9_$]{21}(?![^,.=><*!\\s+])/
    IFC_CLASS.4: /Ifc\\w+(?![^,.=><*!\\s+])/
    ATTRIBUTE_NAME.3: /[A-Z]\\w+(?![^,.=><*!\\s+])/
    SIGNED_DECIMAL.2: /[+-]?(\\d+\\.\\d+|\\.\\d+)/
    UNQUOTED: /[^,.=><*!\\s]+/
    _QUERY.5: "query:"
    _SLASH.1: "/"
    regex_string: _SLASH /[^\\/]+/ _SLASH
    quoted_string: ESCAPED_STRING

    special: null | true | false

    comparison: not? equals | morethanequalto | lessthanequalto | morethan | lessthan | not? contains
    not: "!"
    equals: "="
    morethanequalto: ">="
    lessthanequalto: "<="
    morethan: ">"
    lessthan: "<"
    contains: "*="
    null: _NULL
    true: _TRUE
    false: _FALSE
    _NULL.6: /NULL(?![^,.=><*!\\s+])/
    _TRUE.6: /TRUE(?![^,.=><*!\\s+])/
    _FALSE.6: /FALSE(?![^,.=><*!\\s+])/

    // Embed common.lark for packaging
    DIGIT: "0".."9"
    HEXDIGIT: "a".."f"|"A".."F"|DIGIT
    INT: DIGIT+
    SIGNED_INT: ["+"|"-"] INT
    DECIMAL: INT "." INT? | "." INT
    _EXP: ("e"|"E") SIGNED_INT
    FLOAT: INT _EXP | DECIMAL _EXP?
    SIGNED_FLOAT: ["+"|"-"] FLOAT
    NUMBER: FLOAT | INT
    SIGNED_NUMBER: ["+"|"-"] NUMBER
    _STRING_INNER: /.*?/
    _STRING_ESC_INNER: _STRING_INNER /(?<!\\\\)(\\\\\\\\)*?/
    ESCAPED_STRING : "\\"" _STRING_ESC_INNER "\\""
    LCASE_LETTER: "a".."z"
    UCASE_LETTER: "A".."Z"
    LETTER: UCASE_LETTER | LCASE_LETTER
    WORD: LETTER+
    CNAME: ("_"|LETTER) ("_"|LETTER|DIGIT)*
    WS_INLINE: (" "|/\\t/)+
    WS: /[ \\t\\f\\r\\n]/+
    CR : /\\r/
    LF : /\\n/
    NEWLINE: (CR? LF)+
    COMMENT.7: "/*" /.*?/s "*/"

    %ignore WS // Disregard spaces in text
    %ignore COMMENT // Allow /* ... */ block comments to toggle parts of a query
""",
    parser="lalr",
)

get_element_grammar = lark.Lark(
    """start: keys

    keys: key ("." key)*
    key: quoted_string | regex_string | unquoted_string
    unquoted_string: /[^.=\\/\\s]+/
    regex_string: "/" /[^\\/]+/ "/"
    quoted_string: ESCAPED_STRING

    // Embed common.lark for packaging
    _STRING_INNER: /.*?/
    _STRING_ESC_INNER: _STRING_INNER /(?<!\\\\)(\\\\\\\\)*?/
    ESCAPED_STRING : "\\"" _STRING_ESC_INNER "\\""
    WS: /[ \\t\\f\\r\\n]/+

    %ignore WS // Disregard spaces in text
 """,
    parser="lalr",
)

format_grammar = lark.Lark(
    """start: expression

    ?expression: add_sub
    ?add_sub: mul_div
        | add_sub "+" mul_div   -> add
        | add_sub "-" mul_div   -> subtract
    ?mul_div: function
        | mul_div "*" function  -> multiply
        | mul_div "/" function  -> divide
    
    function: round | number | int | format_length | lower | upper | title | concat | substr | replace | sort | reverse | join | variable | ESCAPED_STRING | SIGNED_NUMBER | "(" expression ")"

    variable: "{{" query_path "}}"
    query_path: /[^}]+/

    round: "round(" expression "," NUMBER ")"
    number: "number(" expression ["," ESCAPED_STRING ["," ESCAPED_STRING]] ")"
    int: "int(" expression ")"
    format_length: metric_length | imperial_length
    metric_length: "metric_length(" expression "," NUMBER "," NUMBER ")"
    imperial_length: "imperial_length(" expression "," NUMBER ["," ESCAPED_STRING "," ESCAPED_STRING ["," boolean]] ")"
    lower: "lower(" expression ")"
    upper: "upper(" expression ")"
    title: "title(" expression ")"
    concat: "concat(" expression ("," expression)* ")"
    substr: "substr(" expression "," SIGNED_INT ["," SIGNED_INT] ")"
    replace: "replace(" expression "," expression "," expression ")"
    sort: "sort(" expression ")"
    reverse: "reverse(" expression ")"
    join: "join(" ESCAPED_STRING "," expression ")"
    boolean: TRUE | FALSE

    TRUE: "true" | "True" | "TRUE"
    FALSE: "false" | "False" | "FALSE"
    // Embed common.lark for packaging
    DIGIT: "0".."9"
    HEXDIGIT: "a".."f"|"A".."F"|DIGIT
    INT: DIGIT+
    SIGNED_INT: ["+"|"-"] INT
    DECIMAL: INT "." INT? | "." INT
    _EXP: ("e"|"E") SIGNED_INT
    FLOAT: INT _EXP | DECIMAL _EXP?
    SIGNED_FLOAT: ["+"|"-"] FLOAT
    NUMBER: FLOAT | INT
    SIGNED_NUMBER: ["+"|"-"] NUMBER
    _STRING_INNER: /.*?/
    _STRING_ESC_INNER: _STRING_INNER /(?<!\\\\)(\\\\\\\\)*?/
    ESCAPED_STRING : "\\"" _STRING_ESC_INNER "\\""
    LCASE_LETTER: "a".."z"
    UCASE_LETTER: "A".."Z"
    LETTER: UCASE_LETTER | LCASE_LETTER
    WORD: LETTER+
    CNAME: ("_"|LETTER) ("_"|LETTER|DIGIT)*
    WS_INLINE: (" "|/\\t/)+
    WS: /[ \\t\\f\\r\\n]/+
    CR : /\\r/
    LF : /\\n/
    NEWLINE: (CR? LF)+

    %ignore WS // Disregard spaces in text
""",
    parser="lalr",
)


class FormatTransformer(lark.Transformer):
    def __init__(self, element: Optional[ifcopenshell.entity_instance] = None):
        """Initialize transformer with optional element for variable substitution"""
        super().__init__()
        self.element = element

    def start(self, args: list[Any]):
        if isinstance(args[0], (list, tuple)):
            return ", ".join(args[0])
        return args[0]

    def expression(self, args: list[Any]):
        return args[0]

    def variable(self, args: list[Any]):
        """Handle variable substitution like {{z}} or {{Pset_Wall.FireRating}}"""
        if self.element:
            try:
                return get_element_value(self.element, args[0])
            except:
                pass

    def query_path(self, args: list[Any]):
        """Extract the query path from variable"""
        return str(args[0]).strip()

    def add(self, args: list[Any]):
        """Handle addition operation"""
        left, right = args
        try:
            left_val = float(left) if left != "None" and left is not None else 0.0
            right_val = float(right) if right != "None" and right is not None else 0.0
            result = left_val + right_val
            # Return integer if result has no decimal part
            if result % 1 == 0:
                return str(int(result))
            return str(result)
        except (ValueError, TypeError):
            # If can't convert to numbers, concatenate as strings
            return str(left) + str(right)

    def subtract(self, args: list[Any]):
        """Handle subtraction operation"""
        left, right = args
        left_val = float(left) if left != "None" and left is not None else 0.0
        right_val = float(right) if right != "None" and right is not None else 0.0
        result = left_val - right_val
        if result % 1 == 0:
            return str(int(result))
        return str(result)

    def multiply(self, args: list[Any]):
        """Handle multiplication operation"""
        left, right = args
        left_val = float(left) if left != "None" and left is not None else 0.0
        right_val = float(right) if right != "None" and right is not None else 0.0
        result = left_val * right_val
        if result % 1 == 0:
            return str(int(result))
        return str(result)

    def divide(self, args: list[Any]):
        """Handle division operation"""
        left, right = args
        left_val = float(left) if left != "None" and left is not None else 0.0
        right_val = float(right) if right != "None" and right is not None else 1.0
        if right_val == 0:
            return "inf"  # or raise an error, or return "0"
        result = left_val / right_val
        if result % 1 == 0:
            return str(int(result))
        return str(result)

    def function(self, args: list[Any]):
        return args[0]

    def ESCAPED_STRING(self, args: str):
        return args[1:-1].replace("\\", "")

    def NUMBER(self, args: str):
        return str(args)

    @staticmethod
    def text(value: Any) -> str:
        """The text of a value in the text functions: a missing value is "None"."""
        return "None" if value is None else str(value)

    def lower(self, args: list[Any]):
        return self.text(args[0]).lower()

    def upper(self, args: list[Any]):
        return self.text(args[0]).upper()

    def title(self, args: list[Any]):
        return self.text(args[0]).title()

    def concat(self, args: list[Any]):
        return "".join(self.text(arg) for arg in args)

    def substr(self, args: list[Any]):
        if len(args) == 3:
            if args[2] is None:
                return self.text(args[0])[int(args[1]) :]
            return self.text(args[0])[int(args[1]) : int(args[2])]
        elif len(args) == 2:
            return self.text(args[0])[int(args[1]) :]

    def replace(self, args: list[Any]):
        return self.text(args[0]).replace(self.text(args[1]), self.text(args[2]))

    def sort(self, args: list[list[str]]) -> list[str]:
        return sorted(args[0])

    def reverse(self, args: list[Any]):
        return list(reversed(args[0]))

    def join(self, args: list[Any]):
        return args[0].join(args[1])

    def boolean(self, args: list[Any]):
        if not args:
            return True
        token = args[0]
        if hasattr(token, "type"):
            return token.type == "TRUE"
        value = str(token).lower()
        if hasattr(token, "value"):
            value = str(token.value).lower()
        return value in ("true", "1", "yes")

    def round(self, args: list[Any]):
        try:
            value = float(0.0 if args[0] == "None" else args[0] or 0.0)
        except ValueError:
            # The value is not numeric (e.g. a text property, or a value with
            # a unit suffix like "12.5 m"). Rounding is meaningless here, so
            # return it unchanged instead of crashing the whole expression.
            return args[0]
        nearest = str(args[1])
        result = round(value / float(nearest)) * float(nearest)
        # As many decimal places as the step: a step of 0.10 gives 12.30, a step of 5 gives 15.
        places = 0 if float(nearest) % 1 == 0 else len(nearest.partition(".")[2])
        return f"{result:.{places}f}"

    def number(self, args: list[Union[str, int, float, None]]) -> str:
        arg_val = args[0]
        if isinstance(arg_val, str):
            arg_val = float(arg_val) if "." in arg_val else int(arg_val)
        if len(args) >= 3 and args[2]:
            return "{:,}".format(arg_val).replace(".", "*").replace(",", args[2]).replace("*", args[1])
        elif len(args) >= 2 and args[1]:
            return "{}".format(arg_val).replace(".", args[1])
        return "{:,}".format(arg_val)

    def format_length(self, args: list[Any]):
        return args[0]

    def metric_length(self, args: list[Any]):
        value, precision, decimal_places = args
        return ifcopenshell.util.unit.format_length(
            float(value), float(precision), int(decimal_places), unit_system="metric"
        )

    def imperial_length(self, args: list[Any]):
        args = list(filter(lambda x: x is not None, args))
        if len(args) == 2:
            input_unit, output_unit = "foot", "foot"
            value, precision = args
            suppress_zero_inches = True
        elif len(args) == 3:
            value, precision, suppress_zero_inches = args
            input_unit, output_unit = "foot", "foot"
        elif len(args) == 4:
            value, precision, input_unit, output_unit = args
            input_unit = "inch" if input_unit == "inch" else "foot"
            output_unit = "inch" if output_unit == "inch" else "foot"
            suppress_zero_inches = True
        else:
            value, precision, input_unit, output_unit, suppress_zero_inches = args
            input_unit = "inch" if input_unit == "inch" else "foot"
            output_unit = "inch" if output_unit == "inch" else "foot"

        return ifcopenshell.util.unit.format_length(
            float(value),
            int(precision),
            suppress_zero_inches=(suppress_zero_inches if suppress_zero_inches is not None else False),
            unit_system="imperial",
            input_unit=input_unit,
            output_unit=output_unit,
        )

    def int(self, args: list[str]) -> str:
        value = 0.0 if args[0] == "None" else args[0] or 0.0
        return str(int(float(value)))


class GetElementTransformer(lark.Transformer):
    def start(self, args: list[Any]):
        return args[0]

    def keys(self, args: list[Any]):
        return args

    def key(self, args: list[Any]):
        return args[0]

    def quoted_string(self, args: list[Any]):
        return str(args[0])

    def regex_string(self, args: list[Any]):
        return re.compile(args[0])

    def unquoted_string(self, args: list[Any]):
        return str(args[0])

    def ESCAPED_STRING(self, args: str):
        return args[1:-1].replace("\\", "")


def format(query: str, element: Optional[ifcopenshell.entity_instance] = None) -> str:
    """Format a query string with optional element context for variable substitution.

    :param query: Format query string (can include {{variable}} placeholders)
    :param element: Optional IFC element for variable substitution
    :return: Formatted string

    Example:
        format("{{z}} / 2", element)  # Substitutes element's z value
        format("imperial_length({{z}} / 2, 4)", element)  # Uses z in calculation
    """
    return FormatTransformer(element).transform(format_grammar.parse(query))


def get_element_value(element: ifcopenshell.entity_instance, query: str) -> Any:
    keys: list[Union[str, re.Pattern[str]]] = GetElementTransformer().transform(get_element_grammar.parse(query))
    return _get_element_value(element, keys)


def _get_element_value(element: ifcopenshell.entity_instance, keys: list[Union[str, re.Pattern[str]]]) -> Any:
    value: Any = element
    for key in keys:
        if value is None:
            return
        if key == "type":
            value = ifcopenshell.util.element.get_type(value)
        elif key in ("material", "mat"):
            value = ifcopenshell.util.element.get_material(value, should_skip_usage=True)
        elif key in ("materials", "mats"):
            value = ifcopenshell.util.element.get_materials(value)
        elif key == "profiles":
            value = ifcopenshell.util.shape.get_profiles(value)
        elif key == "styles":
            value = ifcopenshell.util.element.get_styles(value)
        elif key in ("item", "i"):
            if value.is_a("IfcMaterialLayerSet"):
                value = value.MaterialLayers
            elif value.is_a("IfcMaterialProfileSet"):
                value = value.MaterialProfiles
            elif value.is_a("IfcMaterialConstituentSet"):
                value = value.MaterialConstituents
        elif key == "container":
            value = ifcopenshell.util.element.get_container(value)
        elif key == "space":
            value = ifcopenshell.util.element.get_parent(value, ifc_class="IfcSpace")
        elif key == "storey":
            value = ifcopenshell.util.element.get_parent(value, ifc_class="IfcBuildingStorey")
        elif key == "building":
            value = ifcopenshell.util.element.get_parent(value, ifc_class="IfcBuilding")
        elif key == "site":
            value = ifcopenshell.util.element.get_parent(value, ifc_class="IfcSite")
        elif key == "parent":
            value = ifcopenshell.util.element.get_parent(value)
        elif key in ("types", "occurrences"):
            value = ifcopenshell.util.element.get_types(value)
        elif key == "count":
            if isinstance(value, (set, list, tuple)):
                counted: Union[set[Any], list[Any], tuple[Any, ...]] = value
                value = len(counted)
            else:
                value = 1
        elif key == "class":
            value = value.is_a()
        elif key == "predefined_type":
            value = ifcopenshell.util.element.get_predefined_type(value)
        elif key == "id":
            value = value.id()
        elif key == "classification":
            value = ifcopenshell.util.classification.get_references(value)
        elif key == "group":
            value = ifcopenshell.util.element.get_groups(value)
        elif key == "system":
            value = ifcopenshell.util.system.get_element_systems(value)
        elif key == "zone":
            value = ifcopenshell.util.system.get_element_zones(value)
        elif key in ("x", "y", "z", "easting", "northing", "elevation") and hasattr(value, "ObjectPlacement"):
            if getattr(value, "ObjectPlacement", None):
                matrix = ifcopenshell.util.placement.get_placement(value.ObjectPlacement)
                xyz = matrix[:, 3][:3]
                if key in ("x", "y", "z"):
                    value = xyz["xyz".index(key)]
                else:
                    enh = ifcopenshell.util.geolocation.auto_xyz2enh(element.file, xyz[0], xyz[1], xyz[2])
                    value = enh[("easting", "northing", "elevation").index(key)]
            else:
                value = None
        elif key in ("rotation_x", "rotation_y", "rotation_z") and hasattr(value, "ObjectPlacement"):
            if getattr(value, "ObjectPlacement", None):
                matrix = ifcopenshell.util.placement.get_placement(value.ObjectPlacement)
                euler = ifcopenshell.util.shape_builder.np_matrix_to_euler(matrix)
                value = float(np.degrees(euler[("rotation_x", "rotation_y", "rotation_z").index(key)]))
            else:
                value = None
        elif isinstance(value, ifcopenshell.entity_instance):
            entity: ifcopenshell.entity_instance = value
            if key == "Name" and entity.is_a("IfcMaterialLayerSet"):
                key = "LayerSetName"  # This oddity in the IFC spec is annoying so we account for it.

            attribute: Any = None  # Should we support regex attributes? Probably not for now.
            if isinstance(key, str):
                attribute = getattr(entity, key, None)

            if attribute is not None:
                value = attribute
            elif isinstance(key, re.Pattern):
                # Try to extract pset
                matching_psets: list[dict[str, Any]] = []
                for pset_name, pset in ifcopenshell.util.element.get_psets(entity).items():
                    if key.match(pset_name):
                        del pset["id"]
                        matching_psets.append(pset)
                value = matching_psets[0] if len(matching_psets) == 1 else (matching_psets or None)
            else:
                result: Optional[dict[str, Any]] = ifcopenshell.util.element.get_pset(entity, key)
                if result:
                    del result["id"]
                value = result
        elif isinstance(value, dict):  # Such as from the result of a prior get_pset
            mapping: dict[str, Any] = value
            if isinstance(key, re.Pattern):
                results: list[Any] = []
                for prop_name, prop_value in mapping.items():
                    if key.match(prop_name):
                        if isinstance(prop_value, (list, tuple)):
                            results.extend(prop_value)
                        else:
                            results.append(prop_value)
                value = results[0] if len(results) == 1 else (results or None)
            elif key in mapping:
                value = mapping[key]
            else:
                # A nested complex quantity/property (IfcPhysicalComplexQuantity /
                # IfcComplexProperty) is represented as a dict whose nested members
                # live under a "properties" sub-dict. Descend into it so that nested
                # values are reachable with the natural "Qto.Complex.Nested" path.
                subprops = mapping.get("properties")
                if isinstance(subprops, dict):
                    nested: dict[str, Any] = subprops
                    value = nested.get(key, None)
                else:
                    value = None
        elif isinstance(value, (list, tuple, set)):  # If we use regex
            items: list[Any] = list(value)
            if isinstance(key, str) and key.isnumeric():
                index = int(key)
                if index >= len(items):
                    return
                value = items[index]
            else:
                found: list[Any] = []
                for v in items:
                    subvalue = _get_element_value(v, [key])
                    if isinstance(subvalue, list):
                        found.extend(subvalue)
                    else:
                        found.append(subvalue)
                value = found
    return value


def filter_elements(
    ifc_file: ifcopenshell.file,
    query: str,
    elements: Optional[set[ifcopenshell.entity_instance]] = None,
    edit_in_place=False,
) -> set[ifcopenshell.entity_instance]:
    """
    Filter elements based on the provided `query`.

    :param ifc_file: The IFC file object
    :param query: Query to execute
    :param elements: Base set of IFC elements for the query. If not provided,
        all elements in the IFC are queried. If provided, the query will be
        applied to this set of elements, so the result will be a subset of
        elements.
    :param edit_in_place: If `True`, mutate the provided `elements` in place. Defaults to `False`
    :return: Set of filtered elements

    Example:

    .. code:: python

        # Select all the walls and slabs in the file.
        elements = ifcopenshell.util.selector.filter_elements(ifc_file, "IfcWall, IfcSlab")

        # Add doors to the elements too.
        elements = ifcopenshell.util.selector.filter_elements(ifc_file, "IfcDoor", elements)

        # Changed our mind, exclude the slabs.
        elements = ifcopenshell.util.selector.filter_elements(ifc_file, "! IfcSlab", elements)

        # {#1=IfcWall(...), #2=IfcDoor(...)}
        print(elements)
    """
    if not query:
        return elements or set()
    if elements and not edit_in_place:
        elements = elements.copy()
    transformer = FacetTransformer(ifc_file, elements)
    transformer.transform(filter_elements_grammar.parse(query))
    return transformer.get_results()


class SetElementValueException(Exception): ...


def set_element_value(
    ifc_file: ifcopenshell.file,
    element: Any,
    query: Union[str, list[str]],
    value: Any,
    *,
    concat: str = ", ",
) -> None:
    """Set element value based on the provided query.

    :param element: IFC element to change: an entity, a dict of a prior get_pset, a list of entities, or None.
    :param query: String query to identify the attribute to change.
    :param value: Value to set.
    :param concat: Concatenation symbol, used only to deserialize property
        set enum values from string values.
    """
    original_element = element
    keys: list[Union[str, re.Pattern[str]]]
    if isinstance(query, (list, tuple)):
        keys = list(query)
    else:
        keys = GetElementTransformer().transform(get_element_grammar.parse(query))

    for i, key in enumerate(keys):
        if element is None:
            return
        if key == "type":
            element = ifcopenshell.util.element.get_type(element)
        elif key in ("material", "mat"):
            element = ifcopenshell.util.element.get_material(element, should_skip_usage=True)
        elif key in ("materials", "mats"):
            element = ifcopenshell.util.element.get_materials(element)
        elif key == "styles":
            element = ifcopenshell.util.element.get_styles(element)
        elif key in ("item", "i"):
            if element.is_a("IfcMaterialLayerSet"):
                element = element.MaterialLayers
            elif element.is_a("IfcMaterialProfileSet"):
                element = element.MaterialProfiles
            elif element.is_a("IfcMaterialConstituentSet"):
                element = element.MaterialConstituents
        elif key == "container":
            element = ifcopenshell.util.element.get_container(element)
        elif key == "space":
            element = ifcopenshell.util.element.get_container(element, ifc_class="IfcSpace")
        elif key == "storey":
            element = ifcopenshell.util.element.get_container(element, ifc_class="IfcBuildingStorey")
        elif key == "building":
            element = ifcopenshell.util.element.get_container(element, ifc_class="IfcBuilding")
        elif key == "site":
            element = ifcopenshell.util.element.get_container(element, ifc_class="IfcSite")
        elif key == "parent":
            element = ifcopenshell.util.element.get_parent(element)
        elif key == "class":
            if element.is_a().lower() != value.lower():
                return ifcopenshell.util.schema.reassign_class(ifc_file, element, value)
            return
        elif key == "id":
            return
        elif key == "predefined_type":
            current_value = ifcopenshell.util.element.get_predefined_type(element)
            if current_value == value:
                return

            def set_predefined_type(
                element: ifcopenshell.entity_instance, value: Union[str, None], *, is_type: bool
            ) -> None:
                predefined_type = element.PredefinedType
                entity = element.declaration.as_entity()
                enum_attr = next(attr for attr in entity.attributes() if attr.name() == "PredefinedType")
                enum_items = ifcopenshell.util.attribute.get_enum_items(enum_attr)

                # USERDEFINED shouldn't occur here, if it does then it means
                # then it was artificially added and PredefinedType is actually unset.
                if value in (None, "NOTDEFINED", "USERDEFINED"):
                    element.PredefinedType = "NOTDEFINED"
                    setattr(element, "ElementType" if is_type else "ObjectType", None)
                elif value in enum_items:
                    if predefined_type == value:
                        return
                    element.PredefinedType = value
                    return

                # Value not in PredefinedType enum items.
                if predefined_type != "USERDEFINED":
                    element.PredefinedType = "USERDEFINED"
                setattr(element, "ElementType" if is_type else "ObjectType", value)
                return

            if element_type := ifcopenshell.util.element.get_type(element):
                set_predefined_type(element_type, value, is_type=True)
                return
            set_predefined_type(element, value, is_type=False)
            return
        elif key == "classification":
            element = ifcopenshell.util.classification.get_references(element)
        elif key in (
            "x",
            "y",
            "z",
            "easting",
            "northing",
            "elevation",
            "rotation_x",
            "rotation_y",
            "rotation_z",
        ) and hasattr(element, "ObjectPlacement"):
            # TODO: add support
            if key in ("easting", "northing", "elevation", "rotation_x", "rotation_y", "rotation_z"):
                return

            placement = element.ObjectPlacement
            if placement is None:
                matrix = np.eye(4)
            else:
                matrix = ifcopenshell.util.placement.get_placement(placement)

            # check if value is within tolerance to avoid api calls
            coord_i = "xyz".index(key)
            prev_value = matrix[coord_i][3]
            coordinate: Union[str, float, int, None] = value
            new_value = float(coordinate) if coordinate else 0.0
            if ifcopenshell.util.shape.is_x(new_value, prev_value):
                return

            matrix[coord_i][3] = new_value
            ifcopenshell.api.geometry.edit_object_placement(ifc_file, product=element, matrix=matrix, is_si=False)
            return
        elif isinstance(element, ifcopenshell.entity_instance):
            if key == "Name" and element.is_a("IfcMaterialLayerSet"):
                key = "LayerSetName"  # This oddity in the IFC spec is annoying so we account for it.

            if isinstance(key, str) and ((current_value := getattr(element, key, ...)) is not ...):
                # check if key is not last
                if len(keys) != i + 1:
                    element = current_value
                    continue

                if current_value == value:
                    return
                else:
                    # check if key is not last
                    try:
                        # Try our luck
                        return setattr(element, key, value)
                    except:
                        # Try to cast
                        data_type = ifcopenshell.util.attribute.get_primitive_type(
                            element.declaration.attribute_by_index(element.get_argument_index(key))
                        )
                        if data_type == "string":
                            value = str(value)
                        elif data_type == "float":
                            value = float(value)
                        elif data_type == "integer":
                            value = int(value)
                        elif data_type == "boolean":
                            flag: Union[str, float, int, bool, None] = value
                            if str(flag) in ("True", "true", "TRUE", "Yes", "1"):
                                value = True
                            elif str(flag) in ("False", "false", "FALSE", "No", "0"):
                                value = False
                            else:
                                value = bool(flag)
                        elif data_type == "entity":
                            value = ifc_file.by_guid(value)
                        if current_value == value:
                            return
                        return setattr(element, key, value)
            else:
                # Try to extract pset
                result: Any
                if isinstance(key, re.Pattern):
                    matching_psets: list[dict[str, Any]] = []
                    for pset_name, pset in ifcopenshell.util.element.get_psets(element).items():
                        if key.match(pset_name):
                            matching_psets.append(pset)
                    result = matching_psets[0] if len(matching_psets) == 1 else (matching_psets or None)
                else:
                    found_pset: Optional[dict[str, Any]] = ifcopenshell.util.element.get_pset(element, key)
                    result = found_pset
                    new_value: Union[str, float, int, bool, None] = value
                    if new_value and not found_pset and len(keys) == i + 2:  # The next key is the prop name
                        if "qto" in key.lower() or "quantity" in key.lower() or "quantities" in key.lower():
                            pset = ifcopenshell.api.pset.add_qto(ifc_file, product=element, name=key)
                        else:
                            pset = ifcopenshell.api.pset.add_pset(ifc_file, product=element, name=key)
                        result = {"id": pset.id()}

                element = result
        elif isinstance(element, dict):  # Such as from the result of a prior get_pset
            pset_data: dict[str, Any] = element
            pset = ifc_file.by_id(pset_data["id"])
            if isinstance(key, re.Pattern):
                for prop, prop_value in pset_data.items():
                    if key.match(prop):
                        if pset.is_a("IfcPropertySet") and prop_value != value:
                            ifcopenshell.api.pset.edit_pset(ifc_file, pset=pset, properties={prop: value})
                        elif pset.is_a("IfcElementQuantity") and prop_value != float(value):
                            ifcopenshell.api.pset.edit_qto(ifc_file, qto=pset, properties={prop: float(value)})
            elif pset.is_a("IfcPropertySet") and pset_data.get(key, None) != value:

                def process_pset_prop_value(
                    pset: ifcopenshell.entity_instance, prop: str, value: Any
                ) -> tuple[bool, Any]:
                    """Try to process value for edit_pset.

                    `edit_pset` is expecting a sequence of values
                    for enum properties, not just a string of some-symbol-separated values.

                    Return False and the value if the property can be skipped as it has the same value.
                    """
                    if not isinstance(value, str):
                        return True, value

                    # Check if previous value is a list as a fast way to identify enum properties.
                    current_value = pset_data.get(key)
                    if key in pset_data and not isinstance(current_value, list):
                        return True, value

                    if isinstance(current_value, list):
                        # Value won't change, safe to skip editing IFC.
                        enum_values: list[str] = value.split(concat)
                        if len(enum_values) == len(current_value) and set(enum_values) == set(current_value):
                            return False, value

                    template = ifcopenshell.util.pset.get_template(ifc_file.schema_identifier)
                    pset_template = template.get_by_name(pset.Name)
                    if pset_template is None:
                        return True, value
                    for prop_template in pset_template.HasPropertyTemplates:
                        # 2 IfcSimplePropertyTemplate.Name
                        if prop_template[2] != prop:
                            continue

                        # 4 IfcSimplePropertyTemplate.TemplateType
                        if prop_template[4] != "P_ENUMERATEDVALUE":
                            # Not a enum property.
                            return True, value

                        # 7 IfcSimplePropertyTemplate.Enumerators
                        if (enumeration := prop_template[7]) is None:
                            # Enum property but without enumerators,
                            # make it a sequence to keep it assignable as a enum.
                            return True, (value,)

                        # 1 IfcPropertyEnumeration.EnumerationValues
                        available_enum_values = {v.wrappedValue for v in enumeration[1]}
                        if value in available_enum_values:
                            # Valid enum item, just keep it a sequence.
                            return True, (value,)

                        # Taking a wild guess that it's `concat` separated list.
                        enum_values = value.split(concat)
                        if not all(v in available_enum_values for v in enum_values):
                            raise Exception(
                                "Error setting pset enum property.\n"
                                f"Invalid enum values for property '{prop} in pset '{pset}': '{', '.join(enum_values)}'.\n"
                                f"Possible enum values for this property: {', '.join(available_enum_values)}."
                            )
                        return True, enum_values

                    # Couldn't find property template for this prop - delegate decision to edit_pset.
                    return True, value

                should_edit, value = process_pset_prop_value(pset, key, value)
                if not should_edit:
                    return
                ifcopenshell.api.pset.edit_pset(ifc_file, pset=pset, properties={key: value})
            elif pset.is_a("IfcElementQuantity"):
                try:
                    value = float(value)
                    if pset_data.get(key, None) != value:
                        ifcopenshell.api.pset.edit_qto(ifc_file, qto=pset, properties={key: value})
                except:
                    pass
            return
        elif isinstance(element, (list, tuple, set)):  # If we use regex
            members: list[Any] = list(element)
            if isinstance(key, str) and key.isnumeric():
                if int(key) >= len(members):
                    return
                element = members[int(key)]
            else:
                for v in members:
                    set_element_value(ifc_file, v, keys[i:], value)
                return

    raise SetElementValueException(
        f"Failed to set value '{value}' for element '{original_element}' with query '{query}' (invalid or unsupported query)."
    )


class FacetTransformer(lark.Transformer):
    results: list[set[ifcopenshell.entity_instance]]
    base_elements: Optional[set[ifcopenshell.entity_instance]]
    elements: set[ifcopenshell.entity_instance]
    container_trees: dict[ifcopenshell.entity_instance, list[ifcopenshell.entity_instance]]

    def __init__(self, ifc_file: ifcopenshell.file, elements: Optional[set[ifcopenshell.entity_instance]] = None):
        self.file = ifc_file
        self.results = []
        if elements is None:
            self.base_elements = None
            self.elements = set()
        else:
            self.base_elements = elements.copy()
            self.elements = set()
        self.has_additive_facet_in_current_list = False
        self.container_trees = {}

    def add_default_elements(self):
        if self.has_additive_facet_in_current_list:
            return
        self.has_additive_facet_in_current_list = True
        if self.base_elements:
            self.elements.update(self.base_elements)
        else:
            self.elements.update(self.file.by_type("IfcProduct"))
            self.elements.update(self.file.by_type("IfcTypeProduct"))

    def get_results(self) -> set[ifcopenshell.entity_instance]:
        results: set[ifcopenshell.entity_instance] = set()
        for r in self.results:
            results |= r
        return results

    def facet_list(self, args: list[Any]):
        if self.elements:
            self.results.append(self.elements)
            self.elements = set()
        self.has_additive_facet_in_current_list = False

    def instance(self, args: list[Any]):
        self.has_additive_facet_in_current_list = True
        if self.base_elements is None:
            if args[0].data == "globalid":
                try:
                    self.elements.add(self.file.by_guid(args[0].children[0].value))
                except:
                    pass
            else:
                try:
                    self.elements.remove(self.file.by_guid(args[1].children[0].value))
                except:
                    pass
        else:
            if args[0].data == "globalid":
                self.elements |= {
                    e for e in self.base_elements if getattr(e, "GlobalId", None) == args[0].children[0].value
                }
            else:
                self.elements -= {
                    e for e in self.base_elements if getattr(e, "GlobalId", None) == args[1].children[0].value
                }

    def entity(self, args: list[Any]):
        self.has_additive_facet_in_current_list = True
        if self.base_elements is None:
            if args[0].data == "ifc_class":
                try:
                    self.elements |= set(self.file.by_type(args[0].children[0].value))
                except:
                    pass
            else:
                try:
                    self.elements -= set(self.file.by_type(args[1].children[0].value))
                except:
                    pass
        else:
            if args[0].data == "ifc_class":
                self.elements |= {e for e in self.base_elements if e.is_a(args[0].children[0].value)}
            else:
                self.elements -= {e for e in self.base_elements if e.is_a(args[1].children[0].value)}

    def attribute(self, args: list[Any]):
        name, comparison, value = args
        name = name.children[0].value

        def filter_function(element: ifcopenshell.entity_instance) -> bool:
            if name == "PredefinedType":
                element_value = ifcopenshell.util.element.get_predefined_type(element)
            else:
                element_value = getattr(element, name, None)
            return self.compare(element_value, comparison, value)

        self.add_default_elements()
        self.elements = set(filter(filter_function, self.elements))

    def type(self, args: list[Any]):
        comparison, value = args

        def filter_function(element: ifcopenshell.entity_instance) -> bool:
            element_type = ifcopenshell.util.element.get_type(element)
            return self.compare(getattr(element_type, "Name", None), comparison, value) or self.compare(
                getattr(element_type, "GlobalId", None), comparison, value
            )

        self.add_default_elements()
        self.elements = set(filter(filter_function, self.elements))

    def material(self, args: list[Any]):
        comparison, value = args

        def filter_function(element: ifcopenshell.entity_instance) -> bool:
            materials = ifcopenshell.util.element.get_materials(element)
            result = False if materials else None
            for material in materials:
                if self.compare(material.Name, comparison, value):
                    result = True
                if self.compare(getattr(material, "Category", None), comparison, value):
                    result = True
            if result is not None:
                return result if comparison == "=" else not result
            return self.compare(None, comparison, value)

        self.add_default_elements()
        self.elements = set(filter(filter_function, self.elements))

    def property(self, args: list[Any]):
        pset, prop, comparison, value = args

        def filter_function(element: ifcopenshell.entity_instance) -> bool:
            if isinstance(pset, str) and isinstance(prop, str):
                element_value = ifcopenshell.util.element.get_pset(element, pset, prop)
                return self.compare(element_value, comparison, value)
            elif isinstance(pset, str) and isinstance(prop, re.Pattern):
                element_props = ifcopenshell.util.element.get_pset(element, pset) or {}
                for element_prop, element_value in element_props.items():
                    if prop.match(element_prop):
                        return self.compare(element_value, comparison, value)
            elif isinstance(pset, re.Pattern):
                element_psets = ifcopenshell.util.element.get_psets(element)
                for element_pset, element_props in element_psets.items():
                    if not pset.match(element_pset):
                        continue
                    if isinstance(prop, str):
                        element_value = element_props.get(prop, None)
                        if element_value is not None:
                            return self.compare(element_value, comparison, value)
                    elif isinstance(prop, re.Pattern):
                        for element_prop, element_value in element_props.items():
                            if prop.match(element_prop):
                                return self.compare(element_value, comparison, value)
            return self.compare(None, comparison, value)

        self.add_default_elements()
        self.elements = set(filter(filter_function, self.elements))

    def classification(self, args: list[Any]):
        comparison, value = args

        def filter_function(element: ifcopenshell.entity_instance) -> bool:
            references = ifcopenshell.util.classification.get_references(element)
            result = False if references else None
            for reference in references:
                if self.compare(reference.Name, comparison, value):
                    result = True
                if self.compare(
                    getattr(reference, "Identification", getattr(reference, "ItemReference", None)), comparison, value
                ):
                    result = True
            if result is not None:
                return result if comparison == "=" else not result
            return self.compare(None, comparison, value)

        self.add_default_elements()
        self.elements = set(filter(filter_function, self.elements))

    def location(self, args: list[Any]):
        comparison, value = args

        def filter_function(element: ifcopenshell.entity_instance) -> bool:
            container = ifcopenshell.util.element.get_container(element)
            if not container:
                container = ifcopenshell.util.element.get_aggregate(element)
            containers = self.get_container_tree(container)
            result = False if containers else None
            for container in containers:
                if self.compare(container.Name, "=", value) or self.compare(container.GlobalId, "=", value):
                    result = True
            if result is not None:
                return result if comparison == "=" else not result
            return self.compare(None, comparison, value)

        self.add_default_elements()
        self.elements = set(filter(filter_function, self.elements))

    def group(self, args: list[Any]):
        comparison, value = args

        def filter_function(element: ifcopenshell.entity_instance) -> bool:
            result = False
            for rel in getattr(element, "HasAssignments", []):
                if rel.is_a("IfcRelAssignsToGroup") and rel.RelatingGroup:
                    if self.compare(rel.RelatingGroup.Name, "=", value):
                        result = True
                    elif self.compare(rel.RelatingGroup.GlobalId, "=", value):
                        result = True
            return result if comparison == "=" else not result

        self.add_default_elements()
        self.elements = set(filter(filter_function, self.elements))

    def parent(self, args: list[Any]):
        comparison, value = args

        parents = set()
        for rel in self.file.by_type("IfcRelAggregates"):
            parent = rel.RelatingObject
            if parent and (
                self.compare(parent.Name, comparison, value) or self.compare(parent.GlobalId, comparison, value)
            ):
                parents.add(parent)

        for rel in self.file.by_type("IfcRelContainedInSpatialStructure"):
            parent = rel.RelatingStructure
            if parent and (
                self.compare(parent.Name, comparison, value) or self.compare(parent.GlobalId, comparison, value)
            ):
                parents.add(parent)

        for rel in self.file.by_type("IfcRelNests"):
            parent = rel.RelatingObject
            if parent and (
                self.compare(parent.Name, comparison, value) or self.compare(parent.GlobalId, comparison, value)
            ):
                parents.add(parent)

        for rel in self.file.by_type("IfcRelVoidsElement"):
            parent = rel.RelatingBuildingElement
            if parent and (
                self.compare(parent.Name, comparison, value) or self.compare(parent.GlobalId, comparison, value)
            ):
                parents.add(parent)

        for rel in self.file.by_type("IfcRelFillsElement"):
            parent = rel.RelatingOpeningElement
            if parent and (
                self.compare(parent.Name, comparison, value) or self.compare(parent.GlobalId, comparison, value)
            ):
                parents.add(parent)

        # Get all children of the matched parents
        children: set[ifcopenshell.entity_instance] = set()
        for parent in parents:
            children |= set(ifcopenshell.util.element.get_decomposition(parent))

        # Combine parents and children into a single result set
        result = parents | children

        self.add_default_elements()
        if comparison == "=":
            self.elements = self.elements & result
        else:
            self.elements -= result

    def query(self, args: list[Any]):
        keys, comparison, value = args

        def filter_function(element: ifcopenshell.entity_instance) -> bool:
            return self.compare(get_element_value(element, keys), comparison, value)

        self.add_default_elements()
        self.elements = set(filter(filter_function, self.elements))

    def get_container_tree(self, container: ifcopenshell.entity_instance) -> list[ifcopenshell.entity_instance]:
        tree: Union[list[ifcopenshell.entity_instance], None]
        tree = self.container_trees.get(container, None)
        if tree:
            return tree

        tree = []

        while container:
            if container.is_a("IfcProject"):
                break
            tree.append(container)
            container = ifcopenshell.util.element.get_aggregate(container)

        # Each container of the tree starts its own tree.
        for i, item in enumerate(tree):
            self.container_trees[item] = tree[i:]
        return tree

    def comparison(self, args: list[Any]):
        if args[0].data == "not":
            comparison = args[1].data
            is_not = "!"
        else:
            comparison = args[0].data
            is_not = ""

        return (
            is_not
            + {
                "equals": "=",
                "morethanequalto": ">=",
                "lessthanequalto": "<=",
                "morethan": ">",
                "lessthan": "<",
                "contains": "*=",
            }[comparison]
        )

    def keys(self, args: list[Any]):
        return self.value(args)

    def pset(self, args: list[Any]):
        return self.value(args)

    def prop(self, args: list[Any]):
        return self.value(args)

    def value(self, args: list[Any]):
        if args[0].data == "unquoted_string":
            return args[0].children[0].value
        elif args[0].data == "decimal_string":
            return args[0].children[0].value
        elif args[0].data == "quoted_string":
            return args[0].children[0].value[1:-1].replace('\\"', '"')
        elif args[0].data == "regex_string":
            return re.compile(args[0].children[0].value)
        elif args[0].data == "special":
            if args[0].children[0].data == "null":
                return None
            elif args[0].children[0].data == "true":
                return True
            elif args[0].children[0].data == "false":
                return False

    def compare(self, element_value, comparison, value) -> bool:
        if isinstance(element_value, (list, tuple)):
            # Match if any item does, negating the aggregate rather than each
            # item, so that e.g. != means "no item equals" and stays the
            # complement of = (#8129).
            result = any(self.compare(ev, comparison.lstrip("!"), value) for ev in element_value)
            if comparison.startswith("!"):
                return not result
            return result
        elif isinstance(value, str):
            try:
                if isinstance(element_value, int):
                    value = int(value)
                elif isinstance(element_value, float):
                    value = float(value)

                if isinstance(element_value, (int, float)):
                    operator = comparison.lstrip("!")
                    if operator == ">=":
                        result = element_value >= value
                    elif operator == "<=":
                        result = element_value <= value
                    elif operator == ">":
                        result = element_value > value
                    elif operator == "<":
                        result = element_value < value
                    else:
                        result = element_value == value  # Tolerance?
                elif isinstance(element_value, str):
                    operator = comparison.lstrip("!")
                    if operator == "*=":
                        result = value in element_value
                    else:
                        result = element_value == value
                else:
                    result = element_value == value
            except:
                # Potentially they are trying to compare a value which cannot
                # be legally casted to the element_value, or cannot use the
                # `in` or more / less than comparison operators.
                result = False
        elif isinstance(value, re.Pattern):
            result = bool(value.match(element_value)) if element_value is not None else False
        elif value in (None, True, False):
            result = element_value is value
        else:
            assert False, value

        if comparison.startswith("!"):
            return not result
        return result
