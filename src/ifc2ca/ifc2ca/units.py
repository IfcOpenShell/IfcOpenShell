# Ifc2CA - IFC Code_Aster utility
# Copyright (C) 2026 Ioannis P. Christovasilis <ipc@aethereng.com>
#
# This file is part of Ifc2CA.
#
# Ifc2CA is free software: you can redistribute it and/or modify
# it under the terms of the GNU Lesser General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# Ifc2CA is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Lesser General Public License for more details.
#
# You should have received a copy of the GNU Lesser General Public License
# along with Ifc2CA.  If not, see <http://www.gnu.org/licenses/>.

# This file was generated with the assistance of an AI coding tool.

"""The units of an IFC file. ifc2ca reads every value in SI units (metre, kilogram, second, newton, radian and the
units made of them, such as the pascal), so that the mesh, the command file and Code_Aster work in SI whatever units
the file uses. Results go back in the file's own units: into the IFC file, and into CSV and JSON.

A value is in the unit its property states, if it states one; otherwise in the unit the project assigns to its kind
of quantity (its measure type, such as IfcForceMeasure for a force) in its IfcUnitAssignment; otherwise in SI, as
IfcOpenShell reads it (ifcopenshell.util.unit.calculate_unit_scale)."""

from __future__ import annotations

import math

import ifcopenshell
import ifcopenshell.util.element
import ifcopenshell.util.unit

# The SI unit of each kind of quantity ifc2ca reads or writes: the unit of a value whose kind the file assigns no unit.
SI_SYMBOLS = {
    "LENGTHUNIT": "m",
    "AREAUNIT": "m2",
    "VOLUMEUNIT": "m3",
    "MASSUNIT": "kg",
    "PLANEANGLEUNIT": "rad",
    "FORCEUNIT": "N",
    "TORQUEUNIT": "N.m",
    "LINEARFORCEUNIT": "N/m",
    "LINEARMOMENTUNIT": "N.m/m",
    "PLANARFORCEUNIT": "N/m2",
    "PRESSUREUNIT": "Pa",
    "MODULUSOFELASTICITYUNIT": "Pa",
    "SHEARMODULUSUNIT": "Pa",
    "MASSDENSITYUNIT": "kg/m3",
    "MOMENTOFINERTIAUNIT": "m4",
    "SECTIONMODULUSUNIT": "m3",
    "WARPINGCONSTANTUNIT": "m6",
    "WARPINGMOMENTUNIT": "N.m2",
    "LINEARSTIFFNESSUNIT": "N/m",
    "ROTATIONALSTIFFNESSUNIT": "N.m/rad",
    "MODULUSOFLINEARSUBGRADEREACTIONUNIT": "N/m2",
    "MODULUSOFROTATIONALSUBGRADEREACTIONUNIT": "N.m/(m.rad)",
    "MODULUSOFSUBGRADEREACTIONUNIT": "N/m3",
}

# The kinds of quantity whose unit decides whether a value read in SI, as the file assigns its kind no unit, may have
# been meant in the file's other units (Units.unassigned_note).
BASE_UNITS = ("LENGTHUNIT", "FORCEUNIT", "MASSUNIT", "PLANEANGLEUNIT")

# The kind of quantity of each result column (results.py), by its name after any prefix such as "applied_".
COLUMN_UNITS = {
    **dict.fromkeys(("x", "y", "z", "s", "u", "v", "DX", "DY", "DZ"), "LENGTHUNIT"),
    **dict.fromkeys(("DRX", "DRY", "DRZ"), "PLANEANGLEUNIT"),
    **dict.fromkeys(("FX", "FY", "FZ", "N", "VY", "VZ"), "FORCEUNIT"),
    **dict.fromkeys(("MX", "MY", "MZ", "MT", "MFY", "MFZ"), "TORQUEUNIT"),
    **dict.fromkeys(("NXX", "NYY", "NXY", "QX", "QY"), "LINEARFORCEUNIT"),
    **dict.fromkeys(("MXX", "MYY", "MXY"), "LINEARMOMENTUNIT"),
}

