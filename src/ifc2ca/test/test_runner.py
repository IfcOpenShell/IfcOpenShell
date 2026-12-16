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
from ifc2ca.containers import container_command, find_container_engine
from ifc2ca.ifc2ca import Ifc2CAError


def installed(monkeypatch, *engines):
    """Stand in for the container engines found on the PATH."""
    monkeypatch.setattr(shutil, "which", lambda name: f"/usr/bin/{name}" if name in engines else None)


@pytest.fixture(autouse=True)
def docker_installed(monkeypatch):
    installed(monkeypatch, "docker")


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
    assert command[-2:] == ["run_aster", export.name]
    assert Path(paths["comm_path"]).exists() and export.exists()


def test_one_command_file_serves_every_mesh_of_the_model(project, calls):
    """The command file is the model's, named without a mesh size and the same whatever the mesh: each mesh's
    export file names it, with its own mesh file and results."""
    model = project.get_models()[0]
    texts, exports = [], []
    for size in (0.5, 0.25):
        mesh = project.create_mesh(model, {"mesh_size": size})
        paths = project.run_code_aster(mesh, "LoadCase")
        comm, export = Path(paths["comm_path"]), Path(paths["export_path"])
        assert comm.name == f"Model_{model.id()}_LC.comm"
        lines = export.read_text().splitlines()
        assert f"F comm {comm.name} D  1" in lines and f"F libr {mesh['name']}.med D  20" in lines
        assert f"F rmed {mesh['name']}_LC.rmed R  80" in lines
        texts.append(comm.read_text())
        exports.append(export.name)
    assert texts[0] == texts[1] and exports[0] != exports[1]


def test_the_default_image_is_simvias_code_aster(project, mesh, calls):
    project.run_code_aster(mesh, "Any")
    ((command, _),) = calls
    assert "docker.io/simvia/code_aster:17.4.22" in command


def test_the_container_sources_code_asters_environment_where_the_image_has_it(project, mesh, calls):
    paths = project.run_code_aster(mesh, "Any", docker_image="example/code_aster:1")
    ((command, _),) = calls
    image = command.index("example/code_aster:1")
    shell, flag, script, name = command[image + 1 : image + 5]
    assert (shell, flag, name) == ("bash", "-c", "ifc2ca")
    assert script == 'if [ -f /opt/activate.sh ]; then . /opt/activate.sh; fi; exec "$@"'
    assert command[image + 5 :] == ["run_aster", Path(paths["export_path"]).name]


def test_code_aster_runs_without_docker(project, mesh, calls):
    paths = project.run_code_aster(mesh, "LoadCase", with_docker=False)
    ((command, kwargs),) = calls
    assert command == ["run_aster", Path(paths["export_path"]).name]
    assert Path(kwargs["cwd"]) == project.folder_path


def test_code_aster_runs_with_the_given_launcher(project, mesh, calls):
    paths = project.run_code_aster(mesh, "Any", docker_image="example/code_aster:1", launcher="as_run")
    project.run_code_aster(mesh, "Any", with_docker=False, launcher="as_run")
    export = Path(paths["export_path"]).name
    (in_docker, _), (direct, _) = calls
    assert in_docker[-2:] == ["as_run", export]
    assert direct == ["as_run", export]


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


def test_docker_is_preferred_and_podman_found_where_only_it_is_installed(monkeypatch):
    installed(monkeypatch, "docker", "podman")
    assert find_container_engine() == "docker"
    installed(monkeypatch, "podman")
    assert find_container_engine() == "podman"
    installed(monkeypatch)
    assert find_container_engine() == "docker"


def test_code_aster_runs_in_podman_as_the_user_with_the_folder_relabelled(project, mesh, calls, monkeypatch):
    installed(monkeypatch, "podman")
    project.run_code_aster(mesh, "Any", docker_image="example/code_aster:1")
    ((command, _),) = calls
    assert command[:2] == ["podman", "run"]
    assert command[command.index("--user") + 1] == "0:0"
    assert command[command.index("-v") + 1] == f"{project.folder_path.resolve()}:/home/aster/shared:Z"
    assert command[command.index("-w") + 1] == "/home/aster/shared"


