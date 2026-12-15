# This file was generated with the assistance of an AI coding tool.

import pytest

from ifccsv import IfcCsv


def test_replace_multiparagraph_cell():
    pytest.importorskip("odf")
    from odf import teletype
    from odf.table import TableCell
    from odf.text import P

    cell = TableCell(stylename="schedule")
    cell.addElement(P(text="First line"))
    cell.addElement(P(text="Second line"))

    IfcCsv().set_cell_value(cell, "Replacement")

    assert teletype.extractText(cell) == "Replacement"
    assert cell.getAttribute("stylename") == "schedule"
