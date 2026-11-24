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


def test_a_large_coordinate_keeps_all_its_digits(project):
    # A member's origin places its results along it. Six significant digits gave 500000.0, 0.1234 off, as in a
    # model in georeferenced coordinates.
    beam = next(m for m in project.file.by_type("IfcStructuralCurveMember") if m.Name == "B1")
    (representation,) = beam.Representation.Representations
    representation.Items[0].EdgeStart.VertexGeometry.Coordinates = (500000.1234, 0.0, 4.0)
    data = project.parse_model(project.get_models()[0])
    assert list(next(m for m in data["members"] if m["Name"] == "B1")["origin"]) == [500000.1234, 0.0, 4.0]


def test_an_eccentric_connection_keeps_all_digits_of_its_point_on_the_member(shells, tmp_path):
    # The beam starts 0.1234567 from the knee and is joined to it with an eccentricity at its start; six significant
    # digits put the end of the rigid link at 0.123457.
    path = tmp_path / "hinged.ifc"
    shells.hinged_frame(beam_offset=0.1234567).write(str(path))
    project = Ifc2CA(path)
    data = project.parse_model(project.get_models()[0])
    beam = next(m for m in data["members"] if m["Name"] == "Beam")
    (eccentric,) = [rel["eccentricity"] for rel in beam["connections"] if rel["eccentricity"]]
    assert list(eccentric["point_on_member"]) == [0.1234567, 0.0, shells.HINGE_HEIGHT]
