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


class TestAddStructuralLoadCase(test.bootstrap.IFC4):
    def test_run(self):
        load_case = ifcopenshell.api.structural.add_structural_load_case(
            self.file, name="Dead", action_type="PERMANENT_G", action_source="DEAD_LOAD_G"
        )
        assert load_case.is_a("IfcStructuralLoadCase")
        assert load_case.PredefinedType == "LOAD_CASE"
        assert load_case.Name == "Dead"
        assert load_case.ActionType == "PERMANENT_G"
        assert load_case.ActionSource == "DEAD_LOAD_G"


class TestAddStructuralLoadCaseIFC2X3(test.bootstrap.IFC2X3):
    def test_a_load_group_typed_load_case(self):
        # IFC2X3 has no IfcStructuralLoadCase.
        load_case = ifcopenshell.api.structural.add_structural_load_case(
            self.file, name="Dead", action_type="PERMANENT_G", action_source="DEAD_LOAD_G"
        )
        assert load_case.is_a() == "IfcStructuralLoadGroup"
        assert load_case.PredefinedType == "LOAD_CASE"
        assert load_case.Name == "Dead"
        assert load_case.ActionType == "PERMANENT_G"
        assert load_case.ActionSource == "DEAD_LOAD_G"
