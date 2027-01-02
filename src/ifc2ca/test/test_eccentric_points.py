# Ifc2CA - IFC Code_Aster utility
# Copyright (C) 2027 Ioannis P. Christovasilis <ipc@aethereng.com>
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

"""Where an IfcRelConnectsWithEccentricity joins a surface member to a point connection: at the point its
PointOnRelatingElement gives in the axes of the member's surface. test_codeaster.py runs the same slab."""

import logging

import pytest

from ifc2ca import Ifc2CA
from ifc2ca.connectivity import FreeConnectionsError, check_gaps, relation_gaps


def _data(ifc_file):
    project = Ifc2CA(ifc_file=ifc_file)
    return project.parse_model(project.get_models()[0])


def _joined(data):
    """The points of the slab and of the post that the eccentric relation joins."""
    (slab,) = data["members"]
    (eccentric,) = [rel["eccentricity"] for rel in slab["connections"] if rel["eccentricity"]]
    return eccentric["point_on_member"], eccentric["point_on_connection"]


@pytest.mark.parametrize("x, y", [(4.0, 3.0), (4.0, 0.0), (2.9, 1.3)])
def test_a_slab_is_joined_where_its_surfaces_axes_give_the_point(shells, x, y):
    """Its axes are turned a quarter from the global ones: the point's first coordinate is along global y."""
    on_slab, on_post = _joined(_data(shells.slab_on_a_post(x, y)))
    assert on_slab == pytest.approx([x, y, 0.0])
    assert on_post == pytest.approx([x, y, -shells.POST_ARM])


def test_the_point_is_read_in_the_files_length_unit(shells):
    on_slab, _ = _joined(_data(shells.restated(shells.slab_on_a_post(2.9, 1.3))))
    assert on_slab == pytest.approx([2.9, 1.3, 0.0])


def test_a_face_that_runs_against_its_surface_leaves_the_point_where_it_is(shells):
    ifc_file = shells.slab_on_a_post(2.9, 1.3)
    (face,) = ifc_file.by_type("IfcFaceSurface")
    face.SameSense = False
    on_slab, _ = _joined(_data(ifc_file))
    assert on_slab == pytest.approx([2.9, 1.3, 0.0])


def test_a_point_on_a_surface_may_have_two_coordinates(shells):
    ifc_file = shells.slab_on_a_post(2.9, 1.3)
    (relation,) = ifc_file.by_type("IfcRelConnectsWithEccentricity")
    relation.ConnectionConstraint.PointOnRelatingElement.Coordinates = (1.3, -2.9)
    on_slab, _ = _joined(_data(ifc_file))
    assert on_slab == pytest.approx([2.9, 1.3, 0.0])


@pytest.mark.parametrize(
    "point, taken",
    [
        ((4.0011, 2.9992, 0.0004), (4.0, 3.0, 0.0)),  # the corner
        ((3.9992, 2.9994, 0.0), (4.0, 3.0, 0.0)),  # and from inside, where a sliver of the slab would be left
        ((4.0011, 1.5, 0.0004), (4.0, 1.5, 0.0)),  # the side
        ((2.9, 1.3, 0.0012), (2.9, 1.3, 0.0)),  # the plane
        ((3.99, 1.3, 0.0), (3.99, 1.3, 0.0)),  # a centimetre inside: as the file has it
        ((4.01, 1.3, 0.0), (4.01, 1.3, 0.0)),  # and outside: a gap
    ],
)
def test_a_point_drawn_to_the_millimetre_is_on_the_slab(shells, point, taken):
    x, y, z = point
    ifc_file = shells.slab_on_a_post(4.0, 3.0)
    (relation,) = ifc_file.by_type("IfcRelConnectsWithEccentricity")
    relation.ConnectionConstraint.PointOnRelatingElement.Coordinates = (y, -x, z)
    data = _data(ifc_file)
    assert _joined(data)[0] == pytest.approx(taken, abs=1e-12)
    assert len(relation_gaps(data)) == (taken[0] > 4.0)


@pytest.mark.parametrize("decimals, pitch, yaw", [(3, 0.0, 30.0), (3, 20.0, 0.0), (4, 35.0, 25.0), (6, 35.0, 25.0)])
@pytest.mark.parametrize("at", [(4.0, 3.0), (2.9, 1.3)])
def test_a_rounded_slab_has_no_gap_at_its_post(shells, at, decimals, pitch, yaw):
    """The point comes from the axes of the surface, and the corners from their own coordinates."""
    data = _data(shells.turned(shells.slab_on_a_post(*at), decimals, pitch, yaw))
    assert relation_gaps(data) == []


@pytest.mark.parametrize("place, off", [((1.3, 2.9, 0.0), 2.9), ((1.3, -2.9, 0.25), 0.25)])
def test_a_point_off_the_slab_is_named(shells, caplog, place, off):
    """A point given by other axes, or off the slab's plane, is not on the slab: the model is stopped, naming the two
    and the relationship, or goes on with a warning where the check is left out."""
    ifc_file = shells.slab_on_a_post(2.9, 1.3)
    (relation,) = ifc_file.by_type("IfcRelConnectsWithEccentricity")
    relation.ConnectionConstraint.PointOnRelatingElement.Coordinates = place
    data = _data(ifc_file)
    where = f"'Slab' is {off:g} m from the point where IfcRelConnectsWithEccentricity #{relation.id()} joins it to"
    with pytest.raises(FreeConnectionsError, match=f"{where} .*'Post'"):
        check_gaps(data)
    with caplog.at_level(logging.WARNING):
        check_gaps(data, check_connections=False)
    assert where in caplog.text


def test_a_point_on_the_slab_is_no_gap(shells):
    check_gaps(_data(shells.slab_on_a_post(4.0, 3.0)))
