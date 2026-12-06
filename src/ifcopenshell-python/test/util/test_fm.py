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
import ifcopenshell.util.fm as subject
import test.bootstrap


class TestFM(test.bootstrap.IFC4):
    def test_cobie_and_fmhem_element_queries(self):
        ifc_file = ifcopenshell.file(schema="IFC4")
        ifcopenshell.api.root.create_entity(
            ifc_file, ifc_class="IfcProject", name="FM Test"
        )

        door_type = ifcopenshell.api.root.create_entity(
            ifc_file, ifc_class="IfcDoorType", name="DT1"
        )
        door = ifcopenshell.api.root.create_entity(
            ifc_file, ifc_class="IfcDoor", name="D1"
        )
        lamp_type = ifcopenshell.api.root.create_entity(
            ifc_file, ifc_class="IfcLampType", name="LT1"
        )

        cobie_types = subject.get_cobie_types(ifc_file)
        assert door_type in cobie_types
        assert lamp_type in cobie_types

        cobie_components = subject.get_cobie_components(ifc_file)
        assert door in cobie_components

        fmhem_types = subject.get_fmhem_types(ifc_file)
        assert door_type in fmhem_types
        assert lamp_type not in fmhem_types

    def test_get_fmhem_classes_ifc4_and_ifc2x3_quirk(self):
        ifc4_classes = subject.get_fmhem_classes("IFC4")
        assert isinstance(ifc4_classes, dict)
        assert "IfcDoorType" in ifc4_classes
        assert "IfcLampType" not in ifc4_classes
        for predefs in ifc4_classes.values():
            assert "NOTDEFINED" not in predefs

        # fmhem_classes_ifc2x3 includes IfcShadingDeviceType, which is absent in IFC2X3
        with pytest.raises(RuntimeError, match="IfcShadingDeviceType"):
            subject.get_fmhem_classes("IFC2X3")
