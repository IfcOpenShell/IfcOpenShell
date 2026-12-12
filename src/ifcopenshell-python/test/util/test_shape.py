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
#
# This file was generated with the assistance of an AI coding tool.

import numpy as np
import pytest

import ifcopenshell
import ifcopenshell.api.context
import ifcopenshell.api.geometry
import ifcopenshell.api.root
import ifcopenshell.api.unit
import ifcopenshell.geom
import ifcopenshell.ifcopenshell_wrapper
import ifcopenshell.util.shape as subject
import test.bootstrap


def create_wall_in_millimetre_file(file: ifcopenshell.file) -> ifcopenshell.entity_instance:
    ifcopenshell.api.root.create_entity(file, ifc_class="IfcProject")
    unit = ifcopenshell.api.unit.add_si_unit(file, unit_type="LENGTHUNIT", prefix="MILLI")
    ifcopenshell.api.unit.assign_unit(file, units=[unit])
    model = ifcopenshell.api.context.add_context(file, context_type="Model")
    body = ifcopenshell.api.context.add_context(
        file, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
    )
    wall = ifcopenshell.api.root.create_entity(file, ifc_class="IfcWall")
    matrix = np.eye(4)
    matrix[:3, 3] = (1.0, 2.0, 3.0)
    ifcopenshell.api.geometry.edit_object_placement(file, product=wall, matrix=matrix, is_si=True)
    representation = ifcopenshell.api.geometry.add_wall_representation(
        file, context=body, length=1.0, height=3.0, thickness=0.2
    )
    ifcopenshell.api.geometry.assign_representation(file, product=wall, representation=representation)
    return wall


def create_file_unit_shape(wall: ifcopenshell.entity_instance):
    settings = ifcopenshell.geom.settings()
    settings.set("convert-back-units", True)
    return ifcopenshell.geom.create_shape(settings, wall)


class TestGetElementVerticesIFC4(test.bootstrap.IFC4):
    def test_matching_the_shape_vertices_for_si_geometry(self):
        wall = create_wall_in_millimetre_file(self.file)
        shape = ifcopenshell.geom.create_shape(ifcopenshell.geom.settings(), wall)
        assert np.allclose(
            subject.get_element_vertices(wall, shape.geometry), subject.get_shape_vertices(shape, shape.geometry)
        )

    def test_matching_the_shape_vertices_for_file_unit_geometry(self):
        wall = create_wall_in_millimetre_file(self.file)
        shape = create_file_unit_shape(wall)
        assert np.allclose(
            subject.get_element_vertices(wall, shape.geometry, is_si=False),
            subject.get_shape_vertices(shape, shape.geometry),
        )


class TestGetElementBboxCentroidIFC4(test.bootstrap.IFC4):
    def test_matching_the_shape_centroid_for_si_geometry(self):
        wall = create_wall_in_millimetre_file(self.file)
        shape = ifcopenshell.geom.create_shape(ifcopenshell.geom.settings(), wall)
        assert np.allclose(
            subject.get_element_bbox_centroid(wall, shape.geometry),
            subject.get_shape_bbox_centroid(shape, shape.geometry),
        )

    def test_matching_the_shape_centroid_for_file_unit_geometry(self):
        wall = create_wall_in_millimetre_file(self.file)
        shape = create_file_unit_shape(wall)
        assert np.allclose(
            subject.get_element_bbox_centroid(wall, shape.geometry, is_si=False),
            subject.get_shape_bbox_centroid(shape, shape.geometry),
        )


class TestGetElementBottomElevationIFC4(test.bootstrap.IFC4):
    def test_returning_metres_for_si_geometry(self):
        wall = create_wall_in_millimetre_file(self.file)
        shape = ifcopenshell.geom.create_shape(ifcopenshell.geom.settings(), wall)
        assert subject.get_element_bottom_elevation(wall, shape.geometry) == pytest.approx(3.0)

    def test_returning_file_units_for_file_unit_geometry(self):
        wall = create_wall_in_millimetre_file(self.file)
        shape = create_file_unit_shape(wall)
        assert subject.get_element_bottom_elevation(wall, shape.geometry, is_si=False) == pytest.approx(3000.0)


