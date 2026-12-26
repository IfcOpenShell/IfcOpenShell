# IfcOpenShell - IFC toolkit and geometry engine
# Copyright (C) 2026 Dion Moult <dion@thinkmoult.com>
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
import ifcopenshell.util.data as subject
import test.bootstrap


class TestData(test.bootstrap.IFC4):
    def test_clipping_parse_variants_and_errors(self):
        ifc_file = ifcopenshell.file(schema="IFC4")
        pt = ifc_file.create_entity("IfcCartesianPoint", Coordinates=(0.0, 0.0, 0.0))
        half_space = ifc_file.createIfcHalfSpaceSolid(
            ifc_file.create_entity(
                "IfcPlane", ifc_file.create_entity("IfcAxis2Placement3D", Location=pt)
            ),
            False,
        )
        bool_res = ifc_file.createIfcBooleanClippingResult(
            "DIFFERENCE", half_space, half_space
        )
        assert subject.Clipping.parse(bool_res) == bool_res

        clip_obj = subject.Clipping(location=(1.0, 2.0, 3.0), normal=(0.0, 0.0, 1.0))
        assert subject.Clipping.parse(clip_obj) is clip_obj

        parsed_dict = subject.Clipping.parse(
            {"location": (0.0, 0.0, 1.0), "normal": (1.0, 0.0, 0.0)}
        )
        assert isinstance(parsed_dict, subject.Clipping)
        assert parsed_dict.location == (0.0, 0.0, 1.0)
        assert parsed_dict.normal == (1.0, 0.0, 0.0)

        matrix = [
            [1.0, 0.0, 0.0, 2.0],
            [0.0, 1.0, 0.0, 4.0],
            [0.0, 0.0, 1.0, 6.0],
            [0.0, 0.0, 0.0, 1.0],
        ]
        parsed_matrix = subject.Clipping.parse({"matrix": matrix})
        assert np.allclose(parsed_matrix.location, [2.0, 4.0, 6.0])
        assert np.allclose(parsed_matrix.normal, [0.0, 0.0, 1.0])

        non_bool = ifc_file.create_entity("IfcWall")
        with pytest.raises(Exception, match="unexpected IFC class"):
            subject.Clipping.parse(non_bool)

        with pytest.raises(Exception, match="unexpected result type"):
            subject.Clipping.parse(
                {
                    "location": (0.0, 0.0, 0.0),
                    "normal": (0.0, 0.0, 1.0),
                    "type": "IfcBooleanResult",
                }
            )

        with pytest.raises(Exception, match="unexpected operand type"):
            subject.Clipping.parse(
                {
                    "location": (0.0, 0.0, 0.0),
                    "normal": (0.0, 0.0, 1.0),
                    "operand_type": "IfcPolygonalBoundedHalfSpace",
                }
            )

        with pytest.raises(Exception, match="Unexpected clipping type"):
            subject.Clipping.parse("invalid")

    def test_clipping_apply_creates_boolean_clipping_result(self):
        ifc_file = ifcopenshell.file(schema="IFC4")
        pt = ifc_file.create_entity("IfcCartesianPoint", Coordinates=(0.0, 0.0, 0.0))
        operand = ifc_file.createIfcHalfSpaceSolid(
            ifc_file.create_entity(
                "IfcPlane", ifc_file.create_entity("IfcAxis2Placement3D", Location=pt)
            ),
            False,
        )

        clip_z = subject.Clipping(location=(0.0, 0.0, 2.0), normal=(0.0, 0.0, 1.0))
        res_z = clip_z.apply(None, operand, unit_scale=1.0)
        assert res_z.is_a("IfcBooleanClippingResult")
        assert res_z.FirstOperand == operand

        clip_x = subject.Clipping(location=(0.0, 0.0, 0.0), normal=(1.0, 0.0, 0.0))
        res_x = clip_x.apply(ifc_file, operand, unit_scale=0.5)
        assert res_x.is_a("IfcBooleanClippingResult")
