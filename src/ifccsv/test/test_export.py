# This file was generated with the assistance of an AI coding tool.

import csv

import ifcopenshell

from ifccsv import IfcCsv


def test_reuse_export_columns(tmp_path):
    model = ifcopenshell.file()
    wall = model.create_entity("IfcWall", GlobalId=ifcopenshell.guid.new(), Name="Wall")
    attributes = ["Name"]
    headers = ["Wall name"]
    output = tmp_path / "walls.csv"
    exporter = IfcCsv()

    for _ in range(2):
        exporter.export(model, [wall], attributes, headers, output=output, format="csv")
        with output.open(newline="") as stream:
            assert list(csv.reader(stream)) == [["GlobalId", "Wall name"], [wall.GlobalId, "Wall"]]