class TestGetElementTopElevationIFC4(test.bootstrap.IFC4):
    def test_returning_metres_for_si_geometry(self):
        wall = create_wall_in_millimetre_file(self.file)
        shape = ifcopenshell.geom.create_shape(ifcopenshell.geom.settings(), wall)
        assert subject.get_element_top_elevation(wall, shape.geometry) == pytest.approx(6.0)

    def test_returning_file_units_for_file_unit_geometry(self):
        wall = create_wall_in_millimetre_file(self.file)
        shape = create_file_unit_shape(wall)
        assert subject.get_element_top_elevation(wall, shape.geometry, is_si=False) == pytest.approx(6000.0)


def _cube_verts_faces(size=2.0, z_offset=0.0):
    """Build a triangulated cube as (verts, faces) numpy arrays."""
    s = size / 2
    verts = np.array(
        [
            [-s, -s, -s + z_offset],
            [s, -s, -s + z_offset],
            [s, s, -s + z_offset],
            [-s, s, -s + z_offset],
            [-s, -s, s + z_offset],
            [s, -s, s + z_offset],
            [s, s, s + z_offset],
            [-s, s, s + z_offset],
        ],
        dtype=np.float64,
    )
    faces = np.array(
        [
            [0, 1, 2],
            [0, 2, 3],
            [4, 6, 5],
            [4, 7, 6],
            [0, 4, 5],
            [0, 5, 1],
            [1, 5, 6],
            [1, 6, 2],
            [2, 6, 7],
            [2, 7, 3],
            [3, 7, 4],
            [3, 4, 0],
        ],
        dtype=np.int32,
    )
    return verts, faces


class TestBisectMeshPlaneVf:
    def test_bisect_at_mid_height(self):
        verts, faces = _cube_verts_faces(size=2.0)
        segments = subject.bisect_mesh_plane_vf(verts, faces, plane_z=0.0)
        assert len(segments) >= 4
        for start, end in segments:
            assert len(start) == 2
            assert len(end) == 2

    def test_bisect_above_mesh_returns_empty(self):
        verts, faces = _cube_verts_faces(size=2.0)
        segments = subject.bisect_mesh_plane_vf(verts, faces, plane_z=10.0)
        assert segments == []

    def test_bisect_below_mesh_returns_empty(self):
        verts, faces = _cube_verts_faces(size=2.0)
        segments = subject.bisect_mesh_plane_vf(verts, faces, plane_z=-10.0)
        assert segments == []

    def test_bisect_with_extend(self):
        verts, faces = _cube_verts_faces(size=2.0)
        segments_no_extend = subject.bisect_mesh_plane_vf(verts, faces, plane_z=0.0, extend=0.0)
        segments_extend = subject.bisect_mesh_plane_vf(verts, faces, plane_z=0.0, extend=0.05)
        assert len(segments_extend) == len(segments_no_extend)
        for (s_ext, e_ext), (s_no, e_no) in zip(segments_extend, segments_no_extend):
            assert abs(s_ext[0] - s_no[0]) >= 0.04 or abs(s_ext[1] - s_no[1]) >= 0.04

    def test_bisect_empty_faces(self):
        verts = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0]], dtype=np.float64)
        faces = np.array([], dtype=np.int32).reshape(0, 3)
        assert subject.bisect_mesh_plane_vf(verts, faces, plane_z=0.0) == []

    def test_bisect_precision(self):
        verts, faces = _cube_verts_faces(size=2.0)
        segments = subject.bisect_mesh_plane_vf(verts, faces, plane_z=0.0, precision=6)
        for start, end in segments:
            for coord in start + end:
                assert round(coord, 6) == coord


