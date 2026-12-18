# This file was generated with the assistance of an AI coding tool.

import ifcopenshell
import pytest

from ifc2ca import Ifc2CA
from ifc2ca.scriptCodeAster import CommandFileConstructor


@pytest.fixture
def converter(tmp_path):
    path = tmp_path / "model.ifc"
    ifcopenshell.file(schema="IFC4").write(path)
    return Ifc2CA(path)


class TestParseAppliedCondition:
    def test_vertex_with_unset_rotational_stiffness(self, converter):
        condition = converter.file.create_entity(
            "IfcBoundaryNodeCondition",
            TranslationalStiffnessX=converter.file.create_entity("IfcLinearStiffnessMeasure", 1000.0),
            TranslationalStiffnessY=converter.file.create_entity("IfcBoolean", True),
        )
        assert converter.parse_applied_condition(condition, "Vertex") == {
            "dx": 1000.0,
            "dy": True,
            "dz": None,
            "drx": None,
            "dry": None,
            "drz": None,
        }

    def test_edge_with_unset_stiffness(self, converter):
        condition = converter.file.create_entity(
            "IfcBoundaryEdgeCondition",
            TranslationalStiffnessByLengthX=converter.file.create_entity(
                "IfcModulusOfLinearSubgradeReactionMeasure", 50.0
            ),
        )
        assert converter.parse_applied_condition(condition, "Edge") == {
            "dx": 50.0,
            "dy": None,
            "dz": None,
            "drx": None,
            "dry": None,
            "drz": None,
        }

    def test_a_relation_reads_an_unset_value_as_rigid(self, converter):
        # A relation that states no condition is rigid, and so is a direction its condition leaves unset; one it
        # states free stays free.
        condition = converter.file.create_entity(
            "IfcBoundaryNodeCondition",
            TranslationalStiffnessX=converter.file.create_entity("IfcLinearStiffnessMeasure", 1000.0),
            RotationalStiffnessY=converter.file.create_entity("IfcBoolean", False),
        )
        assert converter.parse_applied_condition(condition, "Vertex", should_fix_condition=True) == {
            "dx": 1000.0,
            "dy": True,
            "dz": True,
            "drx": True,
            "dry": False,
            "drz": True,
        }

    def test_face_with_unset_stiffness(self, converter):
        condition = converter.file.create_entity(
            "IfcBoundaryFaceCondition",
            TranslationalStiffnessByAreaZ=converter.file.create_entity("IfcModulusOfSubgradeReactionMeasure", 7.0),
        )
        assert converter.parse_applied_condition(condition, "Face") == {"dx": None, "dy": None, "dz": 7.0}


def test_face_restraint_has_no_rotations():
    conn = {
        "ref_id": "IfcStructuralSurfaceConnection|1",
        "orientation": [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]],
        "appliedCondition": {"dx": True, "dy": None, "dz": 7.0},
    }
    CommandFileConstructor({}).calculateRestraints(conn)
    assert conn["liaisons"]["names"] == ["dx"]
    assert conn["stiffnesses"] == (0.0, 0.0, 7.0, 0.0, 0.0, 0.0)
