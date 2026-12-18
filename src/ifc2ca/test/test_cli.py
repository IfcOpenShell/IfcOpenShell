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

import csv
import json
import logging
import shutil
import subprocess
import sys
from pathlib import Path

import ifcopenshell
import ifcopenshell.guid
import pytest

from ifc2ca import Ifc2CA
from ifc2ca.__main__ import _write_csv, main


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


def test_the_checks_after_a_run_are_shown_on_standard_error(ifc, capsys, monkeypatch):
    # The run's check lines are logged at INFO, which Python shows nowhere unless something handles it.
    def get_info(self):
        logging.getLogger("ifc2ca.ifc2ca").info("Load conversion LC1: shown")
        return {}

    monkeypatch.setattr("ifc2ca.ifc2ca.Ifc2CA.get_info", get_info)
    assert not logging.getLogger("ifc2ca").handlers
    assert main([ifc, "info"]) == 0
    assert "INFO Load conversion LC1: shown" in capsys.readouterr().err
    assert not logging.getLogger("ifc2ca").handlers


def test_mesh_passes_the_connection_check_choice(ifc, capsys, monkeypatch):
    calls = []
    monkeypatch.setattr(Ifc2CA, "create_mesh", lambda self, model, parameters, **kwargs: calls.append(kwargs) or {})
    assert main([ifc, "mesh", "--mesh-size", "0.5"]) == 0
    assert main([ifc, "mesh", "--mesh-size", "0.5", "--skip-connection-check"]) == 0
    assert calls == [{"check_connections": True}, {"check_connections": False}]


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
    assert calls == [["run_aster", f"{mesh['name']}_LC.export"]]
    as_run = [ifc, "run", "--mesh", mesh["name"], "--target", "LoadCase", "--no-docker", "--launcher", "as_run"]
    assert main(as_run) == 0
    assert calls[1] == ["as_run", f"{mesh['name']}_LC.export"]
    status[0] = 1
    with pytest.raises(SystemExit, match="exit status 1"):
        main(as_run)


def test_mesh_and_run_in_containers_of_the_chosen_engine(ifc, capsys, monkeypatch):
    calls = []

    def run(command, **kwargs):
        calls.append(command)
        if "salome" in command:
            # Stand in for the mesh Salome writes.
            (Path(ifc).parent / "portal_frame_ifc2ca" / "Model_14_v0.5.med").touch()
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(subprocess, "run", run)
    assert main([ifc, "mesh", "--mesh-size", "0.5", "--salome-image", "--engine", "podman"]) == 0
    mesh = json.loads(capsys.readouterr().out)
    assert calls[0][0] == "podman" and "docker.io/simvia/salome:9.16.0" in calls[0]
    assert main([ifc, "run", "--mesh", mesh["name"], "--engine", "docker", "--image", "example/code_aster:1"]) == 0
    assert calls[1][0] == "docker" and "example/code_aster:1" in calls[1]
    with pytest.raises(SystemExit):
        main([ifc, "mesh", "--mesh-size", "0.5", "--salome", "/opt/salome", "--salome-image"])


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


ROWS = [
    {"result": "Displacements", "case": "LC1", "item": "B1", "global_id": "gB1", "node": 3, "s": 0.5, "DX": 2.5e-05},
    {"result": "Reactions", "case": "LC1", "item": "Base", "global_id": "gBase", "x": 0.0, "FZ": 1000.0},
]


@pytest.fixture
def meshed(ifc, capsys, monkeypatch):
    """The frame meshed without Salome, a stand-in .med beside it, and read_results returning ROWS."""
    assert main([ifc, "mesh", "--mesh-size", "0.5"]) == 0
    mesh = json.loads(capsys.readouterr().out)
    Path(mesh["script_path"]).with_name(f"{mesh['name']}.med").touch()
    calls = []

    def read_results(self, mesh, target, fields):
        calls.append((mesh["name"], target, list(fields)))
        return ROWS

    monkeypatch.setattr("ifc2ca.ifc2ca.Ifc2CA.read_results", read_results)
    return mesh, calls


NESTED = {
    "Displacements": {"LC1": {"gB1": {"item": "B1", "node": [3], "s": [0.5], "DX": [2.5e-05]}}},
    "Reactions": {"LC1": {"gBase": {"item": "Base", "x": [0.0], "FZ": [1000.0]}}},
}
# The unit of each column of ROWS in the frame's file, which is in metres and newtons.
UNITS = {"s": "m", "DX": "m", "x": "m", "FZ": "N"}


def test_results_as_json_are_one_document_nested_by_field_case_and_item(ifc, meshed, tmp_path, capsys):
    mesh, calls = meshed
    output = tmp_path / "results.json"
    command = ["results", "--mesh", mesh["name"], "--fields", "Displacements", "Reactions", "--format", "json"]
    assert main([ifc, *command, "-o", str(output)]) == 0
    assert calls == [(mesh["name"], "Any", ["Displacements", "Reactions"])]
    text = output.read_text()
    assert json.loads(text) == {"units": UNITS, **NESTED}
    assert text.count("\n") == 1 and " " not in text  # no indentation
    assert f"results: {output} (2 rows)" in capsys.readouterr().out