class TestDissolveFaces:
    def test_dissolve_cube_into_ngons(self):
        """A triangulated cube (12 triangles) should dissolve into 6 quad faces."""
        verts, faces = _cube_verts_faces(size=2.0)
        edges = np.array(
            [
                [0, 1],
                [1, 2],
                [2, 3],
                [3, 0],
                [4, 5],
                [5, 6],
                [6, 7],
                [7, 4],
                [0, 4],
                [1, 5],
                [2, 6],
                [3, 7],
            ],
            dtype=np.int32,
        )
        ngons = subject.dissolve_faces(verts, faces, edges)
        assert len(ngons) == 6
        for ngon in ngons:
            assert len(ngon) == 4

    def test_dissolve_no_edges_returns_triangles(self):
        """With no original edges, triangles should be returned as-is."""
        verts, faces = _cube_verts_faces(size=2.0)
        edges = np.array([], dtype=np.int32).reshape(0, 2)
        ngons = subject.dissolve_faces(verts, faces, edges)
        assert len(ngons) == 12
        for ngon in ngons:
            assert len(ngon) == 3

    def test_dissolve_empty_faces(self):
        verts = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0]], dtype=np.float64)
        faces = np.array([], dtype=np.int32).reshape(0, 3)
        edges = np.array([], dtype=np.int32).reshape(0, 2)
        assert subject.dissolve_faces(verts, faces, edges) == []


def _polyhedron_settings() -> ifcopenshell.geom.settings:
    return ifcopenshell.geom.settings(TRIANGULATION_TYPE=ifcopenshell.ifcopenshell_wrapper.POLYHEDRON_WITHOUT_HOLES)


def _create_profile_wall(file: ifcopenshell.file, profile: ifcopenshell.entity_instance, depth: float):
    ifcopenshell.api.root.create_entity(file, ifc_class="IfcProject")
    length = ifcopenshell.api.unit.add_si_unit(file, unit_type="LENGTHUNIT")
    ifcopenshell.api.unit.assign_unit(file, units=[length])
    model = ifcopenshell.api.context.add_context(file, context_type="Model")
    body = ifcopenshell.api.context.add_context(
        file, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
    )
    wall = ifcopenshell.api.root.create_entity(file, ifc_class="IfcWall")
    placement = file.create_entity(
        "IfcAxis2Placement3D", file.create_entity("IfcCartesianPoint", (0.0, 0.0, 0.0)), None, None
    )
    solid = file.create_entity(
        "IfcExtrudedAreaSolid",
        profile,
        placement,
        file.create_entity("IfcDirection", (0.0, 0.0, 1.0)),
        float(depth),
    )
    representation = file.create_entity("IfcShapeRepresentation", body, "Body", "SweptSolid", [solid])
    ifcopenshell.api.geometry.assign_representation(file, product=wall, representation=representation)
    return wall


def _create_circle_profile(file: ifcopenshell.file, radius: float):
    placement = file.create_entity("IfcAxis2Placement2D", file.create_entity("IfcCartesianPoint", (0.0, 0.0)), None)
    return file.create_entity("IfcCircleProfileDef", "AREA", None, placement, float(radius))


def _create_polyline_profile(file: ifcopenshell.file, points: list[tuple[float, float]]):
    curve = file.create_entity(
        "IfcPolyline", [file.create_entity("IfcCartesianPoint", (float(x), float(y))) for x, y in points]
    )
    return file.create_entity("IfcArbitraryClosedProfileDef", "AREA", None, curve)


def _create_curve_only_geometry(file: ifcopenshell.file):
    ifcopenshell.api.root.create_entity(file, ifc_class="IfcProject")
    length = ifcopenshell.api.unit.add_si_unit(file, unit_type="LENGTHUNIT", prefix="MILLI")
    ifcopenshell.api.unit.assign_unit(file, units=[length])
    model = ifcopenshell.api.context.add_context(file, context_type="Model")
    body = ifcopenshell.api.context.add_context(
        file, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
    )
    proxy = ifcopenshell.api.root.create_entity(file, ifc_class="IfcBuildingElementProxy")
    curve = file.create_entity(
        "IfcPolyline",
        [
            file.create_entity("IfcCartesianPoint", (0.0, 0.0, 0.0)),
            file.create_entity("IfcCartesianPoint", (1000.0, 0.0, 0.0)),
        ],
    )
    representation = file.create_entity("IfcShapeRepresentation", body, "Body", "Curve", [curve])
    ifcopenshell.api.geometry.assign_representation(file, product=proxy, representation=representation)
    settings = ifcopenshell.geom.settings()
    settings.set("dimensionality", settings.CURVES)
    return ifcopenshell.geom.create_shape(settings, proxy).geometry


