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

import ifcopenshell
import pytest

from ifc2ca import Ifc2CA
from ifc2ca.ifc2ca import Ifc2CAError


def _without_graph_view(path):
    """The fixture as older exports write it: topology in the top level Model context."""
    f = ifcopenshell.open(path)
    (subcontext,) = [c for c in f.by_type("IfcGeometricRepresentationSubContext") if c.TargetView == "GRAPH_VIEW"]
    for representation in f.by_type("IfcTopologyRepresentation"):
        representation.ContextOfItems = subcontext.ParentContext
    f.remove(subcontext)
    return f


def _geometry(data):
    return {item["Name"]: item["geometry"] for item in data["members"] + data["connections"]}


def test_topology_outside_a_graph_view_context_is_read(portal_frame_path):
    reference = Ifc2CA(portal_frame_path)
    expected = reference.parse_model(reference.get_models()[0])
    project = Ifc2CA(ifc_file=_without_graph_view(portal_frame_path))
    assert project.get_context() is None
    data = project.parse_model(project.get_models()[0])
    assert _geometry(data) == _geometry(expected)
    assert [m["loads"] for m in data["members"]] == [m["loads"] for m in expected["members"]]


def test_an_item_without_topology_is_refused(portal_frame_path):
    project = Ifc2CA(portal_frame_path)
    project.file.by_type("IfcStructuralCurveMember")[0].Representation = None
    with pytest.raises(Ifc2CAError, match="topology"):
        project.parse_model(project.get_models()[0])
