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

"""Loads ifc2ca does not convert are refused by name before anything is written: a point load on a member, which
was written as a load per length, and a load with geometry of its own, which was applied over its whole item.
Point loads on point connections and loads over whole members are read as before (test_loads.py)."""

import shutil

import pytest

from ifc2ca import Ifc2CA
from ifc2ca.__main__ import main
from ifc2ca.ifc2ca import Ifc2CAError


@pytest.fixture
def project(portal_frame_path, tmp_path):
    path = tmp_path / portal_frame_path.name
    shutil.copy(portal_frame_path, path)
    return Ifc2CA(path)


def _move_point_load_to(project, item):
    (action,) = project.file.by_type("IfcStructuralPointAction")
    (rel,) = action.AssignedToStructuralItem
    rel.RelatingElement = item
    return action


def test_a_point_load_on_a_curve_member_is_refused(project):
    beam = next(m for m in project.file.by_type("IfcStructuralCurveMember") if m.Name == "B1")
    action = _move_point_load_to(project, beam)
    with pytest.raises(Ifc2CAError) as refusal:
        project.parse_model(project.get_models()[0])
    message = str(refusal.value)
    assert message.startswith(f"IfcStructuralPointAction #{action.id()} ")
    assert f"IfcStructuralCurveMember #{beam.id()} 'B1': a point load on a member is not supported" in message
    assert "Put it on an IfcStructuralPointConnection" in message


def test_a_point_load_on_a_surface_member_is_refused(shells, tmp_path):
    f = shells.plate()
    (panel,) = f.by_type("IfcStructuralSurfaceMember")
    (group,) = [g for g in f.by_type("IfcStructuralLoadGroup") if g.PredefinedType == "LOAD_GROUP"]
    action = f.create_entity(
        "IfcStructuralPointAction",
        GlobalId=shells.Builder.guid(None),
        Name="Point",
        AppliedLoad=f.create_entity("IfcStructuralLoadSingleForce", ForceZ=-1000.0),
        GlobalOrLocal="GLOBAL_COORDS",
        DestabilizingLoad=False,
    )
    f.create_entity(
        "IfcRelConnectsStructuralActivity",
        GlobalId=shells.Builder.guid(None),
        RelatingElement=panel,
        RelatedStructuralActivity=action,
    )
    f.create_entity(
        "IfcRelAssignsToGroup", GlobalId=shells.Builder.guid(None), RelatedObjects=[action], RelatingGroup=group
    )
    project = Ifc2CA(ifc_file=f)
    with pytest.raises(Ifc2CAError, match="'Plate': a point load on a member is not supported"):
        project.parse_model(project.get_models()[0])


def test_a_load_with_geometry_of_its_own_is_refused(project):
    (action,) = project.file.by_type("IfcStructuralLinearAction")
    beam = action.AssignedToStructuralItem[0].RelatingElement
    action.Representation = beam.Representation
    with pytest.raises(Ifc2CAError, match="a load with geometry of its own is not supported"):
        project.parse_model(project.get_models()[0])


def test_the_command_line_refuses_in_one_line_and_writes_nothing(project, capsys):
    beam = next(m for m in project.file.by_type("IfcStructuralCurveMember") if m.Name == "B1")
    _move_point_load_to(project, beam)
    project.save()
    assert not project.folder_path.exists()
    for command in (["parse"], ["mesh", "--mesh-size", "0.5"]):
        with pytest.raises(SystemExit) as stop:
            main([str(project.path), *command])
        assert "a point load on a member is not supported" in str(stop.value.code)
        assert "\n" not in str(stop.value.code)
    assert not project.folder_path.exists()
