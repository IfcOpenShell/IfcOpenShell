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

"""A member and a connection that a relationship joins must meet. A plain relationship between a member and a
connection its topology does not reach is refused with the free connections, by name and distance: an offset is
stated with IfcRelConnectsWithEccentricity. And every structural item must use the analysis model's placement,
so that the topology of all items shares one frame."""

import numpy as np
import pytest

from ifc2ca import Ifc2CA
from ifc2ca.connectivity import FreeConnectionsError, off_members_report, relation_gaps
from ifc2ca.geometry import geometry_distance
from ifc2ca.ifc2ca import Ifc2CAError
from ifc2ca.scriptCodeAster import CommandFileConstructor

SQUARE = [(0.0, 0.0, 0.0), (4.0, 0.0, 0.0), (4.0, 4.0, 0.0), (0.0, 4.0, 0.0)]


@pytest.mark.parametrize(
    "a, type_a, b, type_b, expected",
    [
        ((1.0, 2.0, 0.0), "Vertex", [(0.0, 0.0, 0.0), (4.0, 0.0, 0.0)], "Edge", 2.0),
        ((5.0, 0.0, 0.0), "Vertex", [(0.0, 0.0, 0.0), (4.0, 0.0, 0.0)], "Edge", 1.0),
        ([(0.0, 1.0, 0.0), (4.0, 1.0, 0.0)], "Edge", [(0.0, 0.0, 0.0), (4.0, 0.0, 0.0)], "Edge", 1.0),
        ([(2.0, -1.0, 0.3), (2.0, 1.0, 0.3)], "Edge", [(0.0, 0.0, 0.0), (4.0, 0.0, 0.0)], "Edge", 0.3),
        ([(5.0, 0.0, 0.0), (9.0, 0.0, 0.0)], "Edge", [(0.0, 0.0, 0.0), (4.0, 0.0, 0.0)], "Edge", 1.0),
        ((2.0, 2.0, -0.32), "Vertex", SQUARE, "Face", 0.32),
        ((5.0, 2.0, 0.0), "Vertex", SQUARE, "Face", 1.0),
        ([(2.0, 2.0, -1.0), (2.0, 2.0, 1.0)], "Edge", SQUARE, "Face", 0.0),
        ([(0.0, 2.0, -0.32), (4.0, 2.0, -0.32)], "Edge", SQUARE, "Face", 0.32),
        (SQUARE, "Face", [(x, y, 0.5) for x, y, _ in SQUARE], "Face", 0.5),
    ],
)
def test_the_distance_between_two_items_topology(a, type_a, b, type_b, expected):
    one, two = {"geometry": a, "geometry_type": type_a}, {"geometry": b, "geometry_type": type_b}
    assert geometry_distance(one, two) == pytest.approx(expected)
    assert geometry_distance(two, one) == pytest.approx(expected)


@pytest.mark.parametrize("decimals", [5, 4, 3])
def test_a_line_along_a_side_of_a_sloped_slab_lies_on_it(shells, decimals):
    """Rounded, the four corners of a slab on a slope turned in plan are not in one plane, and a line between two of
    them is along its side all the same."""
    ifc_file = shells.turned(shells.slab_on_a_post(4.0, 3.0, arm=0.0), decimals)
    assert off_members_report(_model_data(ifc_file)) == []


def test_a_line_that_goes_through_a_slab_does_not_lie_on_it(shells):
    """It is on the slab at its middle alone."""
    b = shells.Builder("Slab and a line through it")
    slab = b.panel("Slab", [(0, 0, 0), (4, 0, 0), (4, 4, 0), (0, 4, 0)], (0, 0, 1), (1, 0, 0), 0.2)
    b.curve_connection("Line", (1, 2, -1), (3, 2, 1), (0, 0, 1), "pinned", [(slab, "none")])
    (line,) = off_members_report(_model_data(b.finish()))
    assert "its line from (1, 2, -1) m to (3, 2, 1) m lies on none of its members" in line


def _moved_knee(project, offset):
    """Give the knee connection N2 a vertex of its own, moved by offset, apart from the members' vertex."""
    knee = next(c for c in project.file.by_type("IfcStructuralPointConnection") if c.Name == "N2")
    (representation,) = [r for r in knee.Representation.Representations if r.RepresentationType == "Vertex"]
    (vertex,) = representation.Items
    xyz = np.add(vertex.VertexGeometry.Coordinates, offset).tolist()
    point = project.file.create_entity("IfcCartesianPoint", Coordinates=xyz)
    representation.Items = [project.file.create_entity("IfcVertexPoint", VertexGeometry=point)]
    return knee


def test_a_model_whose_members_meet_their_connections_has_no_gap(portal_frame_path):
    project = Ifc2CA(portal_frame_path)
    assert relation_gaps(project.parse_model(project.get_models()[0])) == []


def test_a_connection_beside_its_members_is_a_gap_of_each_relationship(portal_frame_path):
    project = Ifc2CA(portal_frame_path)
    knee = _moved_knee(project, (0.0, 0.2, 0.0))
    gaps = relation_gaps(project.parse_model(project.get_models()[0]))
    assert sorted(g["member_name"] for g in gaps) == ["B1", "C1"]
    assert all(g["connection"] == f"IfcStructuralPointConnection|{knee.id()}" for g in gaps)
    assert all(g["distance"] == pytest.approx(0.2) for g in gaps)


