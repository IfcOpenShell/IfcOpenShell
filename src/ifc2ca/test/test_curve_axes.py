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

import ifcopenshell.guid
import numpy as np
import pytest

from ifc2ca import Ifc2CA
from ifc2ca.ifc2ca import Ifc2CAError

R = np.sqrt(0.5)


@pytest.fixture
def project(portal_frame_path, tmp_path):
    path = tmp_path / portal_frame_path.name
    shutil.copy(portal_frame_path, path)
    return Ifc2CA(path)


def _beam(project):
    # B1 runs from (0, 0, 4) to (6, 0, 4), along global X.
    return next(m for m in project.file.by_type("IfcStructuralCurveMember") if m.Name == "B1")


def _orientation(project, name):
    data = project.parse_model(project.get_models()[0])
    return np.array(next(m for m in data["members"] if m["Name"] == name)["orientation"])


@pytest.mark.parametrize(
    "axis, expected",
    [
        # Tilted towards the edge: only the component of Axis normal to the edge counts.
        ((0.3, 0.0, 1.0), [(1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)]),
        # Tilted towards the edge and turned about it by 45 degrees.
        ((0.5, 1.0, 1.0), [(1.0, 0.0, 0.0), (0.0, R, -R), (0.0, R, R)]),
    ],
)
def test_a_tilted_axis_keeps_x_along_the_edge(project, axis, expected):
    _beam(project).Axis = project.file.createIfcDirection(axis)
    assert np.allclose(_orientation(project, "B1"), expected, atol=1e-6)


def test_an_axis_keeps_all_its_digits(project):
    # Turned about the edge by atan(0.3): y and z have components 0.95782628... and 0.28734788..., which a
    # rounding to six decimals would move by up to 5e-7.
    _beam(project).Axis = project.file.createIfcDirection((0.0, -0.3, 1.0))
    z = np.array([0.0, -0.3, 1.0]) / np.sqrt(1.09)
    orientation = _orientation(project, "B1")
    assert orientation[2] == pytest.approx(z, rel=1e-15, abs=1e-15)
    assert orientation[1] == pytest.approx(np.cross(z, (1.0, 0.0, 0.0)), rel=1e-15, abs=1e-15)


def test_an_axis_along_the_edge_is_refused(project):
    _beam(project).Axis = project.file.createIfcDirection((2.0, 0.0, 0.0))
    with pytest.raises(Ifc2CAError, match="parallel to its edge"):
        project.parse_model(project.get_models()[0])


def test_a_curve_connection_keeps_x_along_its_edge(project):
    f = project.file
    (representation,) = _beam(project).Representation.Representations
    topology = f.createIfcTopologyRepresentation(
        representation.ContextOfItems, "Reference", "Edge", representation.Items
    )
    connection = f.createIfcStructuralCurveConnection(
        ifcopenshell.guid.new(),
        Name="E1",
        Representation=f.createIfcProductDefinitionShape(Representations=[topology]),
        Axis=f.createIfcDirection((0.3, 0.0, 1.0)),
    )
    data = project.parse_connection(connection)
    assert np.allclose(data["orientation"], [(1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)], atol=1e-6)
