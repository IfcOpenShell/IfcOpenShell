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

"""A connection whose nodes have directions that nothing reaches is restrained in them, with a warning naming it.

Left free along a direction no relation, restraint or spring reaches, a connection node is a zero pivot to
Code_Aster. The direction reaches nothing, so restraining it changes no result while no load acts along it; the
warning asks for the model to be corrected. A load along such a direction has no path, and the model is refused.
The expected free directions are stated by hand for each model."""

import logging
import subprocess

import numpy as np
import pytest

from ifc2ca import Ifc2CA
from ifc2ca.connectivity import FreeConnectionsError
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


def _warnings(caplog):
    return [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING and r.name.startswith("ifc2ca")]


def test_the_warning_names_the_connection_and_its_free_directions(shells, caplog):
    data = _data(shells.hinged_frame(column="pinned"))
    knee = next(conn for conn in data["connections"] if conn["Name"] == "Knee")
    CommandFileConstructor(data).prepare()
    (message,) = _warnings(caplog)
    assert message.startswith("The model leaves directions of 1 connection(s) that no member, restraint or spring")
    assert "which changes no result while no load acts along them. Restrain them in the model instead" in message
    assert message.endswith(knee["ref_id"].replace("|", " #") + " 'Knee': rotations about x, y, z")


def test_the_free_directions_are_restrained_on_the_connection(shells):
    # The knee, which states no condition of its own, gains a row for each free rotation; the fixed base keeps
    # its six.
    data = _data(shells.hinged_frame(column="pinned"))
    CommandFileConstructor(data).prepare()
    liaisons = {conn["Name"]: conn["liaisons"] for conn in data["connections"]}
    assert liaisons["Knee"]["dofs"] == [ROTATIONS] * 3
    assert np.allclose(liaisons["Knee"]["coeffs"], np.eye(3))
    assert len(liaisons["Base"]["names"]) == 6


def test_each_free_connection_is_named_once(shells, caplog):
    CommandFileConstructor(_data(shells.box("pinned", "pinned", master=False))).prepare()
    (message,) = _warnings(caplog)
    assert message.startswith("The model leaves directions of 8 connection(s)")
    assert len(message.splitlines()) == 1 + 8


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


def test_run_code_aster_runs_with_the_warning(hinged_project, caplog):
    project, mesh, runs = hinged_project
    project.run_code_aster(mesh, "LoadCase")
    assert len(runs) == 1
    assert any("'Knee': rotations about x, y, z" in message for message in _warnings(caplog))


def _knee_moment(ifc_file, moment):
    """The frame with a moment about global y added to the point load on its knee, which pushes it along x."""
    (load,) = ifc_file.by_type("IfcStructuralLoadSingleForce")
    assert load.ForceX and not load.MomentY
    load.MomentY = moment
    return ifc_file


def _knee_line(data):
    knee = next(conn for conn in data["connections"] if conn["Name"] == "Knee")
    return knee["ref_id"].replace("|", " #") + " 'Knee': rotation about y, loaded in LC1"


def test_a_load_along_a_direction_nothing_reaches_is_refused_naming_it(shells):
    # Both members release the knee's rotations, so its moment has no path; its force along x has one.
    data = _data(_knee_moment(shells.hinged_frame(column="pinned"), 1e3))
    with pytest.raises(FreeConnectionsError) as raised:
        CommandFileConstructor(data).prepare()
    message = str(raised.value)
    assert message.startswith("1 load(s) act along a direction of a connection that no member, restraint or spring")
    assert message.endswith(_knee_line(data))
    assert "translation" not in message and "about x" not in message and "about z" not in message


def test_a_load_along_a_direction_a_member_reaches_is_written(shells):
    # The column is rigid to the knee, so the knee's rotations are reached and its moment goes into the column.
    data = _data(_knee_moment(shells.hinged_frame(), 1e3))
    CommandFileConstructor(data).prepare()
    knee = next(conn for conn in data["connections"] if conn["Name"] == "Knee")
    assert knee["free_directions"] == [] and knee["loads"]["loadsLC"]["MY"][0] == pytest.approx(1e3)


def test_a_load_along_a_direction_nothing_reaches_is_a_warning_when_the_check_is_skipped(shells, caplog):
    data = _data(_knee_moment(shells.hinged_frame(column="pinned"), 1e3))
    CommandFileConstructor(data).prepare(check_connections=False)
    assert any(message.endswith(_knee_line(data)) for message in _warnings(caplog))
    knee = next(conn for conn in data["connections"] if conn["Name"] == "Knee")
    assert knee["liaisons"]["dofs"] == [ROTATIONS] * 3
