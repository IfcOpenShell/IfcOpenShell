# This file was generated with the assistance of an AI coding tool.
# IfcOpenShell - IFC toolkit and geometry engine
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

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.feature
import ifcopenshell.api.root
import ifcopenshell.api.spatial

import ifcpatch
import test.bootstrap


class TestSplitByBuildingStorey(test.bootstrap.IFC4):
    def create_storeys(self) -> list[ifcopenshell.entity_instance]:
        project = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcProject")
        building = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcBuilding")
        ifcopenshell.api.aggregate.assign_object(self.file, products=[building], relating_object=project)
        storeys = []
        for name in ("Level 1", "Level 2"):
            storey = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcBuildingStorey", name=name)
            ifcopenshell.api.aggregate.assign_object(self.file, products=[storey], relating_object=building)
            storeys.append(storey)
        return storeys

    def split(self, tmp_path) -> list[ifcopenshell.file]:
        ifcpatch.execute({"file": self.file, "recipe": "SplitByBuildingStorey", "arguments": [str(tmp_path)]})
        return [ifcopenshell.open(str(tmp_path / name)) for name in ("0-Level 1.ifc", "1-Level 2.ifc")]

    def test_keep_parts_of_aggregates(self, tmp_path):
        storeys = self.create_storeys()
        curtain_walls = []
        for storey in storeys:
            curtain_wall = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcCurtainWall")
            member = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcMember", name=storey.Name)
            plate = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcPlate", name=storey.Name)
            ifcopenshell.api.spatial.assign_container(self.file, products=[curtain_wall], relating_structure=storey)
            ifcopenshell.api.aggregate.assign_object(self.file, products=[member, plate], relating_object=curtain_wall)
            curtain_walls.append(curtain_wall)

        for storey, curtain_wall, output in zip(storeys, curtain_walls, self.split(tmp_path)):
            assert {e.is_a() for e in output.by_type("IfcElement")} == {"IfcCurtainWall", "IfcMember", "IfcPlate"}
            assert {e.Name for e in output.by_type("IfcMember") + output.by_type("IfcPlate")} == {storey.Name}
            (aggregate,) = [a for a in output.by_type("IfcRelAggregates") if a.RelatingObject.is_a("IfcCurtainWall")]
            assert aggregate.RelatingObject.GlobalId == curtain_wall.GlobalId
            assert len(aggregate.RelatedObjects) == 2

    def test_keep_openings_and_their_fillings(self, tmp_path):
        storeys = self.create_storeys()
        for storey in storeys:
            wall = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcWall")
            opening = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcOpeningElement")
            window = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcWindow")
            ifcopenshell.api.spatial.assign_container(self.file, products=[wall, window], relating_structure=storey)
            ifcopenshell.api.feature.add_feature(self.file, feature=opening, element=wall)
            ifcopenshell.api.feature.add_filling(self.file, opening=opening, element=window)

        for output in self.split(tmp_path):
            assert len(output.by_type("IfcOpeningElement")) == 1
            (voids,) = output.by_type("IfcRelVoidsElement")
            assert voids.RelatingBuildingElement.is_a("IfcWall")
            assert voids.RelatedOpeningElement.is_a("IfcOpeningElement")
            (fills,) = output.by_type("IfcRelFillsElement")
            assert fills.RelatingOpeningElement.is_a("IfcOpeningElement")
            assert fills.RelatedBuildingElement.is_a("IfcWindow")


class TestSplitByBuildingStoreyIFC2X3(test.bootstrap.IFC2X3, TestSplitByBuildingStorey):
    pass
