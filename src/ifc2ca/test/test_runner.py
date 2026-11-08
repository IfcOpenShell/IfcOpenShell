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
import subprocess
from pathlib import Path

import pytest

from ifc2ca import Ifc2CA
from ifc2ca.ifc2ca import Ifc2CAError


@pytest.fixture
def project(portal_frame_path, tmp_path):
    path = tmp_path / portal_frame_path.name
    shutil.copy(portal_frame_path, path)
    return Ifc2CA(path)


def recording_run(recorded, returncode=0):
    def run(command, **kwargs):
        recorded.append((command, kwargs))
        return subprocess.CompletedProcess(command, returncode)

    return run


@pytest.fixture
def calls(monkeypatch):
    recorded = []
    monkeypatch.setattr(subprocess, "run", recording_run(recorded))
    return recorded


@pytest.fixture
def mesh(project):
    return project.create_mesh(project.get_models()[0], {"mesh_size": 0.5})


def test_code_aster_runs_in_the_given_docker_image(project, mesh, calls):
    paths = project.run_code_aster(mesh, "Any", docker_image="example/code_aster:1")
    ((command, _),) = calls
    export = Path(paths["export_path"])
    assert export.name == f"{mesh['name']}_LC_COMB.export"
    assert command[0] == "docker" and "example/code_aster:1" in command
    assert command[-2:] == ["as_run", export.name]
    assert Path(paths["comm_path"]).exists() and export.exists()


def test_code_aster_runs_without_docker(project, mesh, calls):
    paths = project.run_code_aster(mesh, "LoadCase", with_docker=False)
    ((command, kwargs),) = calls
    assert command == ["as_run", Path(paths["export_path"]).name]
    assert Path(kwargs["cwd"]) == project.folder_path


def test_code_aster_runs_with_the_given_launcher(project, mesh, calls):
    paths = project.run_code_aster(mesh, "Any", docker_image="example/code_aster:1", launcher="run_aster")
    project.run_code_aster(mesh, "Any", with_docker=False, launcher="run_aster")
    export = Path(paths["export_path"]).name
    (in_docker, _), (direct, _) = calls
    assert in_docker[-3:] == ["example/code_aster:1", "run_aster", export]
    assert direct == ["run_aster", export]


def test_docker_runs_without_a_terminal(project, mesh, calls):
    # Docker refuses a terminal when standard input is not one, as in scripts and CI.
    project.run_code_aster(mesh, "Any")
    ((command, _),) = calls
    assert not {"-t", "-i", "-ti", "-it", "--tty", "--interactive"} & set(command)


def test_a_failed_run_is_raised(project, mesh, monkeypatch):
    recorded = []
    monkeypatch.setattr(subprocess, "run", recording_run(recorded, returncode=1))
    with pytest.raises(Ifc2CAError, match="exit status 1") as raised:
        project.run_code_aster(mesh, "LoadCase", launcher="run_aster")
    assert f"{mesh['name']}_LC.mess" in str(raised.value)
    assert len(recorded) == 1


def test_an_unknown_target_is_refused(project, mesh, calls):
    with pytest.raises(ValueError):
        project.run_code_aster(mesh, "Everything")
    assert calls == []


def test_the_salome_script_runs_standalone(project, mesh):
    script = mesh["script_path"].read_text()
    assert script.index("salome.standalone()") < script.index("salome.salome_init()")
