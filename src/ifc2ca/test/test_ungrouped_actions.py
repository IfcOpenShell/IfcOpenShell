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

"""IFC lets a LOAD_CASE group actions as well as load groups. An action grouped straight into its load case loads
that case, as it would through a load group; an action in neither is skipped with a warning."""

import logging

import ifcopenshell.util.element
import numpy as np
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


def test_an_action_grouped_in_its_load_case_loads_that_case(generator, project):
    data = project.parse_model(project.get_models()[0])
    knee = next(c for c in data["connections"] if c["Name"] == "N2")["loads"]
    assert knee["loadsLC"] == {"FX": pytest.approx([0.0, generator.KNEE_FORCE_X])}
    beam = next(m for m in data["members"] if m["Name"] == "B1")["loads"]
    assert beam["loadsLC"] == {"FZ": pytest.approx([generator.BEAM_LINEAR_FORCE_Z, 0.0])}


def test_the_load_case_totals_count_it_once(generator, portal_frame_path, project):
    totals = {c["Name"]: np.array(c["ifc_totals"]) for c in project.parse_model(project.get_models()[0])["load_cases"]}
    original = Ifc2CA(portal_frame_path)
    expected = {
        c["Name"]: np.array(c["ifc_totals"]) for c in original.parse_model(original.get_models()[0])["load_cases"]
    }
    assert totals["Wind"][0] == pytest.approx(generator.KNEE_FORCE_X)
    for name in expected:
        assert totals[name] == pytest.approx(expected[name])


def test_a_plain_load_group_typed_as_a_load_case_is_read_as_one(generator, project):
    """IFC lets a plain IfcStructuralLoadGroup with PredefinedType LOAD_CASE be a load case, as RFEM writes it."""
    f = project.file
    case = project.get_load_group(f.by_type("IfcStructuralPointAction")[0])
    attributes = case.get_info(recursive=False, include_identifier=False)
    del attributes["type"], attributes["SelfWeightCoefficients"]
    plain = f.create_entity("IfcStructuralLoadGroup", **attributes)
    for inverse in f.get_inverse(case):
        ifcopenshell.util.element.replace_attribute(inverse, case, plain)
    f.remove(case)
    data = project.parse_model(project.get_models()[0])
    assert [c["Name"] for c in data["load_cases"]] == ["Dead", "Wind"]
    knee = next(c for c in data["connections"] if c["Name"] == "N2")["loads"]
    assert knee["loadsLC"] == {"FX": pytest.approx([0.0, generator.KNEE_FORCE_X])}


def test_an_action_in_no_load_group_or_case_is_skipped_with_a_warning(project, caplog):
    action = project.file.by_type("IfcStructuralPointAction")[0]
    (assignment,) = action.HasAssignments
    project.file.remove(assignment)
    with caplog.at_level(logging.WARNING, logger="ifc2ca.ifc2ca"):
        data = project.parse_model(project.get_models()[0])
    assert next(c for c in data["connections"] if c["Name"] == "N2")["loads"] is None
    assert "in no load group or load case" in caplog.text and "IfcStructuralPointAction" in caplog.text
