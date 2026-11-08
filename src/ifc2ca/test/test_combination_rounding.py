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


def test_a_large_combined_load_is_written_to_six_significant_digits(project):
    (action,) = project.file.by_type("IfcStructuralPointAction")
    action.AppliedLoad.ForceX = 123456.7  # 1.5 x 123456.7 = 185185.05 N
    assert _combined(project, "connections", "N2", "FX") == 185185.0


def test_a_combination_is_summed_in_decimal_and_rounded_half_to_even():
    # The roof joists of the ACCORD paper's model under LLC-2: 1.35 x 0.225 + 0.75 x 0.45 = 0.64125.
    assert Ifc2CA._combine([1.35, 0.75], [-0.225, -0.45]) == -0.64125
    assert Ifc2CA._combine([1.0], [1.234565]) == 1.23456
    assert Ifc2CA._combine([1.0], [1.234575]) == 1.23458
    assert Ifc2CA._combine([1.35, 1.5], [-12000.0, 8000.0]) == -4200.0
