# IfcOpenShell - IFC toolkit and geometry engine
# Copyright (C) 2021 Dion Moult <dion@thinkmoult.com>
#
# This file is part of IfcOpenShell.
#
# IfcOpenShell is free software: you can redistribute it and/or modify
# it under the terms of the GNU Lesser General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# IfcOpenShell is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Lesser General Public License for more details.
#
# You should have received a copy of the GNU Lesser General Public License
# along with IfcOpenShell.  If not, see <http://www.gnu.org/licenses/>.

import numpy as np
import pytest

import ifcopenshell
import ifcopenshell.api.context
import ifcopenshell.api.geometry
import ifcopenshell.api.profile
import ifcopenshell.api.root
import ifcopenshell.api.unit
import ifcopenshell.geom
import ifcopenshell.util.unit
import test.bootstrap
from ifcopenshell.util.shape_builder import ShapeBuilder


class TestSettings(test.bootstrap.IFC4):
    def test_convert_back_units(self):
        settings = ifcopenshell.geom.settings()
        settings.set("convert-back-units", True)

        ifc_file = ifcopenshell.file()
        builder = ShapeBuilder(ifc_file)

        ifcopenshell.api.root.create_entity(ifc_file, "IfcProject")
        unit = ifcopenshell.api.unit.add_si_unit(ifc_file, unit_type="LENGTHUNIT", prefix="MILLI")
        ifcopenshell.api.unit.assign_unit(ifc_file, units=[unit])
        model = ifcopenshell.api.context.add_context(ifc_file, context_type="Model")

        # Placement.
        element = ifcopenshell.api.root.create_entity(ifc_file, "IfcWall")
        matrix = np.eye(4)
        matrix[0, 3] = 10
        placement = ifcopenshell.api.geometry.edit_object_placement(ifc_file, element, matrix)
        transform = ifcopenshell.geom.create_shape(settings, placement)
        assert transform.matrix == (1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 10000.0, 0.0, 0.0, 1.0)

        # Profile.
        profile = ifcopenshell.api.profile.add_parameterized_profile(ifc_file, "IfcRectangleProfileDef")
        ifcopenshell.api.profile.edit_profile(ifc_file, profile, {"XDim": 100, "YDim": 100})
        shape = ifcopenshell.geom.create_shape(settings, profile)
        assert shape.verts == (-50.0, -50.0, 0.0, 50.0, -50.0, 0.0, 50.0, 50.0, 0.0, -50.0, 50.0, 0.0)

        # Representation item.
        extrusion = builder.extrude(profile, 1000)
        shape = ifcopenshell.geom.create_shape(settings, extrusion)
        # fmt: off
        extrusion_verts = (
            -50.0, -50.0, 0.0, -50.0, -50.0, 1000.0, 50.0, -50.0, 1000.0, 50.0, -50.0, 0.0,
            50.0, 50.0, 1000.0, 50.0, 50.0, 0.0, -50.0, 50.0, 1000.0, -50.0, 50.0, 0.0
        )
        # fmt: on
        assert shape.verts == extrusion_verts

        # Representation.
        representation = builder.get_representation(model, [extrusion])
        shape = ifcopenshell.geom.create_shape(settings, representation)
        assert shape.verts == extrusion_verts

        # Element.
        ifcopenshell.api.geometry.assign_representation(ifc_file, element, representation)
        shape = ifcopenshell.geom.create_shape(settings, element)
        assert shape.geometry.verts == extrusion_verts

        # Element with disabled conversion.
        settings.set("convert-back-units", False)
        shape = ifcopenshell.geom.create_shape(settings, element)
        si_conversion = ifcopenshell.util.unit.calculate_unit_scale(ifc_file)
        converted_verts = np.array(extrusion_verts) * si_conversion
        assert np.allclose(shape.geometry.verts, converted_verts)