CONCAVE_L_PROFILE = [
    (0.0, 0.0),
    (2.0, 0.0),
    (2.0, 1.0),
    (1.0, 1.0),
    (1.0, 2.0),
    (0.0, 2.0),
    (0.0, 0.0),
]


class TestGetFacesPolyhedronWithoutHolesIFC4(test.bootstrap.IFC4):
    def test_get_faces_returns_triangles_for_polyhedron_without_holes(self):
        wall = create_wall_in_millimetre_file(self.file)
        geometry = ifcopenshell.geom.create_shape(_polyhedron_settings(), wall).geometry
        faces = subject.get_faces(geometry)
        assert isinstance(faces, np.ndarray)
        assert faces.dtype == np.int32
        assert faces.shape == (12, 3)
        vertices = subject.get_vertices(geometry)
        assert faces.min() >= 0
        assert faces.max() < len(vertices)

    @pytest.mark.parametrize(
        "name",
        [
            "get_volume",
            "get_area",
            "get_side_area",
            "get_max_side_area",
            "get_top_area",
            "get_footprint_area",
            "get_outer_surface_area",
            "get_footprint_perimeter",
        ],
    )
    def test_polyhedron_and_triangle_mesh_agree_on_derived_quantities(self, name):
        wall = create_wall_in_millimetre_file(self.file)
        triangulated = ifcopenshell.geom.create_shape(ifcopenshell.geom.settings(), wall).geometry
        polyhedron = ifcopenshell.geom.create_shape(_polyhedron_settings(), wall).geometry
        function = getattr(subject, name)
        assert function(polyhedron) == pytest.approx(function(triangulated), rel=1e-6)

    def test_get_faces_handles_mixed_polygonal_and_triangular_faces(self):
        wall = _create_profile_wall(self.file, _create_circle_profile(self.file, 0.5), 3.0)
        triangulated = ifcopenshell.geom.create_shape(ifcopenshell.geom.settings(), wall).geometry
        polyhedron = ifcopenshell.geom.create_shape(_polyhedron_settings(), wall).geometry
        # A curved wall yields triangles for the barrel and large polygons for the caps.
        assert len({len(face) for face in polyhedron.faces}) > 1
        faces = subject.get_faces(polyhedron)
        assert faces.dtype == np.int32
        assert faces.shape[1] == 3
        assert len(faces) > 0
        assert subject.get_area(polyhedron) == pytest.approx(subject.get_area(triangulated), rel=1e-6)
        assert subject.get_volume(polyhedron) == pytest.approx(subject.get_volume(triangulated), rel=1e-6)

    def test_get_faces_on_empty_geometry_returns_empty(self):
        geometry = _create_curve_only_geometry(self.file)
        assert not len(geometry.faces)
        faces = subject.get_faces(geometry)
        assert faces.dtype == np.int32
        assert faces.shape == (0, 3)

    def test_polyhedron_concave_face_matches_triangle_mesh(self):
        profile = _create_polyline_profile(self.file, CONCAVE_L_PROFILE)
        wall = _create_profile_wall(self.file, profile, 0.5)
        triangulated = ifcopenshell.geom.create_shape(ifcopenshell.geom.settings(), wall).geometry
        polyhedron = ifcopenshell.geom.create_shape(_polyhedron_settings(), wall).geometry
        for name in ("get_area", "get_top_area", "get_footprint_area", "get_volume"):
            function = getattr(subject, name)
            assert function(polyhedron) == pytest.approx(function(triangulated), rel=1e-6)
