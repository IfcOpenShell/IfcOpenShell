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

import logging

import pytest

from ifc2ca import Ifc2CA


@pytest.fixture
def project(portal_frame_path):
    project = Ifc2CA(portal_frame_path)
    # Group the knee action straight into its load case, with no load group, as some exports do.
    action = project.file.by_type("IfcStructuralPointAction")[0]
    (assignment,) = action.HasAssignments
    load_group = assignment.RelatingGroup
    (case_assignment,) = load_group.HasAssignments
    assignment.RelatingGroup = case_assignment.RelatingGroup
    return project


def test_grouped_actions_still_load_the_model(generator, project):
    data = project.parse_model(project.get_models()[0])
    beam = next(m for m in data["members"] if m["Name"] == "B1")["loads"]
    assert beam["loadsLC"] == {"FZ": pytest.approx([generator.BEAM_LINEAR_FORCE_Z, 0.0])}


def test_an_action_in_no_load_group_is_skipped_with_a_warning(project, caplog):
    with caplog.at_level(logging.WARNING, logger="ifc2ca.ifc2ca"):
        data = project.parse_model(project.get_models()[0])
    assert next(c for c in data["connections"] if c["Name"] == "N2")["loads"] is None
    assert "in no load group" in caplog.text and "IfcStructuralPointAction" in caplog.text