# The SI unit of each kind of result, as Units.assign_written adds it to a file that assigns its kind no unit: the
# name of an SI unit, or the elements of a derived unit made of the units of other kinds.
_SI_RESULT_UNITS = {
    "LENGTHUNIT": "METRE",
    "PLANEANGLEUNIT": "RADIAN",
    "FORCEUNIT": "NEWTON",
    "TORQUEUNIT": (("FORCEUNIT", 1), ("LENGTHUNIT", 1)),
    "LINEARFORCEUNIT": (("FORCEUNIT", 1), ("LENGTHUNIT", -1)),
    "LINEARMOMENTUNIT": (("FORCEUNIT", 1), ("LENGTHUNIT", 1), ("LENGTHUNIT", -1)),
}

_SI_NAMES = {
    "METRE": "m",
    "SQUARE_METRE": "m2",
    "CUBIC_METRE": "m3",
    "GRAM": "g",
    "SECOND": "s",
    "NEWTON": "N",
    "PASCAL": "Pa",
    "RADIAN": "rad",
    "JOULE": "J",
    "WATT": "W",
    "KELVIN": "K",
}
_PREFIX_SYMBOLS = {
    "EXA": "E",
    "PETA": "P",
    "TERA": "T",
    "GIGA": "G",
    "MEGA": "M",
    "KILO": "k",
    "HECTO": "h",
    "DECA": "da",
    "DECI": "d",
    "CENTI": "c",
    "MILLI": "m",
    "MICRO": "u",
    "NANO": "n",
    "PICO": "p",
    "FEMTO": "f",
    "ATTO": "a",
}


def unit_scale(unit: ifcopenshell.entity_instance) -> float:
    """The factor that takes a value in this unit to SI. A prefix scales the base unit and is raised with it: a square
    millimetre is 1e-6 square metres. Mass is in kilograms, where IfcOpenShell's own factors give grams."""
    if unit.is_a("IfcDerivedUnit"):
        return math.prod(unit_scale(element.Unit) ** element.Exponent for element in unit.Elements)
    scale = 1.0
    while unit.is_a("IfcConversionBasedUnit"):
        scale *= float(unit.ConversionFactor.ValueComponent.wrappedValue)
        unit = unit.ConversionFactor.UnitComponent
        if unit.is_a("IfcDerivedUnit"):
            return scale * unit_scale(unit)
    if unit.is_a("IfcSIUnit"):
        name = unit.Name.replace("METER", "METRE")
        power = {"SQUARE_METRE": 2, "CUBIC_METRE": 3}.get(name, 1)
        scale *= ifcopenshell.util.unit.get_prefix_multiplier(unit.Prefix) ** power
        if name == "GRAM":
            scale *= 1e-3
    return scale


def unit_symbol(unit: ifcopenshell.entity_instance) -> str:
    """The symbol of a unit, such as mm, kN.m or kN/m2."""
    if unit.is_a("IfcDerivedUnit"):
        numerator, denominator = [], []
        for element in unit.Elements:
            power = abs(element.Exponent)
            symbol = unit_symbol(element.Unit) + (str(power) if power != 1 else "")
            (numerator if element.Exponent > 0 else denominator).append(symbol)
        return (".".join(numerator) or "1") + ("/" + ".".join(denominator) if denominator else "")
    if unit.is_a("IfcSIUnit"):
        name = unit.Name.replace("METER", "METRE")
        return _PREFIX_SYMBOLS.get(unit.Prefix, "") + _SI_NAMES.get(name, name.lower())
    name = getattr(unit, "Name", None) or "?"
    return getattr(ifcopenshell.util.unit, "unit_symbols", {}).get(name, name)


def column_unit(column: str) -> str | None:
    """The kind of quantity of a result column, such as LENGTHUNIT for DX; None for a column without one."""
    return COLUMN_UNITS.get(column.rsplit("_", 1)[-1])


def _times(value: float, factor: float) -> float:
    """A value times a factor. A factor that is a negative power of ten divides by its inverse, so that 2300 mm is
    read as 2.3 m, the float of the same model typed in metres, where multiplying by 0.001 can miss it."""
    power = round(math.log10(factor))
    if power < 0 and math.isclose(factor, 10.0**power, rel_tol=1e-12):
        return value / 10.0**-power
    return value * factor


def _scaled(value, factor: float):
    """A float times the factor; each item of a list or tuple likewise; anything else as it is."""
    if isinstance(value, float):
        return _times(value, factor)
    if isinstance(value, (list, tuple)):
        return type(value)(_scaled(v, factor) for v in value)
    return value


