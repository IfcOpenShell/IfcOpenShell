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
def project(portal_frame_path):
    return Ifc2CA(portal_frame_path.with_name("portal_frame_results.ifc"))


def _named(items, name):
    return next(item for item in items if item["Name"] == name)


def test_internal_forces_are_read_per_load_case(generator, project):
    data = project.parse_model_results(project.get_models()[0], result_type="INTERNAL_FORCE")
    assert [case["Name"] for case in data["result_cases"]] == ["Results for Dead", "Results for Wind"]
    results = _named(data["members"], "B1")["results"]
    assert [r["result_type"] for r in results] == ["INTERNAL_FORCE", "INTERNAL_FORCE"]
    moments = {r["Name"]: [v["MomentY"] for v in r["AppliedLoad"]["Values"]] for r in results}
    assert moments == {f"Internal Forces for {case} on B1": list(m) for case, m in generator.BEAM_MOMENT_Y.items()}
    assert _named(data["members"], "C1")["results"] is None


def test_results_are_filtered_by_type(generator, project):
    model = project.get_models()[0]
    displacements = _named(project.parse_model_results(model, "GLOBAL_DISPLACEMENT")["members"], "B1")["results"]
    assert [r["result_type"] for r in displacements] == ["GLOBAL_DISPLACEMENT"]
    assert [v["DisplacementZ"] for v in displacements[0]["AppliedLoad"]["Values"]] == list(
        generator.BEAM_DISPLACEMENT_Z["Dead"]
    )
    everything = _named(project.parse_model_results(model, "ALL")["members"], "B1")["results"]
    assert len(everything) == 3


def test_reactions_are_found_from_their_result_group(project):
    group = next(g for g in project.file.by_type("IfcStructuralResultGroup") if g.ObjectType == "GLOBAL_DISPLACEMENT")
    (reaction,) = project.get_reactions(result_group=group)
    assert project.get_result_group(reaction) == group


def test_an_unknown_result_type_is_refused(project):
    with pytest.raises(ValueError):
        project.parse_model_results(project.get_models()[0], result_type="STRESS")


def test_result_files_of_a_mesh_are_listed(portal_frame_path, tmp_path):
    path = tmp_path / portal_frame_path.name
    shutil.copy(portal_frame_path, path)
    project = Ifc2CA(path)
    model = project.get_models()[0]
    project.folder_path.mkdir()
    for scope in ("LC", "COMB"):
        (project.folder_path / f"Model_{model.id()}_v0.5_{scope}.rmed").touch()
    results = project.get_mesh_results(model, f"Model_{model.id()}_v0.5")
    assert sorted(r["scope"] for r in results) == ["COMB", "LC"]


def test_result_files_without_an_output_folder_are_refused(portal_frame_path, tmp_path):
    path = tmp_path / portal_frame_path.name
    shutil.copy(portal_frame_path, path)
    project = Ifc2CA(path)
    with pytest.raises(Exception, match="does not exist"):
        project.get_mesh_results(project.get_models()[0], "Model_1_v0.5")