@pytest.mark.parametrize("target, label", [("Any", "LC_COMB"), ("LoadCase", "LC"), ("LoadCombination", "COMB")])
def test_without_a_file_name_json_goes_beside_the_run_files_named_as_they_are(ifc, meshed, capsys, target, label):
    mesh, _ = meshed
    folder = Path(ifc).with_name(f"{Path(ifc).stem}_ifc2ca")
    assert main([ifc, "results", "--mesh", mesh["name"], "--target", target, "--format", "json"]) == 0
    assert [path.name for path in folder.glob("*.json") if "results" in path.name] == [
        f"{mesh['name']}_{label}_results.json"
    ]
    assert json.loads((folder / f"{mesh['name']}_{label}_results.json").read_text()) == {"units": UNITS, **NESTED}


def test_json_prints_to_standard_output_with_a_dash(ifc, meshed, capsys):
    mesh, _ = meshed
    command = ["results", "--mesh", mesh["name"], "--fields", "Displacements", "Reactions", "--format", "json"]
    assert main([ifc, *command, "-o", "-"]) == 0
    assert json.loads(capsys.readouterr().out) == {"units": UNITS, **NESTED}
    assert not Path("-").exists()


def test_a_csv_table_has_the_columns_of_every_row(tmp_path):
    output = tmp_path / "results.csv"
    _write_csv(ROWS, str(output))
    lines = output.read_text().splitlines()
    assert lines[0] == "result,case,item,global_id,node,s,DX,x,FZ"
    assert lines[1] == "Displacements,LC1,B1,gB1,3,0.5,2.5e-05,,"
    assert lines[2] == "Reactions,LC1,Base,gBase,,,,0.0,1000.0"


def test_one_field_as_csv_goes_to_the_file_given(ifc, meshed, tmp_path, capsys):
    mesh, _ = meshed
    output = tmp_path / "results.csv"
    assert main([ifc, "results", "--mesh", mesh["name"], "--fields", "Reactions", "-o", str(output)]) == 0
    assert output.read_text().splitlines() == [
        "result,case,item,global_id,x [m],FZ [N]",
        "Reactions,LC1,Base,gBase,0.0,1000.0",
    ]
    assert f"Reactions: {output} (1 rows)" in capsys.readouterr().out


def test_several_fields_as_csv_are_written_one_file_per_field(ifc, meshed, tmp_path, capsys):
    mesh, _ = meshed
    output = tmp_path / "box.csv"
    command = ["results", "--mesh", mesh["name"], "--fields", "Displacements", "Reactions", "--format", "csv"]
    assert main([ifc, *command, "-o", str(output)]) == 0
    assert not output.exists()
    displacements = (tmp_path / "box_Displacements.csv").read_text().splitlines()
    reactions = (tmp_path / "box_Reactions.csv").read_text().splitlines()
    assert displacements == ["result,case,item,global_id,node,s [m],DX [m]", "Displacements,LC1,B1,gB1,3,0.5,2.5e-05"]
    assert reactions == ["result,case,item,global_id,x [m],FZ [N]", "Reactions,LC1,Base,gBase,0.0,1000.0"]
    printed = capsys.readouterr().out
    assert "Displacements:" in printed and "box_Reactions.csv (1 rows)" in printed


@pytest.mark.parametrize("target, label", [("Any", "LC_COMB"), ("LoadCase", "LC"), ("LoadCombination", "COMB")])
def test_without_a_file_name_csv_goes_beside_the_run_files_named_as_they_are(ifc, meshed, capsys, target, label):
    mesh, calls = meshed
    folder = Path(ifc).with_name(f"{Path(ifc).stem}_ifc2ca")
    before = Path(ifc).read_bytes()
    command = ["results", "--mesh", mesh["name"], "--target", target, "--fields", "Displacements", "Reactions"]
    assert main([ifc, *command]) == 0
    assert calls == [(mesh["name"], target, ["Displacements", "Reactions"])]
    displacements = folder / f"{mesh['name']}_{label}_Displacements.csv"
    reactions = folder / f"{mesh['name']}_{label}_Reactions.csv"
    assert displacements.read_text().splitlines() == [
        "result,case,item,global_id,node,s [m],DX [m]",
        "Displacements,LC1,B1,gB1,3,0.5,2.5e-05",
    ]
    assert reactions.read_text().splitlines() == [
        "result,case,item,global_id,x [m],FZ [N]",
        "Reactions,LC1,Base,gBase,0.0,1000.0",
    ]
    assert f"Reactions: {reactions} (1 rows)" in capsys.readouterr().out
    assert Path(ifc).read_bytes() == before


def test_the_csv_names_carry_the_label_of_the_run_files(ifc, meshed, capsys, monkeypatch):
    # The label is the one run_code_aster names the .export with, read from the same place, for each target.
    mesh, _ = meshed
    monkeypatch.setattr(subprocess, "run", lambda command, **kwargs: subprocess.CompletedProcess(command, 0))
    for target in ("Any", "LoadCase", "LoadCombination"):
        assert main([ifc, "run", "--mesh", mesh["name"], "--target", target, "--no-docker"]) == 0
        export = Path(json.loads(capsys.readouterr().out)["export_path"])
        assert main([ifc, "results", "--mesh", mesh["name"], "--target", target, "--fields", "Reactions"]) == 0
        assert (export.parent / f"{export.stem}_Reactions.csv").exists()
        capsys.readouterr()