def test_docker_keeps_the_folder_and_the_images_user(project, mesh, calls):
    project.run_code_aster(mesh, "Any", docker_image="example/code_aster:1")
    ((command, _),) = calls
    assert command[command.index("-v") + 1] == f"{project.folder_path.resolve()}:/home/aster/shared"
    assert "--user" not in command


def test_the_container_engine_can_be_chosen(project, mesh, calls, monkeypatch):
    installed(monkeypatch, "docker", "podman")
    project.container_engine = "podman"
    project.run_code_aster(mesh, "Any")
    ((command, _),) = calls
    assert command[0] == "podman"


def test_an_unknown_container_engine_is_refused(tmp_path):
    with pytest.raises(ValueError, match="singularity"):
        container_command("singularity", tmp_path, "example/image:1", ["true"])


def test_salome_runs_in_the_given_image(project, monkeypatch):
    recorded = []

    def run(command, **kwargs):
        recorded.append(command)
        # Stand in for the mesh Salome writes.
        (project.folder_path / f"{mesh_name}.med").touch()
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(subprocess, "run", run)
    installed(monkeypatch, "podman")
    mesh_name = "Model_14_v0.5"
    project.set_salome_image("example/salome:1")
    mesh = project.create_mesh(project.get_models()[0], {"mesh_size": 0.5})
    (command,) = recorded
    script = project.folder_path / f"ScriptSalome_{mesh_name}.py"
    assert command[0] == "podman" and "example/salome:1" in command
    assert command[-3:] == ["salome", "-t", script.name]
    assert mesh["med_path"] == project.folder_path / f"{mesh_name}.med"
    # The script reads and writes its files where the folder is mounted in the container.
    text = script.read_text()
    assert f'med_path = r"/home/aster/shared/{mesh_name}.med"' in text
    assert 'json_path = r"/home/aster/shared/Model_14.json"' in text


def test_the_default_salome_image_is_simvias(project, monkeypatch):
    project.set_salome_image()
    assert project.salome_image == "docker.io/simvia/salome:9.16.0"


def use_image(project):
    project.set_salome_image("example/salome:1")


def use_installed(project):
    project.set_salome_path("/opt/salome/salome")


@pytest.mark.parametrize("use_salome", [use_image, use_installed])
def test_a_failed_salome_run_is_raised(project, monkeypatch, use_salome):
    monkeypatch.setattr(subprocess, "run", recording_run([], returncode=1))
    use_salome(project)
    with pytest.raises(Ifc2CAError, match="exit status 1"):
        project.create_mesh(project.get_models()[0], {"mesh_size": 0.5})


@pytest.mark.parametrize("use_salome", [use_image, use_installed])
def test_a_salome_run_without_a_mesh_is_raised(project, monkeypatch, use_salome):
    monkeypatch.setattr(subprocess, "run", recording_run([]))
    use_salome(project)
    project.folder_path.mkdir()
    (project.folder_path / "Model_14_v0.5.med").touch()  # left by an earlier run
    with pytest.raises(Ifc2CAError, match="no mesh"):
        project.create_mesh(project.get_models()[0], {"mesh_size": 0.5})


def test_a_local_salome_reads_and_writes_the_folder_itself(project, monkeypatch):
    recorded = []

    def run(command, **kwargs):
        recorded.append(command)
        # Stand in for the mesh Salome writes.
        (project.folder_path / "Model_14_v0.5.med").touch()
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(subprocess, "run", run)
    use_installed(project)
    mesh = project.create_mesh(project.get_models()[0], {"mesh_size": 0.5})
    (command,) = recorded
    assert command[:3] == ["python", Path("/opt/salome/salome"), "-t"]
    script = command[3].read_text()
    assert f'med_path = r"{mesh["med_path"].resolve()}"' in script


def test_the_salome_script_runs_standalone(project, mesh):
    script = mesh["script_path"].read_text()
    assert script.index("salome.standalone()") < script.index("salome.salome_init()")
