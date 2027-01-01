# This file was generated with the assistance of an AI coding tool.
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

import csv

import ifcopenshell
import pytest

from ifccsv import IfcCsv


@pytest.mark.parametrize("operation", ["AVERAGE", "MIN", "MAX"])
def test_missing_measurements_leave_other_summaries_intact(tmp_path, operation):
    model = ifcopenshell.file()
    storeys = [model.create_entity("IfcBuildingStorey", Elevation=z) for z in (2.0, 3.0)]
    output = tmp_path / "storeys.csv"
    IfcCsv().export(
        model,
        storeys,
        ["Name", "Elevation"],
        include_global_id=False,
        summaries=[{"name": "Name", "type": operation}, {"name": "Elevation", "type": "SUM"}],
        output=output,
        format="csv",
    )

    with output.open(newline="") as stream:
        assert list(csv.reader(stream))[-1] == ["", "Sum: 5.0"]


def test_empty_export_has_no_average():
    exporter = IfcCsv()
    exporter.export(ifcopenshell.file(), [], ["Elevation"], summaries=[{"name": "Elevation", "type": "AVERAGE"}])
    assert not exporter.has_summaries()


def test_empty_export_has_zero_sum():
    exporter = IfcCsv()
    exporter.export(ifcopenshell.file(), [], ["Elevation"], summaries=[{"name": "Elevation", "type": "SUM"}])
    assert exporter.summaries == [None, "Sum: 0"]