@pytest.mark.parametrize("schema", ["IFC2X3", "IFC4", "IFC4X3"])
@pytest.mark.parametrize("kind", ["site", "building"])
@pytest.mark.parametrize("mode", ["placement", "translation"])
def test_local_placement_and_translation(schema, kind, mode):
    ifc_file = ifcopenshell.file(schema=schema)
    unit = ifc_file.createIfcSIUnit(UnitType="LENGTHUNIT", Name="METRE")
    ifc_file.create_entity("IfcProject", UnitsInContext=ifc_file.createIfcUnitAssignment([unit]))

    def placement(parent, xyz):
        axis = ifc_file.createIfcAxis2Placement3D(
            ifc_file.createIfcCartesianPoint(xyz),
            ifc_file.createIfcDirection((0.0, 0.0, 1.0)),
            ifc_file.createIfcDirection((0.0, 1.0, 0.0)),
        )
        return ifc_file.createIfcLocalPlacement(parent, axis)

    # Each level rotates 90 degrees, including the unassigned ancestor.
    ancestor = placement(None, (100.0, 200.0, 300.0))
    site = placement(ancestor, (10.0, 20.0, 30.0))
    building = placement(site, (4.0, 5.0, 6.0))
    wall = placement(building, (1.0, 2.0, 3.0))
    ifc_file.create_entity("IfcSite", ObjectPlacement=site)
    ifc_file.create_entity("IfcBuilding", ObjectPlacement=building)
    ifc_file.create_entity("IfcWall", ObjectPlacement=wall)
    settings = ifcopenshell.geom.settings()
    settings.set(f"{kind}-local-{mode}", True)
    settings.set("model-offset", (7.0, 8.0, 9.0))

    def mapped(inst):
        return np.array(ifcopenshell.geom.create_shape(settings, inst).matrix).reshape((4, 4), order="F")

    rotation = np.array([[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])
    local = np.eye(4)
    local[:3, :3] = rotation
    local[:3, 3] = (1.0, 2.0, 3.0)
    if kind == "site":
        parent = np.eye(4)
        parent[:3, :3] = rotation
        parent[:3, 3] = (4.0, 5.0, 6.0)
        local = parent @ local
    expected = np.eye(4)
    if mode == "translation":
        expected[:3, :3] = np.linalg.matrix_power(rotation, 2 if kind == "site" else 3)
    expected = expected @ local
    expected[:3, 3] += (7.0, 8.0, 9.0)
    assert np.allclose(mapped(wall), expected)
    if mode == "translation":
        target = mapped(site if kind == "site" else building)
        assert np.allclose(target[:3, 3], (7.0, 8.0, 9.0))
        assert np.allclose(target[:3, :3], np.linalg.matrix_power(rotation, 2 if kind == "site" else 3))


@pytest.mark.parametrize(
    "first,second",
    [
        ("site-local-placement", "site-local-translation"),
        ("building-local-placement", "building-local-translation"),
        ("site-local-translation", "building-local-translation"),
        ("site-local-placement", "building-local-translation"),
        ("building-local-placement", "site-local-translation"),
        ("site-local-placement", "building-local-placement"),
    ],
)
def test_local_placement_settings_are_mutually_exclusive(first, second):
    ifc_file = ifcopenshell.file()
    unit = ifc_file.createIfcSIUnit(UnitType="LENGTHUNIT", Name="METRE")
    ifc_file.create_entity("IfcProject", UnitsInContext=ifc_file.createIfcUnitAssignment([unit]))
    placement = ifc_file.createIfcLocalPlacement(
        None, ifc_file.createIfcAxis2Placement3D(ifc_file.createIfcCartesianPoint((0.0, 0.0, 0.0)))
    )
    settings = ifcopenshell.geom.settings()
    settings.set(first, True)
    settings.set(second, True)
    with pytest.raises((RuntimeError, ValueError), match="mutually exclusive"):
        ifcopenshell.geom.create_shape(settings, placement)
