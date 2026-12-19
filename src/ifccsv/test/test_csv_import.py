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
