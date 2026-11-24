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

import math
import shutil

import pytest

from ifc2ca import Ifc2CA


@pytest.fixture
def project(portal_frame_path, tmp_path):
    path = tmp_path / portal_frame_path.name
    shutil.copy(portal_frame_path, path)
    return Ifc2CA(path)


def _combined(project, items, name, key):
    data = project.parse_model(project.get_models()[0])
    return next(item for item in data[items] if item["Name"] == name)["loads"]["loadsCOMB"][key][0]


# The fixture's only combination is 1.35 Dead + 1.5 Wind, in N and mm. The beam's line load is a dead load,
# the knee's point load a wind load.


def test_a_small_combined_load_keeps_its_digits(project):
    (action,) = project.file.by_type("IfcStructuralLinearAction")
    action.AppliedLoad.LinearForceZ = -0.027  # 1.35 x -0.027 = -0.03645
    assert _combined(project, "members", "B1", "FZ") == -0.03645


def test_a_large_combined_load_keeps_all_its_digits(project):
    (action,) = project.file.by_type("IfcStructuralPointAction")
    action.AppliedLoad.ForceX = 123456.7  # 1.5 x 123456.7 = 185185.05 N; six significant digits gave 185185.0
    assert _combined(project, "connections", "N2", "FX") == 185185.05


def test_a_combination_is_summed_in_decimal():
    # The roof joists of the ACCORD paper's model under LLC-2: 1.35 x 0.225 + 0.75 x 0.45 = 0.64125.
    assert Ifc2CA._combine([1.35, 0.75], [-0.225, -0.45]) == -0.64125
    assert Ifc2CA._combine([1.0], [1.234565]) == 1.234565
    assert Ifc2CA._combine([1.35, 1.5], [-12000.0, 8000.0]) == -4200.0
    # Summed in floating point, 0.1 + 0.2 is 0.30000000000000004.
    assert Ifc2CA._combine([1.0, 1.0], [0.1, 0.2]) == 0.3


def test_a_combination_carries_the_load_the_ifc_states(project):
    # The dead line load -1234.567 per length on the 6 long beam under ULS = 1.35 Dead: 1.35 x -1234.567 =
    # -1666.66545 per length, -9999.9927 in all. Six significant digits wrote -1666.67, -10000.02 in all, 2.7e-6
    # of the load off the IFC's own total, which the load conversion check reports as a warning.
    (action,) = project.file.by_type("IfcStructuralLinearAction")
    action.AppliedLoad.LinearForceZ = -1234.567
    data = project.parse_model(project.get_models()[0])
    beam = next(item for item in data["members"] if item["Name"] == "B1")
    length = math.dist(*beam["geometry"])
    (written,) = beam["loads"]["loadsCOMB"]["FZ"]
    assert written == -1666.66545
    (combination,) = data["load_combinations"]
    assert written * length == pytest.approx(combination["ifc_totals"][2], rel=1e-15)
    assert combination["ifc_totals"][2] == pytest.approx(-9999.9927, rel=1e-15)


def test_combination_factors_keep_all_their_digits(project):
    # A factor with five decimals: 1.23456 x -1000 = -1234.56; a factor rounded to four decimals gives -1234.6.
    assignment = next(a for a in project.file.by_type("IfcRelAssignsToGroupByFactor") if a.Factor == 1.35)
    assignment.Factor = 1.23456
    (action,) = project.file.by_type("IfcStructuralLinearAction")
    action.AppliedLoad.LinearForceZ = -1000.0
    assert _combined(project, "members", "B1", "FZ") == -1234.56


def test_a_load_by_projected_length_keeps_all_digits_of_its_projection(project):
    # The beam B1 runs along x. A load inclined so that its direction's x component is c is scaled by the sine
    # s = sqrt(1 - c^2); with c = 0.12345678 that is 0.99234997..., where a rounding to four decimals gives 0.9923.
    c = 0.12345678
    s = (1 - c * c) ** 0.5
    (action,) = project.file.by_type("IfcStructuralLinearAction")
    action.ProjectedOrTrue = "PROJECTED_LENGTH"
    action.AppliedLoad.LinearForceX = 1000.0 * c
    action.AppliedLoad.LinearForceZ = -1000.0 * s
    data = project.parse_model(project.get_models()[0])
    loads = next(item for item in data["members"] if item["Name"] == "B1")["loads"]["loadsLC"]["FZ"]
    (written,) = [value for value in loads if value]
    assert written == pytest.approx(-1000.0 * s * s, rel=2e-6)
