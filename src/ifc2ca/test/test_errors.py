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

import logging
import shutil

import pytest

from ifc2ca import Ifc2CA
from ifc2ca.ifc2ca import Ifc2CAError


@pytest.fixture
def project(portal_frame_path, tmp_path):
    path = tmp_path / portal_frame_path.name
    shutil.copy(portal_frame_path, path)
    return Ifc2CA(path)


def test_actions_without_load_are_logged(project, caplog):
    project.file.by_type("IfcStructuralLoadSingleForce")[0].ForceX = 0.0
    with caplog.at_level(logging.WARNING, logger="ifc2ca.ifc2ca"):
        data = project.parse_model(project.get_models()[0])
    assert next(c for c in data["connections"] if c["Name"] == "N2")["loads"] is None
    assert "not accounted for in the load assignments" in caplog.text


def test_a_mesh_without_salome_is_logged(project, caplog):
    with caplog.at_level(logging.WARNING, logger="ifc2ca.ifc2ca"):
        mesh = project.create_mesh(project.get_models()[0], {"mesh_size": 0.5})
    assert str(mesh["script_path"]) in caplog.text


def test_an_unsupported_representation_is_refused(project):
    member = project.file.by_type("IfcStructuralCurveMember")[0]
    member.Representation.Representations[0].RepresentationType = "Curve"
    with pytest.raises(Ifc2CAError, match="Curve"):
        project.parse_model(project.get_models()[0])
