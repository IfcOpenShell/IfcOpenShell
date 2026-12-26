# This file was generated with the assistance of an AI coding tool.

import csv

import ifcopenshell
import ifcopenshell.api.pset
import ifcopenshell.api.root
import pytest

import ifccsv

LENGTH = "Qto_WallBaseQuantities.Length"


def export(tmp_path, lengths, attributes, **kwargs):
    ifc_file = ifcopenshell.file(schema="IFC4")
    walls = []
    for name, length in lengths.items():
        wall = ifcopenshell.api.root.create_entity(ifc_file, ifc_class="IfcWall", name=name)
        if length is not None:
            qto = ifcopenshell.api.pset.add_qto(ifc_file, product=wall, name="Qto_WallBaseQuantities")
            ifcopenshell.api.pset.edit_qto(ifc_file, qto=qto, properties={"Length": length})
        walls.append(wall)
    output = tmp_path / "walls.csv"
    ifccsv.IfcCsv().export(ifc_file, walls, attributes, output=str(output), format="csv", **kwargs)
    with open(output, newline="", encoding="utf-8") as f:
        return [row[attributes.index("Name")] for row in csv.reader(f)][1:]


@pytest.mark.parametrize("include_global_id", (True, False))
def test_default_sort_of_numbers_with_missing_values(tmp_path, include_global_id):
    lengths = {"A": 10.0, "B": None, "C": 2.5}
    names = export(tmp_path, lengths, [LENGTH, "Name"], include_global_id=include_global_id)
    assert names == ["C", "A", "B"]


@pytest.mark.parametrize("order, expected", (("ASC", ["C", "A", "B"]), ("DESC", ["B", "A", "C"])))
def test_sort_of_numbers_with_missing_values(tmp_path, order, expected):
    lengths = {"A": 10.0, "B": None, "C": 2.5}
    assert export(tmp_path, lengths, ["Name", LENGTH], sort=[{"name": LENGTH, "order": order}]) == expected


def test_sort_of_strings_is_natural(tmp_path):
    lengths = {"W10": None, "w1": None, "W2": None}
    assert export(tmp_path, lengths, ["Name"], sort=[{"name": "Name", "order": "ASC"}]) == ["w1", "W2", "W10"]
