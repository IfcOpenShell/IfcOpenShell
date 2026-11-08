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

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from ifc2ca.__main__ import main


@pytest.fixture
def ifc(portal_frame_path, tmp_path):
    path = tmp_path / portal_frame_path.name
    shutil.copy(portal_frame_path, path)
    return str(path)


def test_info_and_parse(ifc, tmp_path, capsys):
    assert main([ifc, "info"]) == 0
    (info,) = json.loads(capsys.readouterr().out).values()
    assert info["number_of_members"] == 3
    output = tmp_path / "model.json"
    assert main([ifc, "parse", "-o", str(output)]) == 0
    assert sorted(m["Name"] for m in json.loads(output.read_text())["members"]) == ["B1", "C1", "C2"]


def test_mesh_then_run_without_docker(ifc, capsys, monkeypatch):
    assert main([ifc, "mesh", "--mesh-size", "0.5"]) == 0
    mesh = json.loads(capsys.readouterr().out)
    assert Path(mesh["script_path"]).exists()
    # The mesh command only writes the Salome script; stand in for the .med Salome would write.
    Path(mesh["script_path"]).with_name(f"{mesh['name']}.med").touch()
    calls = []
    status = [0]

    def run(command, **kwargs):
        calls.append(command)
        return subprocess.CompletedProcess(command, status[0])

    monkeypatch.setattr(subprocess, "run", run)
    assert main([ifc, "run", "--mesh", mesh["name"], "--target", "LoadCase", "--no-docker"]) == 0
    assert calls == [["as_run", f"{mesh['name']}_LC.export"]]
    run_aster = [ifc, "run", "--mesh", mesh["name"], "--target", "LoadCase", "--no-docker", "--launcher", "run_aster"]
    assert main(run_aster) == 0
    assert calls[1] == ["run_aster", f"{mesh['name']}_LC.export"]
    status[0] = 1
    with pytest.raises(SystemExit, match="exit status 1"):
        main(run_aster)


def test_unknown_model_and_mesh_are_refused(ifc):
    with pytest.raises(SystemExit, match="No structural analysis model"):
        main([ifc, "-m", "0000000000000000000000", "parse"])
    with pytest.raises(SystemExit, match="No mesh named"):
        main([ifc, "run", "--mesh", "Model_1_v9"])


def test_the_module_runs_as_a_command():
    root = Path(__file__).resolve().parents[1]
    result = subprocess.run([sys.executable, "-m", "ifc2ca", "-h"], cwd=root, capture_output=True, text=True)
    assert result.returncode == 0
    assert "info" in result.stdout and "results" in result.stdout