def _measure(kind) -> str | None:
    """The measure type, such as IfcLengthMeasure, of an attribute's type, through any lists; None for another
    type."""
    while (aggregate := kind.as_aggregation_type()) is not None:
        kind = aggregate.type_of_element()
    named = kind.as_named_type()
    if named is None:
        return None
    declared = named.declared_type()
    return declared.name() if declared.as_type_declaration() is not None else None


class Units:
    """The units of an IFC file: the factors that take its values to SI, and its results back to its units."""

    def __init__(self, ifc_file: ifcopenshell.file):
        self.file = ifc_file
        # The unit the project assigns to each kind of quantity.
        self.assigned: dict[str, ifcopenshell.entity_instance] = {}
        projects = ifc_file.by_type("IfcProject")
        assignment = projects[0].UnitsInContext if projects else None
        for unit in (assignment.Units if assignment else None) or ():
            kind = getattr(unit, "UnitType", None)
            if kind and kind != "USERDEFINED":
                self.assigned.setdefault(kind, unit)
        # The kinds of quantity of values read in SI because the file assigns them no unit.
        self.unassigned: set[str] = set()
        # The kinds of quantity of values written in the file's units.
        self.written: set[str] = set()
        self._measures: dict[str, dict[str, str]] = {}

    def scale(self, kind: str) -> float:
        """The factor that takes a value of this kind of quantity, such as LENGTHUNIT, in the file's unit to SI."""
        unit = self.assigned.get(kind)
        return 1.0 if unit is None else unit_scale(unit)

    def symbol(self, kind: str) -> str:
        """The symbol of the file's unit of this kind of quantity, or of the SI unit where it assigns none."""
        unit = self.assigned.get(kind)
        return SI_SYMBOLS.get(kind, "") if unit is None else unit_symbol(unit)

    def read(self, value, kind: str, unit: ifcopenshell.entity_instance | None = None):
        """A value of this kind of quantity in SI: from the unit given, else the file's unit of its kind, else as it
        is. Lists and tuples are read item by item, and what is not a float is left as it is."""
        if unit is None:
            unit = self.assigned.get(kind)
            if unit is None and kind in SI_SYMBOLS and value is not None:
                self.unassigned.add(kind)
        return _scaled(value, 1.0 if unit is None else unit_scale(unit))

    def measure(self, value, measure: str, unit: ifcopenshell.entity_instance | None = None):
        """A value of a measure type, such as IfcForceMeasure, in SI."""
        return self.read(value, ifcopenshell.util.unit.get_measure_unit_type(measure), unit)

    def write(self, value, kind: str):
        """A value of this kind of quantity in SI, in the file's unit of its kind."""
        self.written.add(kind)
        return _scaled(value, 1.0 / self.scale(kind))

    def assign_written(self) -> list[str]:
        """Assign the SI unit of each kind of result written in SI, as the file assigns its kind no unit, in the
        project's IfcUnitAssignment, so that the file states the units of the results it holds. A file that assigns
        its kind no unit is read in that SI unit too, so its other values keep their meaning. Returns the kinds
        assigned."""
        kinds = [kind for kind in _SI_RESULT_UNITS if kind in self.written and kind not in self.assigned]
        projects = self.file.by_type("IfcProject")
        if not kinds or not projects:
            return []
        f = self.file

        def si(kind):
            return f.create_entity("IfcSIUnit", UnitType=kind, Name=_SI_RESULT_UNITS[kind])

        for kind in kinds:
            unit = _SI_RESULT_UNITS[kind]
            if not isinstance(unit, str):
                elements = [f.create_entity("IfcDerivedUnitElement", Unit=si(k), Exponent=e) for k, e in unit]
                unit = f.create_entity("IfcDerivedUnit", Elements=elements, UnitType=kind)
            else:
                unit = si(kind)
            self.assigned[kind] = unit
        if projects[0].UnitsInContext is None:
            projects[0].UnitsInContext = f.create_entity("IfcUnitAssignment", Units=[])
        assignment = projects[0].UnitsInContext
        assignment.Units = list(assignment.Units or ()) + [self.assigned[kind] for kind in kinds]
        return kinds

    def shown(self, value: float, kind: str) -> str:
        """A value in SI as a message shows it: in the file's unit, with its symbol."""
        return f"{self.write(float(value), kind):g} {self.symbol(kind)}"

    def _measures_of(self, entity: ifcopenshell.entity_instance) -> dict[str, str]:
        """The measure type of each attribute of the entity's class that holds a measure, by attribute name."""
        name = entity.is_a()
        if name not in self._measures:
            schema = ifcopenshell.ifcopenshell_wrapper.schema_by_name(
                getattr(self.file, "schema_identifier", None) or self.file.schema
            )
            declaration = schema.declaration_by_name(name).as_entity()
            self._measures[name] = {
                attribute.name(): measure
                for attribute in declaration.all_attributes()
                if (measure := _measure(attribute.type_of_attribute())) is not None
            }
        return self._measures[name]

    def _value(self, value: ifcopenshell.entity_instance):
        """A measure given in a select, such as a stiffness that may also be True, as its value in SI."""
        return self.measure(value.wrappedValue, value.is_a())

    def attribute(self, entity: ifcopenshell.entity_instance, name: str):
        """An attribute of an entity in SI, by the measure type the schema gives it; None where it is unset."""
        value = getattr(entity, name)
        if isinstance(value, ifcopenshell.entity_instance) and hasattr(value, "wrappedValue"):
            return self._value(value)
        measure = self._measures_of(entity).get(name)
        return value if measure is None else self.measure(value, measure)

    def attributes(self, entity: ifcopenshell.entity_instance) -> dict:
        """entity.get_info(), with the value of every attribute that holds a measure in SI."""
        data = entity.get_info()
        for name, value in data.items():
            if isinstance(value, ifcopenshell.entity_instance) and hasattr(value, "wrappedValue"):
                data[name] = self._value(value)
            elif name in self._measures_of(entity):
                data[name] = self.measure(value, self._measures_of(entity)[name])
        return data

    def info(self, entity: ifcopenshell.entity_instance) -> dict:
        """entity.get_info(recursive=True), with every measure in SI, in the entity and in those it refers to."""

        def read(value):
            if isinstance(value, ifcopenshell.entity_instance):
                return self._value(value) if hasattr(value, "wrappedValue") else self.info(value)
            if isinstance(value, tuple) and value and isinstance(value[0], ifcopenshell.entity_instance):
                return tuple(read(v) for v in value)
            return value

        data = self.attributes(entity)
        return {name: read(value) for name, value in data.items()}

    def property_sets(self, element: ifcopenshell.entity_instance) -> dict[str, dict]:
        """ifcopenshell.util.element.get_psets(element), with each single value in SI: in the unit its property
        states, else in the file's unit of its measure type."""
        psets = ifcopenshell.util.element.get_psets(element)
        for values in psets.values():
            definition = self.file.by_id(values["id"])
            properties = getattr(definition, "HasProperties", None) or getattr(definition, "Properties", None) or ()
            for prop in properties:
                if prop.is_a("IfcPropertySingleValue") and prop.NominalValue is not None and prop.Name in values:
                    values[prop.Name] = self.measure(
                        prop.NominalValue.wrappedValue, prop.NominalValue.is_a(), getattr(prop, "Unit", None)
                    )
        return psets

    def row(self, row: dict) -> dict:
        """A result row (results.py) in SI, with every value in the file's unit of its column's kind."""
        return {
            column: self.write(value, kind) if (kind := column_unit(column)) else value for column, value in row.items()
        }

    def column_symbols(self, columns) -> dict[str, str]:
        """The symbol of the file's unit of each column that has one, by column name."""
        return {column: self.symbol(kind) for column in columns if (kind := column_unit(column))}

    def unassigned_note(self) -> str | None:
        """A note naming the kinds of quantity read in SI because the file assigns them no unit, where the file's unit
        of length, force, mass or angle is not SI, so that their values may have been meant in those units; None
        otherwise."""
        other = [kind for kind in BASE_UNITS if not math.isclose(self.scale(kind), 1.0)]
        if not other or not self.unassigned:
            return None
        read = ", ".join(f"{kind} in {SI_SYMBOLS[kind]}" for kind in sorted(self.unassigned))
        stated = ", ".join(f"{kind} {self.symbol(kind)}" for kind in other)
        return (
            f"The file assigns no unit to some kinds of value, so ifc2ca reads them in SI units: {read}. Its other "
            f"units are not all SI ({stated}). Check that these values are in SI units, or assign their units in the "
            "project's IfcUnitAssignment."
        )
