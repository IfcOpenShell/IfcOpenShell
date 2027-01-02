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

from ifccsv import IfcCsv


def test_import_skips_blank_records(tmp_path):
    model = ifcopenshell.file()
    wall = model.create_entity("IfcWall", GlobalId=ifcopenshell.guid.new(), Name="Original")
    table = tmp_path / "schedule.csv"
    table.write_text(f"GlobalId,Name\n\n{wall.GlobalId},Renamed\n\n", encoding="utf-8")

    IfcCsv().Import(model, str(table))

    assert wall.Name == "Renamed"
