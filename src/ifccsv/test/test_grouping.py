# This file was generated with the assistance of an AI coding tool.

from ifccsv import IfcCsv


def test_group_columns_with_hyphens():
    exporter = IfcCsv()
    exporter.results = [["A-B", "C", 1], ["A", "B-C", 2], ["A-B", "C", 3]]
    attributes = ["Name", "Tag", "Quantity"]
    groups = [
        {"name": "Name", "type": "GROUP"},
        {"name": "Tag", "type": "GROUP"},
        {"name": "Quantity", "type": "SUM"},
    ]

    exporter.group_results(groups, attributes)

    assert list(exporter.results) == [["A-B", "C", 4], ["A", "B-C", 2]]
