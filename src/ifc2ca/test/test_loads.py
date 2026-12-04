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

import pytest

from ifc2ca import Ifc2CA


def _named(items, name):
    return next(item for item in items if item["Name"] == name)


def _parse(path):
    ifc2ca = Ifc2CA(path)
    return ifc2ca, ifc2ca.parse_model(ifc2ca.get_models()[0])


def test_point_and_line_loads_by_case_and_combination(generator, portal_frame_path):
    _, data = _parse(portal_frame_path)
    assert [case["Name"] for case in data["load_cases"]] == ["Dead", "Wind"]

    knee = _named(data["connections"], "N2")["loads"]
    assert knee["loadsLC"] == {"FX": pytest.approx([0.0, generator.KNEE_FORCE_X])}
    assert knee["loadsCOMB"] == {"FX": pytest.approx([generator.ULS_WIND_FACTOR * generator.KNEE_FORCE_X])}

    beam = _named(data["members"], "B1")["loads"]
    assert beam["loadsLC"] == {"FZ": pytest.approx([generator.BEAM_LINEAR_FORCE_Z, 0.0])}
    assert beam["loadsCOMB"] == {"FZ": pytest.approx([generator.ULS_DEAD_FACTOR * generator.BEAM_LINEAR_FORCE_Z])}


def test_an_unsupported_point_load_is_refused(portal_frame_path):
    ifc2ca = Ifc2CA(portal_frame_path)
    action = next(a for a in ifc2ca.file.by_type("IfcStructuralPointAction"))
    action.AppliedLoad = ifc2ca.file.create_entity("IfcStructuralLoadLinearForce", LinearForceX=1.0)
    with pytest.raises(AssertionError):
        ifc2ca.parse_model(ifc2ca.get_models()[0])
