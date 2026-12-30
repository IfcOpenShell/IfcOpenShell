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
from pathlib import Path

import meshlane
import numpy as np
import pytest
from fake_mesh import element_forces

from ifc2ca import Ifc2CA, ca2ifc, internal_forces


def _named(items, name):
    return next(item for item in items if item["Name"] == name)


def _mesh(members, n_cases):
    """A stand-in for a code_aster result file: each member is two line cells tagged with its group."""
    points, index = [], {}

    def point(xyz):
        key = tuple(round(c, 6) for c in xyz)
        if key not in index:
            index[key] = len(points)
            points.append(key)
        return index[key]

    cells, tags, cell_tags, member_points = [], [], {}, {}
    for tag, member in enumerate(members, start=1):
        start, end = member["geometry"]
        a, m, b = point(start), point([(s + e) / 2 for s, e in zip(start, end)]), point(end)
        cells += [[a, m], [m, b]]
        tags += [tag, tag]
        cell_tags[tag] = [ca2ifc.getGroupName(member["ref_id"])]
        member_points[member["Name"]] = [a, m, b]

    n = len(points)
    point_data = {}
    for i in range(n_cases):
        point_data[f"ELEMENT_FORCE[{i}] - {i + 1}"] = np.array(
            [[1000.0 * (i + 1), 0.0, 10.0 * p, 0.0, 100.0 * (i + 1) + p, 0.0] for p in range(n)]
        )
        point_data[f"MODEL_DISP[{i}] - {i + 1}"] = np.array(
            [[0.0, 0.0, -0.001 * (i + 1) * p, 0.0, 0.0, 0.0] for p in range(n)]
        )
    mesh = meshlane.Mesh(
        np.array(points), [("line", np.array(cells))], point_data=point_data, cell_data={"cell_tags": [np.array(tags)]}
    )
    mesh.cell_tags = cell_tags
    return mesh, member_points


@pytest.fixture
def project(portal_frame_path, tmp_path):
    path = tmp_path / portal_frame_path.name
    shutil.copy(portal_frame_path, path)
    return Ifc2CA(path)


@pytest.fixture
def written(project, monkeypatch):
    model = project.get_models()[0]
    mesh = project.create_mesh(model, {"mesh_size": 0.5})
    data = project.parse_model(model)
    meshes = {
        "LC": _mesh(data["members"], len(data["load_cases"])),
        "COMB": _mesh(data["members"], len(data["load_combinations"])),
    }
    for scope in meshes:
        (project.folder_path / f"{mesh['name']}_{scope}.rmed").touch()

    def read(path, *args, **kwargs):
        return meshes[Path(path).stem.rsplit("_", 1)[1]][0]

    monkeypatch.setattr(meshlane, "read", read)
    monkeypatch.setattr(internal_forces, "read_element_forces", lambda path: element_forces(read(path)))
    rows = project.write_results_to_ifc(mesh, "Any", ["InternalForces", "Displacements"])
    return model, rows, meshes


def test_written_results_read_back_per_load_case(project, written):
    model, rows, meshes = written
    assert len(rows) > 0
    data = project.parse_model_results(model, "INTERNAL_FORCE")
    assert sorted(case["Name"] for case in data["result_cases"]) == [
        "Results for Dead",
        "Results for ULS",
        "Results for Wind",
    ]
    beam = _named(data["members"], "B1")["results"]
    assert [r["result_type"] for r in beam] == ["INTERNAL_FORCE"] * 3
    _, member_points = meshes["LC"]
    wind = _named(beam, "Internal Forces for Wind on B1")
    assert [v["MomentY"] for v in wind["AppliedLoad"]["Values"]] == [200.0 + p for p in member_points["B1"]]


def test_displacements_are_global_and_typed(project, written):
    model, _, _ = written
    data = project.parse_model_results(model, "GLOBAL_DISPLACEMENT")
    beam = _named(data["members"], "B1")["results"]
    assert len(beam) == 3
    assert {r["GlobalOrLocal"] for r in beam} == {"GLOBAL_COORDS"}


def test_results_are_written_to_ifc_with_nine_digits_and_read_with_all(project, monkeypatch, tmp_path):
    model = project.get_models()[0]
    mesh = project.create_mesh(model, {"mesh_size": 0.5})
    data = project.parse_model(model)
    result, _ = _mesh(data["members"], len(data["load_cases"]))
    # Every value a third of the stand-in's, so that each has 16 digits: 1000 / 3 = 333.3333333333333.
    result.point_data = {key: values / 3.0 for key, values in result.point_data.items()}
    (project.folder_path / f"{mesh['name']}_LC.rmed").touch()
    monkeypatch.setattr(meshlane, "read", lambda path, *args, **kwargs: result)
    monkeypatch.setattr(internal_forces, "read_element_forces", lambda path: element_forces(result))
    project.write_results_to_ifc(mesh, "LoadCase", ["InternalForces", "Displacements"])
    forces = [v.ForceX for v in project.file.by_type("IfcStructuralLoadSingleForce") if v.ForceX]
    assert 1000.0 / 3 != 333.333333 and 333.333333 in forces
    assert all(value == float(f"{value:.9g}") for value in forces)
    path = tmp_path / "written.ifc"
    project.file.write(str(path))
    text = path.read_text()
    assert "333.333333," in text and "333.3333333" not in text
    rows = project.read_results(mesh, "LoadCase", ["InternalForces"])
    assert 1000.0 / 3 in [row["N"] for row in rows]


def test_a_missing_result_file_writes_nothing(project):
    model = project.get_models()[0]
    mesh = project.create_mesh(model, {"mesh_size": 0.5})
    assert project.write_results_to_ifc(mesh, "Any", ["InternalForces"]) == []
    assert not model.HasResults


def test_an_unknown_case_scope_is_refused(project, tmp_path, monkeypatch):
    model = project.get_models()[0]
    data = project.parse_model(model)
    rmed = tmp_path / "x.rmed"
    rmed.touch()
    monkeypatch.setattr(meshlane, "read", lambda path, *args, **kwargs: _mesh(data["members"], 1)[0])
    with pytest.raises(AssertionError, match="SLS"):
        ca2ifc.results_to_ifc(project.file, model, rmed, "SLS", ["InternalForces"], data)