def _add_second_model(path: Path) -> list[str]:
    """Add to the file a second structural analysis model with the first one's members and loads; their GlobalIds."""
    f = ifcopenshell.open(str(path))
    (first,) = f.by_type("IfcStructuralAnalysisModel")
    second = f.create_entity(
        "IfcStructuralAnalysisModel",
        GlobalId=ifcopenshell.guid.new(),
        Name="Second",
        PredefinedType=first.PredefinedType,
        SharedPlacement=first.SharedPlacement,
        LoadedBy=first.LoadedBy,
    )
    for rel in first.IsGroupedBy:
        f.create_entity(
            "IfcRelAssignsToGroup",
            GlobalId=ifcopenshell.guid.new(),
            RelatedObjects=rel.RelatedObjects,
            RelatingGroup=second,
        )
    f.write(str(path))
    return [first.GlobalId, second.GlobalId]


def test_two_models_of_one_file_keep_their_csv_files_apart(ifc, capsys, monkeypatch):
    models = _add_second_model(Path(ifc))
    meshes = []
    for global_id in models:
        assert main([ifc, "-m", global_id, "mesh", "--mesh-size", "0.5"]) == 0
        mesh = json.loads(capsys.readouterr().out)
        Path(mesh["script_path"]).with_name(f"{mesh['name']}.med").touch()
        meshes.append(mesh["name"])
    assert len(set(meshes)) == 2

    def read_results(self, mesh, target, fields):
        return [{**row, "item": mesh["name"]} for row in ROWS]

    monkeypatch.setattr("ifc2ca.ifc2ca.Ifc2CA.read_results", read_results)
    for global_id, name in zip(models, meshes):
        assert main([ifc, "-m", global_id, "results", "--mesh", name, "--fields", "Displacements", "Reactions"]) == 0
    folder = Path(ifc).with_name(f"{Path(ifc).stem}_ifc2ca")
    written = sorted(path.name for path in folder.glob("*.csv"))
    expected = sorted(f"{name}_LC_COMB_{field}.csv" for name in meshes for field in ("Displacements", "Reactions"))
    assert written == expected
    for name in meshes:
        for field in ("Displacements", "Reactions"):
            (row,) = list(csv.DictReader(open(folder / f"{name}_LC_COMB_{field}.csv", encoding="utf-8")))
            assert row["item"] == name


def test_csv_without_a_file_name_needs_a_case_to_name_it(shells, tmp_path, capsys):
    # The box has load cases and no combinations: --target LoadCombination has no run, so no name.
    ifc = str(tmp_path / "box.ifc")
    shells.box("pinned", "pinned").write(ifc)
    assert main([ifc, "mesh", "--mesh-size", "0.5"]) == 0
    mesh = json.loads(capsys.readouterr().out)
    Path(mesh["script_path"]).with_name(f"{mesh['name']}.med").touch()
    with pytest.raises(SystemExit, match="no load cases or combinations to read with --target LoadCombination"):
        main([ifc, "results", "--mesh", mesh["name"], "--target", "LoadCombination"])


def test_one_csv_field_prints_to_standard_output_with_a_dash(ifc, meshed, capsys):
    mesh, _ = meshed
    folder = Path(ifc).with_name(f"{Path(ifc).stem}_ifc2ca")
    assert main([ifc, "results", "--mesh", mesh["name"], "--fields", "Reactions", "-o", "-"]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "result,case,item,global_id,x [m],FZ [N]",
        "Reactions,LC1,Base,gBase,0.0,1000.0",
    ]
    assert not list(folder.glob("*.csv")) and not Path("-").exists()


def test_several_csv_fields_to_standard_output_are_refused(ifc, meshed, capsys):
    mesh, calls = meshed
    command = ["results", "--mesh", mesh["name"], "--fields", "Displacements", "Reactions", "-o", "-"]
    with pytest.raises(SystemExit, match="-o - prints one CSV field; drop -o, or give a file name"):
        main([ifc, *command])
    assert calls == [] and capsys.readouterr().out == ""


def test_results_are_csv_by_default(ifc, meshed):
    mesh, _ = meshed
    assert main([ifc, "results", "--mesh", mesh["name"]]) == 0
    folder = Path(ifc).with_name(f"{Path(ifc).stem}_ifc2ca")
    assert [path.name for path in folder.glob("*.csv")] == [f"{mesh['name']}_LC_COMB_InternalForces.csv"]


def test_results_as_json_leave_the_ifc_file_as_it_was(ifc, meshed):
    mesh, _ = meshed
    before = Path(ifc).read_bytes()
    assert main([ifc, "results", "--mesh", mesh["name"], "--format", "json"]) == 0
    assert Path(ifc).read_bytes() == before
