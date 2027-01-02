# This file was generated with the assistance of an AI coding tool.
# SPDX-License-Identifier: GPL-3.0-or-later

from pathlib import Path

import bpy
import ifcopenshell
import ifcopenshell.api.geometry
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.type
import ifcopenshell.util.representation
import ifcopenshell.util.unit
import numpy as np
import pytest

import bonsai.tool as tool
from test.bim.bootstrap import NewFile


@pytest.fixture
def junction(tmp_path):
    model = ifcopenshell.open(Path(__file__).parents[3] / "files" / "wall.ifc")
    wall_type = model.by_type("IfcWallType")[0]
    storey = model.by_type("IfcBuildingStorey")[0]
    axis = ifcopenshell.util.representation.get_context(model, "Plan", "Axis", "GRAPH_VIEW")
    turn = np.array([[0, -1, 0, 3], [1, 0, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]], dtype=float)
    walls = []
    for length, placement in [(3, np.eye(4)), (1, turn)]:
        wall = ifcopenshell.api.root.create_entity(model, ifc_class="IfcWall")
        ifcopenshell.api.type.assign_type(model, related_objects=[wall], relating_type=wall_type)
        ifcopenshell.api.spatial.assign_container(model, products=[wall], relating_structure=storey)
        ifcopenshell.api.geometry.edit_object_placement(model, product=wall, matrix=placement)
        line = ifcopenshell.api.geometry.add_axis_representation(model, context=axis, axis=((0, 0), (length, 0)))
        ifcopenshell.api.geometry.assign_representation(model, product=wall, representation=line)
        walls.append(wall)
    ifcopenshell.api.geometry.connect_path(
        model,
        relating_element=walls[0],
        related_element=walls[1],
        relating_connection="ATEND",
        related_connection="ATSTART",
    )
    for wall in walls:
        ifcopenshell.api.geometry.regenerate_wall_representation(model, wall=wall, height=3)
    path = tmp_path / "junction.ifc"
    model.write(path)
    return path, tuple(w.GlobalId for w in walls)


def load_walls(junction, target_index, filtered=True):
    path, guids = junction
    bpy.ops.bim.load_project(filepath=str(path), is_advanced=True, should_start_fresh_session=False, skip_recent=True)
    if filtered:
        props = tool.Project.get_project_props()
        props.filter_mode = "WHITELIST"
        props.filter_query = guids[target_index]
    bpy.ops.bim.load_project_elements()
    model = tool.Ifc.get()
    target, neighbour = [model.by_guid(guids[i]) for i in (target_index, 1 - target_index)]
    obj = tool.Ifc.get_object(target)
    assert obj and (tool.Ifc.get_object(neighbour) is None) == filtered
    return model, obj, neighbour


def vertices(obj):
    return np.array([tuple(obj.matrix_world @ vertex.co) for vertex in obj.data.vertices])


class TestFilteredWallHeight(NewFile):
    @pytest.mark.parametrize("target_index", [0, 1])
    def test_preserves_wall_when_neighbour_is_unloaded(self, junction, target_index):
        model, obj, _ = load_walls(junction, target_index)
        before = model.to_string()
        mesh = vertices(obj)
        with bpy.context.temp_override(active_object=obj, selected_objects=[obj]):
            bpy.context.scene.cursor.location.z = 4
            assert bpy.ops.bim.extend_wall_height_to_cursor() == {"CANCELLED"}
            np.testing.assert_allclose(vertices(obj), mesh, atol=1e-6)
            assert model.to_string() == before
            bpy.ops.bim.enable_editing_wall()
            props = tool.Model.get_wall_props(obj)
            props.height = 3.5
            draft_mesh = vertices(obj)
            assert tool.Parametric.commit_object_draft(obj, "bim.finish_editing_wall") is False
            assert bpy.ops.bim.split_wall_at_cursor() == {"CANCELLED"}
            assert props.is_editing and props.height == pytest.approx(3.5)
        assert model.to_string() == before
        np.testing.assert_allclose(vertices(obj), draft_mesh, atol=1e-6)

    def test_rejects_offset_with_unloaded_related_wall(self, junction):
        model, obj, _ = load_walls(junction, 0)
        before = model.to_string()
        mesh = vertices(obj)
        with bpy.context.temp_override(active_object=obj, selected_objects=[obj]):
            tool.Model.get_model_props().offset_type_vertical = "CENTER"
            assert bpy.ops.bim.offset_walls() == {"CANCELLED"}
        assert model.to_string() == before
        np.testing.assert_allclose(vertices(obj), mesh, atol=1e-6)

    def test_loaded_wall_height_preserves_junction(self, junction):
        model, obj, neighbour = load_walls(junction, 0, filtered=False)
        adjoining = tool.Ifc.get_object(neighbour)
        footprint = np.unique(vertices(obj)[:, :2], axis=0)
        other_mesh = vertices(adjoining)
        connection = model.by_type("IfcRelConnectsPathElements")[0]
        with bpy.context.temp_override(active_object=obj, selected_objects=[obj]):
            assert bpy.ops.bim.change_extrusion_depth(depth=4) == {"FINISHED"}
        bpy.context.view_layer.update()
        points = vertices(obj)
        body = ifcopenshell.util.representation.get_representation(tool.Ifc.get_entity(obj), "Model", "Body")
        assert tool.Model.get_extrusion(body).Depth * ifcopenshell.util.unit.calculate_unit_scale(
            model
        ) == pytest.approx(4)
        assert np.ptp(points[:, 2]) == pytest.approx(4)
        np.testing.assert_allclose(np.unique(points[:, :2], axis=0), footprint, atol=1e-6)
        np.testing.assert_allclose(vertices(adjoining), other_mesh, atol=1e-6)
        assert connection.RelatingElement == tool.Ifc.get_entity(obj)
        assert connection.RelatedElement == neighbour
        assert (connection.RelatingConnectionType, connection.RelatedConnectionType) == ("ATEND", "ATSTART")
