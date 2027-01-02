# IfcOpenShell - IFC toolkit and geometry engine
# Copyright (C) 2027 Ishan Kale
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

import ifcopenshell.api.aggregate
import ifcopenshell.api.root

import ifcpatch
import test.bootstrap


class TestOffsetStoreyElevations(test.bootstrap.IFC4):
    def test_shared_location_is_offset_once(self):
        project = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcProject")
        storeys = [ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcBuildingStorey") for _ in range(3)]
        ifcopenshell.api.aggregate.assign_object(self.file, products=storeys, relating_object=project)
        shared = self.file.createIfcCartesianPoint((1.0, 2.0, 3.0))
        separate = self.file.createIfcCartesianPoint((1.0, 2.0, 3.0))
        for storey, point in zip(storeys, [shared, shared, separate]):
            storey.ObjectPlacement = self.file.createIfcLocalPlacement(None, self.file.createIfcAxis2Placement3D(point))

        ifcpatch.execute({"file": self.file, "recipe": "OffsetStoreyElevations", "arguments": [5.0]})

        for storey in storeys:
            assert storey.ObjectPlacement.RelativePlacement.Location.Coordinates == (1.0, 2.0, 8.0)
            assert storey.Elevation == 8.0
