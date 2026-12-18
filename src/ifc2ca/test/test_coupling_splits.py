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

"""A curve connection and the members' edges along it are split at the same points before meshing.

The nodes of a curve connection are tied pairwise to the nodes of each member's edge along it, so they must be
meshed alike. A point of one member inside the line, one of its other connections or a corner, splits that
member's edge; the line and the other members' edges are split there too. The meshes themselves are checked
in test_codeaster.py."""

import json

import pytest

from ifc2ca import Ifc2CA
from ifc2ca.connectivity import coupling_split_points, line_stretches


def _data(ifc_file, tmp_path):
    path = tmp_path / "model.ifc"
    ifc_file.write(str(path))
    project = Ifc2CA(path)
    return project, project.parse_model(project.get_models()[0])


def _ref(data, name):
    return next(conn["ref_id"] for conn in data["connections"] if conn["Name"] == name)


def test_a_point_on_one_member_inside_a_joint_splits_the_joint(shells, tmp_path):
    data = _data(shells.l_panels(mark=True), tmp_path)[1]
    assert coupling_split_points(data) == {
        _ref(data, "Joint"): [pytest.approx([shells.L_WIDTH / 3, 0.0, shells.L_HEIGHT])]
    }


def test_points_at_the_ends_of_a_line_do_not_split_it(shells, tmp_path):
    """The panels' corners lie at the ends of the joint and the base, which split nothing."""
    data = _data(shells.l_panels(), tmp_path)[1]
    assert coupling_split_points(data) == {}


@pytest.mark.parametrize("beam_elsewhere", [False, True])
def test_a_line_ending_inside_another_splits_it_whatever_other_members_relate(beam_elsewhere):
    """Two line supports in a T under a slab: the stem ends inside the bar, which is split there. A beam on a line of
    its own elsewhere in the model changes nothing."""
    slab = [[0.0, 0.0, 0.0], [10.0, 0.0, 0.0], [10.0, 10.0, 0.0], [0.0, 10.0, 0.0]]
    connections = [
        {"ref_id": "bar", "geometry_type": "Edge", "geometry": [[0.0, 0.0, 0.0], [10.0, 0.0, 0.0]]},
        {"ref_id": "stem", "geometry_type": "Edge", "geometry": [[5.0, 0.0, 0.0], [5.0, 10.0, 0.0]]},
    ]
    members = [{"ref_id": "slab", "geometry_type": "Face", "geometry": slab, "connections": ["bar", "stem"]}]
    if beam_elsewhere:
        line = [[20.0, 0.0, 0.0], [30.0, 0.0, 0.0]]
        connections.append({"ref_id": "under", "geometry_type": "Edge", "geometry": line})
        members.append({"ref_id": "beam", "geometry_type": "Edge", "geometry": line, "connections": ["under"]})
    for member in members:
        member["connections"] = [{"related_connection": c, "eccentricity": None} for c in member["connections"]]
    split = coupling_split_points({"connections": connections, "members": members})
    assert split["bar"] == [[5.0, 0.0, 0.0]]


def test_the_box_has_nothing_to_split(shells, tmp_path):
    """The box's joints meet at their ends only."""
    data = _data(shells.box(*shells.BOX_VARIANTS["ff"]), tmp_path)[1]
    assert coupling_split_points(data) == {}


def test_a_stretch_is_where_two_lines_or_more_overlap(shells, tmp_path):
    """The walls' tie overlaps the slab's two over the first half of the line only."""
    data = _data(shells.walls_loop(), tmp_path)[1]
    stretches = line_stretches(data)
    assert len(stretches) == 1
    (stretch,) = stretches
    names = {conn["ref_id"]: conn["Name"] for conn in data["connections"]}
    assert sorted(names[ref] for ref in stretch["connections"]) == ["Slab lower", "Slab upper", "Walls"]
    ends = sorted([stretch["a"], stretch["b"]])
    assert ends == [pytest.approx([0.0, 0.0, shells.L_HEIGHT]), pytest.approx([shells.L_WIDTH, 0.0, shells.L_HEIGHT])]


def test_models_with_no_overlapping_lines_have_no_stretch(shells, tmp_path):
    for model in (shells.l_panels(), shells.box(*shells.BOX_VARIANTS["ff"]), shells.t_walls()):
        assert line_stretches(_data(model, tmp_path)[1]) == []


def test_the_salome_script_carries_the_split_points(shells, tmp_path):
    project, data = _data(shells.l_panels(mark=True), tmp_path)
    project.create_mesh(project.get_models()[0], {"mesh_size": 0.25})
    script = next(project.folder_path.glob("ScriptSalome_*.py")).read_text()
    written = script.split('split_points = json.loads(r"""', 1)[1].split('"""', 1)[0]
    assert json.loads(written) == coupling_split_points(data)
