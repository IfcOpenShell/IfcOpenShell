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

import pytest

from ifc2ca import Ifc2CA


@pytest.fixture
def data(portal_frame_path):
    project = Ifc2CA(portal_frame_path)
    return project.parse_model(project.get_models()[0])


def _named(items, name):
    return next(item for item in items if item["Name"] == name)


def test_members_and_connections_carry_their_full_attributes(data):
    beam = _named(data["members"], "B1")
    assert beam["Axis"].startswith("IfcDirection|")
    assert beam["PredefinedType"] == "RIGID_JOINED_MEMBER"
    assert beam["material_set"].startswith("IfcMaterialProfileSet|")
    assert _named(data["connections"], "N1")["AppliedCondition"].startswith("IfcBoundaryNodeCondition|")
    assert data["model"]["PredefinedType"] == "LOADING_3D"


def test_assigned_products_are_exported(data):
    assert [product["Name"] for product in _named(data["members"], "B1")["products"]] == ["Beam B1"]
    assert _named(data["members"], "C1")["products"] == []


def test_material_properties_and_material_sets(generator, data):
    (material,) = data["db"]["materials"].values()
    assert material["properties"]["YoungModulus"] == pytest.approx(generator.YOUNG_MODULUS)
    assert material["properties"]["MassDensity"] == pytest.approx(generator.MASS_DENSITY)
    assert sorted(material["psets"]) == ["Pset_MaterialCommon", "Pset_MaterialMechanical"]
    (material_set,) = data["db"]["material_sets"].values()
    assert material_set["type"] == "IfcMaterialProfileSet"
    assert len(material_set["related_members"]) == 3


def test_pset_ids_and_set_derived_properties_are_not_exported(data):
    (material,) = data["db"]["materials"].values()
    assert "id" not in material["properties"]
    (material_set,) = data["db"]["material_sets"].values()
    assert material_set["properties"] is None
