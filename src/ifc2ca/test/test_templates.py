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

import jinja2
import pytest

from ifc2ca import Ifc2CA
from ifc2ca.scriptCodeAster import CommandFileConstructor


@pytest.fixture
def project(portal_frame_path, tmp_path):
    path = tmp_path / portal_frame_path.name
    shutil.copy(portal_frame_path, path)
    return Ifc2CA(path)


def test_the_command_file_renders_for_load_cases_and_combinations(project, tmp_path):
    data = project.parse_model(project.get_models()[0])
    comm_path = tmp_path / "portal_frame.comm"
    CommandFileConstructor(data).create_comm(comm_path, cases=["LC", "COMB"])
    comm = comm_path.read_text()
    assert comm.index("DEBUT()") < comm.index("AFFE_MODELE") < comm.index("FIN()")
    assert "{{" not in comm and "{%" not in comm


def test_the_analysis_uses_the_mult_front_solver(project, tmp_path):
    data = project.parse_model(project.get_models()[0])
    comm_path = tmp_path / "portal_frame.comm"
    CommandFileConstructor(data).create_comm(comm_path, cases=["LC"])
    comm = comm_path.read_text()
    assert "METHODE='MULT_FRONT'" in comm
    assert "STOP_SINGULIER" not in comm


def test_the_salome_script_renders(project):
    result = project.create_mesh(project.get_models()[0], {"mesh_size": 0.5})
    script = result["script_path"].read_text()
    assert result["name"] in script
    assert "{{" not in script and "{%" not in script


def test_templates_load_by_their_jinja_names_only(project):
    assert project.env.get_template("codeaster/start_process.jinja")
    with pytest.raises(jinja2.TemplateNotFound):
        project.env.get_template("codeaster/start_process.py")
