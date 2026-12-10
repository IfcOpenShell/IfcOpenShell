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


def test_members_use_ifc_structural_terms(project):
    model = project.get_models()[0]
    assert sorted(member.Name for member in project.get_members(model)) == ["B1", "C1", "C2"]
    assert project.get_info()[project.get_ref_id(model)]["number_of_members"] == 3

    data = project.parse_model(model)
    assert sorted(member["Name"] for member in data["members"]) == ["B1", "C1", "C2"]
    relating = [rel["relating_member"] for member in data["members"] for rel in member["connections"]]
    assert len(relating) == 6
    assert all(ref.startswith("IfcStructuralCurveMember|") for ref in relating)

    mesh = project.create_mesh(model, {"mesh_size": 0.5})
    assert mesh["structural_model_id"] == model.id()


def test_the_element_names_are_gone(project):
    data = project.parse_model(project.get_models()[0])
    assert "elements" not in data
    with pytest.raises(AttributeError):
        project.get_elements
