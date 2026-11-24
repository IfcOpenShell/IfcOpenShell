# Ifc2CA - IFC Code_Aster utility
# Copyright (C) 2026 Ioannis P. Christovasilis <ipc@aethereng.com>
#
# This file is part of Ifc2CA.
#
# Ifc2CA is free software: you can redistribute it and/or modify
# it under the terms of the GNU Lesser General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# Ifc2CA is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Lesser General Public License for more details.
#
# You should have received a copy of the GNU Lesser General Public License
# along with Ifc2CA.  If not, see <http://www.gnu.org/licenses/>.

# This file was generated with the assistance of an AI coding tool.

"""Results are written to IFC, CSV and JSON with nine significant digits; read_results keeps every digit (the IFC
side is in test_write_results.py)."""

import json

import numpy as np

from ifc2ca import __main__ as cli
from ifc2ca.ca2ifc import WRITTEN_DIGITS, written


def test_a_float_keeps_nine_significant_digits_whatever_its_size():
    assert WRITTEN_DIGITS == 9
    assert written(1 / 3) == 0.333333333
    assert written(-0.0009573973428183471) == -0.000957397343
    assert written(500000.1234) == 500000.123
    assert written(2.72393e-13) == 2.72393e-13
    assert written(np.float64(2 / 3)) == 0.666666667


def test_lists_are_written_item_by_item_and_other_values_as_they_are():
    assert written([1 / 3, (2 / 3, 7)]) == [0.333333333, (0.666666667, 7)]
    assert written(7) == 7 and written("B1") == "B1" and written(None) is None and written(True) is True


def test_csv_and_json_tables_are_written_with_nine_digits(tmp_path):
    rows = [
        {"result": "Displacements", "case": "LC1", "item": "B1", "global_id": "g", "node": 3, "s": 1 / 3},
        {
            "result": "Displacements",
            "case": "LC1",
            "item": "B1",
            "global_id": "g",
            "node": 4,
            "s": 0.0009573973428183471,
        },
    ]
    cli._write_nested(rows, tmp_path / "rows.json")
    assert json.loads((tmp_path / "rows.json").read_text()) == {
        "Displacements": {"LC1": {"g": {"item": "B1", "node": [3, 4], "s": [0.333333333, 0.000957397343]}}}
    }
    cli._write_csv(rows, str(tmp_path / "rows.csv"))
    assert (tmp_path / "rows.csv").read_text().splitlines()[1:] == [
        "Displacements,LC1,B1,g,3,0.333333333",
        "Displacements,LC1,B1,g,4,0.000957397343",
    ]
    # The rows handed in keep every digit.
    assert rows[0]["s"] == 1 / 3
