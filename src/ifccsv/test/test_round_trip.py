# IfcCSV - A utility to interact with IFC data through CSV.
# Copyright (C) 2020, 2021 Dion Moult <dion@thinkmoult.com>
#
# This file is part of IfcCSV.
#
# IfcCSV is free software: you can redistribute it and/or modify
# it under the terms of the GNU Lesser General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# IfcCSV is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Lesser General Public License for more details.
#
# You should have received a copy of the GNU Lesser General Public License
# along with IfcCSV.  If not, see <http://www.gnu.org/licenses/>.

# This file was generated with the assistance of an AI coding tool.

import ifcopenshell
import ifcopenshell.api.root
import pytest

import ifccsv


@pytest.mark.parametrize("format", ("csv", "ods", "xlsx"))
def test_export_then_import(tmp_path, format):
    model = ifcopenshell.file(schema="IFC4")
    wall = ifcopenshell.api.root.create_entity(model, ifc_class="IfcWall", name="Wall")
    slab = ifcopenshell.api.root.create_entity(model, ifc_class="IfcSlab", name="Slab")
    wall.Description = "North"
    table = str(tmp_path / f"table.{format}")

    ifccsv.IfcCsv().export(model, [wall, slab], ["Name", "Description"], output=table, format=format)
    wall.Name = slab.Name = "Changed"
    wall.Description = slab.Description = "Changed"
    ifccsv.IfcCsv().Import(model, table)

    assert (wall.Name, wall.Description) == ("Wall", "North")
    assert (slab.Name, slab.Description) == ("Slab", None)
