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

# This file was generated with the assistance of an AI coding tool.

import ifcopenshell.api.structural
import test.bootstrap


class TestEditStructuralBoundaryConditionIFC4(test.bootstrap.IFC4):
    def test_a_boolean_and_a_stiffness(self):
        condition = ifcopenshell.api.structural.add_structural_boundary_condition(self.file)
        ifcopenshell.api.structural.edit_structural_boundary_condition(
            self.file,
            condition=condition,
            attributes={
                "Name": {"type": "string", "value": "Spring"},
                "TranslationalStiffnessX": {"type": "IfcBoolean", "value": True},
                "TranslationalStiffnessZ": {"type": "IfcLinearStiffnessMeasure", "value": 5000.0},
                "RotationalStiffnessX": {"type": "null", "value": None},
            },
        )
        assert condition.Name == "Spring"
        assert condition.TranslationalStiffnessX.wrappedValue is True
        assert condition.TranslationalStiffnessZ.is_a("IfcLinearStiffnessMeasure")
        assert condition.TranslationalStiffnessZ.wrappedValue == 5000.0
        assert condition.RotationalStiffnessX is None


class TestEditStructuralBoundaryConditionIFC2X3(test.bootstrap.IFC2X3):
    def test_a_stiffness_is_a_plain_number(self):
        condition = ifcopenshell.api.structural.add_structural_boundary_condition(self.file)
        ifcopenshell.api.structural.edit_structural_boundary_condition(
            self.file,
            condition=condition,
            attributes={
                "LinearStiffnessX": {"type": "IfcLinearStiffnessMeasure", "value": -1.0},
                "LinearStiffnessZ": {"type": "IfcLinearStiffnessMeasure", "value": 5000.0},
                "RotationalStiffnessX": {"type": "null", "value": None},
            },
        )
        assert condition.LinearStiffnessX == -1.0
        assert condition.LinearStiffnessZ == 5000.0
        assert condition.RotationalStiffnessX is None
