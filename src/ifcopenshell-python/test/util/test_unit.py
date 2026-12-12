# IfcOpenShell - IFC toolkit and geometry engine
# Copyright (C) 2026 Dion Moult <dion@thinkmoult.com>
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

import pytest

import ifcopenshell
import ifcopenshell.api.root
import ifcopenshell.api.unit
import ifcopenshell.util.unit as subject
import test.bootstrap


class TestConvertFileUnits(test.bootstrap.IFC4):
    def _make_project_with_area(
        self, area_value: float = 10.0
    ) -> tuple[ifcopenshell.file, ifcopenshell.entity_instance]:
        ifc_file = ifcopenshell.file(schema="IFC4")
        ifcopenshell.api.root.create_entity(
            ifc_file, ifc_class="IfcProject", name="Project"
        )
        area_unit = ifcopenshell.api.unit.add_si_unit(ifc_file, unit_type="AREAUNIT")
        ifcopenshell.api.unit.assign_unit(ifc_file, units=[area_unit])
        qty = ifc_file.createIfcQuantityArea(Name="NetArea", AreaValue=area_value)
        return ifc_file, qty

    def test_convert_file_units_si_and_conversion_based_units(self):
        ifc_file, _ = self._make_project_with_area(10.0)

        converted_si = subject.convert_file_units(
            ifc_file, "AREAUNIT", "SQUARE_METRE", prefix="CENTI"
        )
        converted_qty = converted_si.by_type("IfcQuantityArea")[0]
        # 10 m^2 = 10 * (100 cm)^2 = 100,000 cm^2
        assert pytest.approx(converted_qty.AreaValue) == 100000.0
        assert subject.get_project_unit(converted_si, "AREAUNIT").Prefix == "CENTI"

        converted_imp = subject.convert_file_units(ifc_file, "AREAUNIT", "square foot")
        imp_qty = converted_imp.by_type("IfcQuantityArea")[0]
        assert imp_qty.AreaValue > 100.0
        assert subject.get_project_unit(converted_imp, "AREAUNIT").is_a(
            "IfcConversionBasedUnit"
        )

    def test_convert_file_units_preserves_own_unit(self):
        ifc_file, _ = self._make_project_with_area(10.0)
        own_unit = ifc_file.createIfcSIUnit(
            UnitType="AREAUNIT", Name="SQUARE_METRE", Prefix="MILLI"
        )
        ifc_file.createIfcQuantityArea(
            Name="ExplicitArea", AreaValue=500.0, Unit=own_unit
        )

        converted = subject.convert_file_units(
            ifc_file, "AREAUNIT", "SQUARE_METRE", prefix="CENTI"
        )
        quantities = {q.Name: q for q in converted.by_type("IfcQuantityArea")}
        assert pytest.approx(quantities["NetArea"].AreaValue) == 100000.0
        assert pytest.approx(quantities["ExplicitArea"].AreaValue) == 500.0

    def test_convert_file_units_invalid_inputs(self):
        ifc_file, _ = self._make_project_with_area(10.0)

        with pytest.raises(ValueError, match="Unsupported unit type"):
            subject.convert_file_units(ifc_file, "LENGTHUNIT", "METRE")

        with pytest.raises(ValueError, match="Couldn't identify"):
            subject.convert_file_units(ifc_file, "AREAUNIT", "not_a_real_unit")
