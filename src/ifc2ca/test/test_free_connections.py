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

"""A connection whose nodes have directions that nothing reaches is refused, by name, before anything is written.

Left free along a direction no relation, restraint or spring reaches, a connection node is a zero pivot to
Code_Aster. ifc2ca does not change the model to remove it: the model is refused, or with check_connections False
written as it is with a warning. The expected free directions are stated by hand for each model."""

import logging
import subprocess

import numpy as np
import pytest

from ifc2ca import Ifc2CA
from ifc2ca.connectivity import FreeConnectionsError
from ifc2ca.ifc2ca import Ifc2CAError
from ifc2ca.scriptCodeAster import CommandFileConstructor

ROTATIONS = ("DRX", "DRY", "DRZ")


def _data(ifc_file):
    project = Ifc2CA(ifc_file=ifc_file)
    return project.parse_model(project.get_models()[0])


def _free(ifc_file):
    """The free directions of each connection, by name: (degrees of freedom, direction) pairs."""
    data = _data(ifc_file)
    CommandFileConstructor(data).prepare(check_connections=False)
    return {
        conn["Name"]: [(tuple(dofs), np.array(axis)) for dofs, axis in conn["free_directions"]]
        for conn in data["connections"]
    }


def _rotations_free_about_every_axis(free):
    assert [dofs for dofs, _ in free] == [ROTATIONS] * 3
    assert np.allclose(np.array([axis for _, axis in free]), np.eye(3))


@pytest.mark.parametrize("variant", ["pp", "ff", "fp", "ps", "fs", "js", "jr"])
def test_a_box_with_one_panel_rigid_to_each_joint_leaves_nothing_free(shells, variant):
    free = _free(shells.box(*shells.BOX_VARIANTS[variant]))
    assert len(free) == 12 and all(directions == [] for directions in free.values())


@pytest.mark.parametrize("variant", ["pp", "ff", "fp", "ps", "fs", "js", "jr"])
def test_a_box_with_both_panels_released_leaves_the_joint_rotations_free(shells, variant):
    free = _free(shells.box(*shells.BOX_VARIANTS[variant], master=False))
    assert len(free) == 12
    joint, _ = shells.BOX_VARIANTS[variant]
    for name, directions in free.items():
        if name.startswith("Joint") and joint == "pinned":
            # Both panels release the joint's rotations: all three are free, translations are not.
            _rotations_free_about_every_axis(directions)
        else:
            # Supports tie their wall fully; fixed joints tie, sprung joints spring, their rotations.
            assert directions == []


def test_a_rotation_released_about_some_axes_is_free_about_the_others(shells):
    # The roof and the south wall both tie their joint's rotation about their own x axis, which is global x along
    # that joint, and release the other two: the joint is free about y and z only.
    free = _free(shells.box("dof:t,t,t,t,f,f", "pinned", master=False))["Joint Roof-Wall S"]
    assert len(free) == 2 and all(dofs == ROTATIONS for dofs, _ in free)
    axes = np.array([axis for _, axis in free])
    assert np.allclose(axes @ (1.0, 0.0, 0.0), 0.0)
    assert np.linalg.matrix_rank(axes) == 2


def test_a_knee_rigid_to_its_column_leaves_nothing_free(shells):
    free = _free(shells.hinged_frame())
    assert all(directions == [] for directions in free.values())


def test_a_knee_pinned_to_both_members_leaves_its_rotations_free(shells):
    free = _free(shells.hinged_frame(column="pinned"))
    _rotations_free_about_every_axis(free["Knee"])
    assert free["Base"] == [] and free["Tip"] == []


def test_a_knee_joined_with_an_eccentricity_leaves_nothing_free(shells):
    # An eccentric relationship unifies the knee with the end of the beam's rigid link on all six degrees of
    # freedom, so the knee's rotations are reached although both relationships release them.
    free = _free(shells.hinged_frame(beam_offset=0.15, column="pinned"))
    assert free["Knee"] == []


def test_a_frame_leaves_nothing_free(portal_frame_path):
    free = _free(Ifc2CA(portal_frame_path).file)
    assert free and all(directions == [] for directions in free.values())


def test_the_refusal_names_the_connection_and_its_free_directions(shells):
    data = _data(shells.hinged_frame(column="pinned"))
    knee = next(conn for conn in data["connections"] if conn["Name"] == "Knee")
    with pytest.raises(FreeConnectionsError) as refusal:
        CommandFileConstructor(data).prepare()
    message = str(refusal.value)
    assert message.startswith("1 connection(s) leave directions that Code_Aster cannot solve:")
    expected = knee["ref_id"].replace("|", " #") + " 'Knee': rotations about x, y, z reach no member"
    assert expected in message
    assert "Make one of its relationships rigid in these directions, or give them a spring." in message


def test_each_free_connection_is_named_once(shells):
    with pytest.raises(FreeConnectionsError, match="^8 connection"):
        CommandFileConstructor(_data(shells.box("pinned", "pinned", master=False))).prepare()


def test_without_the_check_the_model_is_written_as_it_is_with_a_warning(shells, tmp_path, caplog):
    data = _data(shells.hinged_frame(column="pinned"))
    path = tmp_path / "hinged.comm"
    with caplog.at_level(logging.WARNING, logger="ifc2ca.scriptCodeAster"):
        CommandFileConstructor(data).create_comm(path, cases=["LC"], check_connections=False)
    assert path.exists()
    assert any("'Knee': rotations about x, y, z" in record.getMessage() for record in caplog.records)


@pytest.fixture
def hinged_project(shells, tmp_path, monkeypatch):
    """The frame pinned to its knee at both members, meshed without Salome, with Code_Aster runs recorded."""
    path = tmp_path / "hinged.ifc"
    shells.hinged_frame(column="pinned").write(str(path))
    project = Ifc2CA(path)
    mesh = project.create_mesh(project.get_models()[0], {"mesh_size": 0.5})
    runs = []

    def run(command, **kwargs):
        runs.append(command)
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(subprocess, "run", run)
    return project, mesh, runs


def test_run_code_aster_refuses_before_anything_runs(hinged_project):
    project, mesh, runs = hinged_project
    with pytest.raises(Ifc2CAError, match="'Knee': rotations about x, y, z"):
        project.run_code_aster(mesh, "LoadCase")
    assert runs == []


def test_run_code_aster_runs_without_the_check(hinged_project):
    project, mesh, runs = hinged_project
    project.run_code_aster(mesh, "LoadCase", check_connections=False)
    assert len(runs) == 1
