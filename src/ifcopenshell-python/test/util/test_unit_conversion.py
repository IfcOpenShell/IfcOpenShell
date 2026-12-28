# IfcOpenShell - IFC toolkit and geometry engine
# Copyright (C) 2023 Dion Moult <dion@thinkmoult.com>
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
import pathlib

import numpy as np
import pytest

import ifcopenshell.util.unit

UNITS_FIXTURE_DIR = pathlib.Path(__file__).parent.parent / "fixtures" / "units"


@pytest.mark.parametrize("ifc_file", tuple(UNITS_FIXTURE_DIR.glob("*.ifc")))
def test_file_units_length_convert(ifc_file: str):
    f = ifcopenshell.open(ifc_file)

    def get_project_unit(f: ifcopenshell.file) -> str:
        unit = ifcopenshell.util.unit.get_project_unit(f, "LENGTHUNIT")
        return ifcopenshell.util.unit.get_full_unit_name(unit)

    base_project_unit = get_project_unit(f)
    target_units = ["MILLIMETRE", "METRE", "CENTIMETRE", "INCH", "FOOT"]

    def convert_file_and_test(f: ifcopenshell.file, project_unit: str, target_unit: str) -> ifcopenshell.file:
        scale = ifcopenshell.util.unit.convert(
            value=1,
            from_prefix=ifcopenshell.util.unit.get_prefix(project_unit),
            from_unit=ifcopenshell.util.unit.get_unit_name_universal(project_unit),
            to_prefix=ifcopenshell.util.unit.get_prefix(target_unit),
            to_unit=ifcopenshell.util.unit.get_unit_name_universal(target_unit),
        )
        new_f = ifcopenshell.util.unit.convert_file_length_units(f, target_unit)

        for element, attr, val in ifcopenshell.util.unit.iter_element_and_attributes_per_type(
            new_f, "IfcLengthMeasure"
        ):
            elem_id = element.id()
            original_element = f.by_id(elem_id)
            original_val = getattr(original_element, attr.name())

            def convert_value(value):
                if not isinstance(value, tuple):
                    return value * scale
                return tuple(convert_value(v) for v in value)

            # assert element is equal to original element times scale
            assert np.allclose([val], [convert_value(original_val)])

        assert get_project_unit(new_f) == target_unit
        return new_f

    for target_unit in target_units:
        new_f = convert_file_and_test(f, base_project_unit, target_unit)
        convert_file_and_test(new_f, target_unit, base_project_unit)


_IN, _FT, _YD, _MI, _LB = 0.0254, 0.3048, 0.9144, 1609.344, 0.45359237
_US_GALLON = 231 * _IN**3
_UK_GALLON = 4.54609e-3
EXACT_SI_CONVERSIONS = {
    "thou": _IN / 1000,
    "inch": _IN,
    "foot": _FT,
    "yard": _YD,
    "mile": _MI,
    "square thou": (_IN / 1000) ** 2,
    "square inch": _IN**2,
    "square foot": _FT**2,
    "square yard": _YD**2,
    "acre": 4046.8564224,
    "square mile": _MI**2,
    "cubic thou": (_IN / 1000) ** 3,
    "cubic inch": _IN**3,
    "cubic foot": _FT**3,
    "cubic yard": _YD**3,
    "cubic mile": _MI**3,
    "fluid ounce UK": _UK_GALLON / 160,
    "fluid ounce US": _US_GALLON / 128,
    "pint UK": _UK_GALLON / 8,
    "pint US": _US_GALLON / 8,
    "gallon UK": _UK_GALLON,
    "gallon US": _US_GALLON,
    "ounce": _LB / 16,
    "pound": _LB,
    "ton UK": 2240 * _LB,
    "ton US": 2000 * _LB,
}


@pytest.mark.parametrize("name,exact", EXACT_SI_CONVERSIONS.items())
def test_imperial_si_conversions_are_exact(name: str, exact: float):
    assert ifcopenshell.util.unit.si_conversions[name] == pytest.approx(exact, rel=1e-9)
