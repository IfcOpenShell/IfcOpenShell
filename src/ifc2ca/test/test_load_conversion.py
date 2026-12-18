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

"""The load conversion check: the IFC model's own load totals, against hand totals, and the rows comparing them
with the loads Code_Aster received. Also the loads ifc2ca writes for loads by projected length and area."""

import math

import meshlane
import numpy as np
import pytest

from ifc2ca import Ifc2CA, results


def _parse(ifc_file, tmp_path, name="model"):
    path = tmp_path / f"{name}.ifc"
    ifc_file.write(str(path))
    project = Ifc2CA(path)
    return project, project.parse_model(project.get_models()[0])


def _totals(data, kind="load_cases"):
    return {case["Name"]: np.array(case["ifc_totals"]) for case in data[kind]}


def _resultant(force, at):
    """Forces and moments about the origin of a force at a point."""
    return np.concatenate([force, np.cross(at, force)])


# IFC totals against hand totals, forces and moments about the origin.


def test_the_box_totals_are_its_pressures_times_their_areas_at_the_centroids(shells, tmp_path):
    _, data = _parse(shells.box("pinned", "pinned"), tmp_path)
    x, y, h = shells.BOX_X, shells.BOX_Y, shells.BOX_H
    roof = _resultant([0.0, 0.0, -shells.ROOF_PRESSURE * x * y], [x / 2, y / 2, h])
    wall = _resultant([0.0, shells.WALL_PRESSURE * x * h, 0.0], [x / 2, 0.0, h / 2])
    totals = _totals(data)
    assert totals["LC1"] == pytest.approx(roof, rel=1e-12, abs=1e-6)
    assert totals["LC2"] == pytest.approx(wall, rel=1e-12, abs=1e-6)


def test_point_loads_count_at_their_connections(shells, tmp_path):
    _, data = _parse(shells.hinged_frame(cases=("LC1", "LC2")), tmp_path)
    knee = [0.0, 0.0, shells.HINGE_HEIGHT]
    totals = _totals(data)
    assert totals["LC1"] == pytest.approx(_resultant([shells.HINGE_LOAD, 0.0, 0.0], knee))
    assert totals["LC2"] == pytest.approx(_resultant([2 * shells.HINGE_LOAD, 0.0, 0.0], knee))


def test_line_loads_cases_and_combinations_of_the_portal_frame(generator, portal_frame_path, tmp_path):
    project = Ifc2CA(portal_frame_path)
    data = project.parse_model(project.get_models()[0])
    beam = _resultant(
        [0.0, 0.0, generator.BEAM_LINEAR_FORCE_Z * generator.SPAN], [generator.SPAN / 2, 0.0, generator.HEIGHT]
    )
    knee = _resultant([generator.KNEE_FORCE_X, 0.0, 0.0], [0.0, 0.0, generator.HEIGHT])
    totals = _totals(data)
    assert totals["Dead"] == pytest.approx(beam)
    assert totals["Wind"] == pytest.approx(knee)
    (combined,) = _totals(data, "load_combinations").values()
    assert combined == pytest.approx(generator.ULS_DEAD_FACTOR * beam + generator.ULS_WIND_FACTOR * knee)


# Loads by projected length: a vertical load per horizontal length on a member rising at an angle a carries
# W L cos(a), which the conversion writes per true length as W cos(a). The formula it replaced, 1 - |cos| of the
# angle between the load and the member, gives W (1 - sin(a)): 0.5 W instead of 0.866 W at 30 degrees, 0.293 W
# instead of 0.707 W at 45, 0.134 W instead of 0.5 W at 60.


def _cantilever_loads(data, key="FZ"):
    """The written intensity of each cantilever by name, with its length."""
    out = {}
    for member in data["members"]:
        (value,) = member["loads"]["loadsLC"][key]
        out[member["Name"]] = (value, math.dist(*member["geometry"]))
    return out


def test_a_load_by_projected_length_on_an_inclined_member_acts_on_its_horizontal_length(shells, tmp_path):
    _, data = _parse(shells.inclined_cantilevers(), tmp_path)
    w, length = shells.INCLINE_LOAD, shells.INCLINE_LENGTH
    written = _cantilever_loads(data)
    hand = 0.0
    for angle in shells.INCLINE_ANGLES:
        value, member_length = written[f"Cantilever {angle:g}"]
        expected = -w * length * math.cos(math.radians(angle))
        assert value * member_length == pytest.approx(expected, rel=1e-12)
        assert value * member_length != pytest.approx(-w * length * (1 - math.sin(math.radians(angle))), rel=1e-3)
        hand += expected
    assert _totals(data)["LC1"][:3] == pytest.approx([0.0, 0.0, hand], rel=1e-12, abs=1e-9)