def test_a_gap_is_refused_with_the_free_connections_by_name(portal_frame_path):
    project = Ifc2CA(portal_frame_path)
    knee = _moved_knee(project, (0.0, 0.2, 0.0))
    data = project.parse_model(project.get_models()[0])
    with pytest.raises(FreeConnectionsError) as refusal:
        CommandFileConstructor(data).prepare()
    message = str(refusal.value)
    assert message.startswith("2 relationship(s) join a member to a connection it does not reach:")
    assert f"is 0.2 m from IfcStructuralPointConnection #{knee.id()} 'N2'" in message
    assert "IfcRelConnectsWithEccentricity" in message


def test_a_gap_is_only_a_warning_without_the_connection_check(portal_frame_path, caplog):
    project = Ifc2CA(portal_frame_path)
    _moved_knee(project, (0.0, 0.2, 0.0))
    data = project.parse_model(project.get_models()[0])
    CommandFileConstructor(data).prepare(check_connections=False)
    assert "does not reach" in caplog.text


def test_a_gap_stops_the_mesh_before_any_file_is_written(portal_frame_path, tmp_path, caplog):
    """Salome cannot find a connection on a member it does not reach, and stops on it unnamed: the mesh is refused
    first, naming them, unless the check is skipped."""
    project = Ifc2CA(portal_frame_path)
    project.folder_path = tmp_path / "out"
    knee = _moved_knee(project, (0.0, 0.2, 0.0))
    model = project.get_models()[0]
    with pytest.raises(Ifc2CAError) as refusal:
        project.create_mesh(model, {"mesh_size": 0.5})
    assert f"is 0.2 m from IfcStructuralPointConnection #{knee.id()} 'N2'" in str(refusal.value)
    assert not project.folder_path.exists()
    mesh = project.create_mesh(model, {"mesh_size": 0.5}, check_connections=False)
    assert "does not reach" in caplog.text and mesh["script_path"].exists()


def _model_data(ifc_file):
    project = Ifc2CA(ifc_file=ifc_file)
    return project.parse_model(project.get_models()[0])


@pytest.mark.parametrize(
    "model, connection, off",
    [
        ("plate_past", "Edge 0", "its line from (4, 0, 0) m to (4.5, 0, 0) m lies on none of its members"),
        ("propped", "B", "its line from (4, 0, 0) m to (5, 0, 0) m lies on none of its members"),
        ("crossing", "B", "its line from (3, -1, 0) m to (3, 1, 0) m lies on none of its members"),
        ("ground_past", "Ground 1", "its point (-0.25, 1, 0) m lies on none of the surfaces related to it"),
    ],
)
def test_a_connection_partly_off_its_members_is_refused_by_name(shells, model, connection, off):
    """A line support running past its plate's corners or past its beam's end, one that a beam only crosses, and a
    surface support running past its slab's edge: their nodes off the members would be held by nothing."""
    ifc_file = {
        "plate_past": lambda: shells.plate(past=0.5),
        "propped": lambda: shells.propped_beam(rest=False),
        "crossing": lambda: shells.two_spans(crossing=True),
        "ground_past": lambda: shells.grounded_slab(past=0.5),
    }[model]()
    with pytest.raises(FreeConnectionsError) as refusal:
        CommandFileConstructor(_model_data(ifc_file)).prepare()
    message = str(refusal.value)
    assert "lie partly off the members related to them" in message
    assert any(f"'{connection}': {off}" in line for line in message.splitlines())


@pytest.mark.parametrize("model", ["plate", "sleeper", "grounded", "rooted"])
def test_connections_on_their_members_together_are_kept(shells, model):
    """A beam crossing a line support that a second beam lies along, lines and surface supports inside a slab, and
    a surface support under a beam, wider than the beam: it holds the beam's line."""
    ifc_file = {
        "plate": lambda: shells.plate(),
        "sleeper": lambda: shells.two_spans(crossing=True, sleeper=True),
        "grounded": lambda: shells.grounded_slab(),
        "rooted": lambda: shells.rooted_beam(),
    }[model]()
    assert off_members_report(_model_data(ifc_file)) == []


def test_an_item_placed_apart_from_the_model_is_refused(portal_frame_path):
    project = Ifc2CA(portal_frame_path)
    beam = next(m for m in project.file.by_type("IfcStructuralCurveMember") if m.Name == "B1")
    origin = project.file.create_entity("IfcCartesianPoint", Coordinates=(0.0, 5.0, -0.32))
    beam.ObjectPlacement = project.file.create_entity(
        "IfcLocalPlacement", RelativePlacement=project.file.create_entity("IfcAxis2Placement3D", Location=origin)
    )
    with pytest.raises(Ifc2CAError) as refusal:
        project.parse_model(project.get_models()[0])
    message = str(refusal.value)
    assert message.startswith("1 structural item(s) are not placed where the analysis model places its items")
    assert f"IfcStructuralCurveMember #{beam.id()} 'B1', placed at (0, 5, -0.32)" in message


def test_items_with_their_own_placement_at_the_model_s_are_read(portal_frame_path):
    project = Ifc2CA(portal_frame_path)
    for item in project.file.by_type("IfcStructuralItem"):
        origin = project.file.create_entity("IfcCartesianPoint", Coordinates=(0.0, 0.0, 0.0))
        item.ObjectPlacement = project.file.create_entity(
            "IfcLocalPlacement", RelativePlacement=project.file.create_entity("IfcAxis2Placement3D", Location=origin)
        )
    project.parse_model(project.get_models()[0])
