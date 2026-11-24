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

"""Placement matrices, with ifcopenshell.util.placement.get_placement and without it."""

import ast
from pathlib import Path

import ifcopenshell
import ifcopenshell.util.placement
import numpy as np
import pytest

from ifc2ca import placement

PACKAGE = Path(__file__).resolve().parents[1] / "ifc2ca"
HAS_GET_PLACEMENT = hasattr(ifcopenshell.util.placement, "get_placement")
# The IfcOpenShell that added get_placement removed get_axis2placement, which the fallback reads with.
HAS_GET_AXIS2PLACEMENT = hasattr(ifcopenshell.util.placement, "get_axis2placement")

# Origin, Axis and RefDirection. Neither is a unit vector or orthogonal to the other, so the
# normalisation and the projection of RefDirection are exercised.
TILTED = ((10.0, -4.0, 0.5), (0.0, -1.0, 1.0), (1.0, 0.0, 0.3))
TURNED = ((1.0, 2.0, 3.0), (0.0, 0.0, 2.0), (1.0, 1.0, 0.0))


def expected(origin, axis, ref_direction):
    """The placement's matrix from its definition: columns x, y, z and the origin."""
    z = np.array(axis) / np.linalg.norm(axis)
    x = np.array(ref_direction) - np.dot(ref_direction, z) * z
    x /= np.linalg.norm(x)
    matrix = np.eye(4)
    matrix[:3, 0], matrix[:3, 1], matrix[:3, 2], matrix[:3, 3] = x, np.cross(z, x), z, origin
    return matrix


def create(f, origin, axis, ref_direction):
    return f.createIfcAxis2Placement3D(
        f.createIfcCartesianPoint(origin), f.createIfcDirection(axis), f.createIfcDirection(ref_direction)
    )


@pytest.fixture
def f():
    return ifcopenshell.file(schema="IFC4")


@pytest.fixture(params=["IfcOpenShell's get_placement", "the fallback"])
def route(request, monkeypatch):
    """Each placement test runs through IfcOpenShell's get_placement and through the fallback, where each exists."""
    if request.param == "the fallback":
        if not HAS_GET_AXIS2PLACEMENT:
            pytest.skip("this IfcOpenShell has get_placement and no get_axis2placement: the fallback is not reached")
        monkeypatch.delattr(ifcopenshell.util.placement, "get_placement", raising=False)
    elif not HAS_GET_PLACEMENT:
        pytest.skip("this IfcOpenShell has no ifcopenshell.util.placement.get_placement")
    return request.param


def test_this_ifcopenshell_reads_placements_one_way_or_the_other():
    assert HAS_GET_PLACEMENT or HAS_GET_AXIS2PLACEMENT


def calls_to_get_placement(source: str, name: str) -> list[int]:
    """Lines where a module calls get_placement as an attribute, such as ifcopenshell.util.placement's."""
    return [
        node.lineno
        for node in ast.walk(ast.parse(source, name))
        if isinstance(node, ast.Attribute) and node.attr == "get_placement"
    ]


@pytest.mark.parametrize("axes", [TILTED, TURNED])
def test_an_axis_placement_matches_its_definition(f, route, axes):
    assert np.allclose(placement.get_placement(create(f, *axes)), expected(*axes))


def test_a_local_placement_is_composed_with_its_parent(f, route):
    parent = f.createIfcLocalPlacement(None, create(f, *TILTED))
    child = f.createIfcLocalPlacement(parent, create(f, *TURNED))
    assert np.allclose(placement.get_placement(child), expected(*TILTED) @ expected(*TURNED))


def test_no_placement_is_the_identity(route):
    assert np.array_equal(placement.get_placement(None), np.eye(4))


def test_get_placement_is_used_where_ifcopenshell_has_it(f, monkeypatch):
    axes = create(f, *TURNED)
    monkeypatch.setattr(ifcopenshell.util.placement, "get_placement", lambda p: ("called with", p), raising=False)
    assert placement.get_placement(axes) == ("called with", axes)


def test_a_transformation_operator_is_refused_without_get_placement(f, monkeypatch):
    monkeypatch.delattr(ifcopenshell.util.placement, "get_placement", raising=False)
    operator = f.createIfcCartesianTransformationOperator3D(None, None, f.createIfcCartesianPoint((0.0, 0.0, 0.0)))
    with pytest.raises(ValueError, match="get_placement"):
        placement.get_placement(operator)


def test_the_package_reads_placements_only_through_this_module():
    found = {
        path.name: calls_to_get_placement(path.read_text(encoding="utf-8"), path.name)
        for path in PACKAGE.glob("*.py")
        if path.name != "placement.py"
    }
    assert found and not any(found.values()), found
    assert "from .placement import get_placement" in (PACKAGE / "ifc2ca.py").read_text(encoding="utf-8")


def test_the_check_sees_a_direct_call():
    source = """
import ifcopenshell.util.placement
matrix = ifcopenshell.util.placement.get_placement(None)
"""
    assert calls_to_get_placement(source, "seeded.py") == [3]