def test_a_line_moment_by_projected_length_is_scaled_alike(shells, tmp_path):
    ifc_file = shells.inclined_cantilevers(angles=(45.0,))
    (action,) = ifc_file.by_type("IfcStructuralLinearAction")
    action.AppliedLoad.LinearForceZ = None
    action.AppliedLoad.LinearMomentZ = 2.0e3  # about the vertical, at 45 degrees to the member
    _, data = _parse(ifc_file, tmp_path)
    (value, member_length) = _cantilever_loads(data, "MZ")["Cantilever 45"]
    expected = 2.0e3 * shells.INCLINE_LENGTH * math.cos(math.radians(45.0))
    assert value * member_length == pytest.approx(expected, rel=1e-12)
    assert _totals(data)["LC1"][5] == pytest.approx(expected, rel=1e-12)


def test_a_pressure_by_projected_area_on_a_tilted_panel_acts_on_its_plan_area(shells, tmp_path):
    _, data = _parse(shells.tilted_panel(), tmp_path)
    (panel,) = data["members"]
    (value,) = panel["loads"]["loadsLC"]["FZ"]
    area = shells.TILT_WIDTH * shells.TILT_DEPTH
    expected = -shells.TILT_PRESSURE * area * math.cos(math.radians(shells.TILT_ANGLE))
    assert value * area == pytest.approx(expected, rel=1e-12)
    assert _totals(data)["LC1"][:3] == pytest.approx([0.0, 0.0, expected], rel=1e-12, abs=1e-9)


def test_a_load_along_its_member_by_projected_length_is_zero(shells, tmp_path, caplog):
    # At 4 degrees the load's direction and the member's axis, each normalised, give a cosine of 1 + 2.2e-16, so
    # 1 - cos^2 is -4.4e-16: the projection is clamped at zero rather than refused.
    angle = math.radians(4.0)
    along = (shells.INCLINE_LENGTH * math.cos(angle), 0.0, shells.INCLINE_LENGTH * math.sin(angle))
    project, data = _parse(shells.inclined_cantilevers(angles=(4.0,), load=along), tmp_path)
    (member,) = data["members"]
    unit = np.array(along) / np.linalg.norm(along)
    cosine = unit.dot(np.array(member["orientation"][0]))
    assert 1 - cosine * cosine < 0  # the precondition: rounding takes the cosine past 1
    assert member["loads"] is None  # nothing left to write; ifc2ca says so in a warning
    assert "not accounted for" in caplog.text
    assert _totals(data)["LC1"] == pytest.approx(np.zeros(6), abs=1e-9)


# The rows of the check.


def _mesh():
    return meshlane.Mesh(np.array([[0, 0, 0], [3, 4, 0]], dtype=float), [])


def _equilibrium(applied):
    return [{"case": "LC1", **{f"applied_{k}": v for k, v in zip(results.REACTIONS, applied)}}]


def _data(stated):
    return {"load_cases": [{"Name": "LC1", "ifc_totals": list(stated)}], "load_combinations": []}


def test_loads_received_as_stated_differ_by_nothing():
    stated = [0.0, 0.0, -100.0, -200.0, 300.0, 0.0]
    (row,) = results.load_conversion_rows(_mesh(), _data(stated), "LC", _equilibrium(stated))
    assert row["result"] == "LoadConversion"
    assert row["relative_force"] == 0.0 and row["relative_moment"] == 0.0
    assert results.load_conversion_line(row) == (
        "Load conversion LC1: IFC (0, 0, -100), received (0, 0, -100), difference 0 of the load (moments 0)"
    )


def test_a_load_lost_before_code_aster_shows_as_its_share_of_the_load():
    stated = [0.0, 0.0, -100.0, 0.0, 0.0, 0.0]
    received = [0.0, 0.0, -75.0, 0.0, 0.0, 0.0]
    (row,) = results.load_conversion_rows(_mesh(), _data(stated), "LC", _equilibrium(received))
    assert row["difference_FZ"] == pytest.approx(25.0)
    assert row["relative_force"] == pytest.approx(0.25)


def test_a_case_of_moments_alone_is_measured_against_its_moment():
    # The mesh's extent is 5: a moment of 50 weighs as a force of 10.
    stated = [0.0, 0.0, 0.0, 0.0, 0.0, 50.0]
    received = [0.0, 0.0, 0.0, 0.0, 0.0, 49.0]
    (row,) = results.load_conversion_rows(_mesh(), _data(stated), "LC", _equilibrium(received))
    assert row["relative_moment"] == pytest.approx(1.0 / 50.0)
    assert row["relative_force"] == 0.0


def test_data_parsed_without_totals_gives_no_rows():
    data = {"load_cases": [{"Name": "LC1"}], "load_combinations": []}
    assert results.load_conversion_rows(_mesh(), data, "LC", _equilibrium([0.0] * 6)) == []
