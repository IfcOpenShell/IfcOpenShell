# IfcOpenShell - IFC toolkit and geometry engine
# Copyright (C) 2026 Raphael Vullriede <raphael@osslabz.net>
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

import pytest

import ifcopenshell.api.context
import ifcopenshell.api.geometry
import ifcopenshell.api.root
import ifcopenshell.api.unit
import test.bootstrap
from ifcopenshell.api.geometry.add_window_representation import DEFAULT_PANEL_SCHEMAS


class TestAddWindowRepresentation(test.bootstrap.IFC4):
    def setup_body_context(self) -> ifcopenshell.entity_instance:
        ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcProject")
        ifcopenshell.api.unit.assign_unit(self.file)
        model_context = ifcopenshell.api.context.add_context(self.file, context_type="Model")
        return ifcopenshell.api.context.add_context(
            self.file, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model_context
        )

    @pytest.mark.parametrize("partition_type", DEFAULT_PANEL_SCHEMAS)
    def test_default_panel_properties_work_for_every_partition_type(self, partition_type: str):
        representation = ifcopenshell.api.geometry.add_window_representation(
            self.file,
            context=self.setup_body_context(),
            overall_height=1.2,
            overall_width=1.0,
            partition_type=partition_type,
        )
        assert representation.is_a("IfcShapeRepresentation")
        assert representation.Items


class TestAddWindowRepresentationIFC2X3(test.bootstrap.IFC2X3, TestAddWindowRepresentation):
    pass
